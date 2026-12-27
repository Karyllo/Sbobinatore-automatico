"""
Modulo di trascrizione audio → testo.

Espone un'unica funzione pubblica `transcribe_audio()` che delega al backend
configurato in config.TRANSCRIPTION_BACKEND:
  - "gemini"  : upload su Google Files API + trascrizione con Gemini (predefinito)
  - "whisper" : trascrizione locale con openai-whisper, da installare a parte (nessun dato inviato)
"""

import subprocess
import tempfile
import time
from pathlib import Path

import imageio_ffmpeg

from api_pool import is_daily_quota_error, new_client
from cache import PartCache
from config import (
    DAILY_QUOTA_MESSAGE,
    TRANSCRIPTION_BACKEND,
    SEGMENT_MINUTES,
    WHISPER_MODEL_SIZE,
    WHISPER_LANGUAGE,
    MODEL_TRANSCRIBER,
    PROMPT_TRANSCRIBER,
)

# Singleton del modello Whisper: viene caricato una sola volta alla prima chiamata
_whisper_model = None


# ---------------------------------------------------------------------------
# Backend Whisper
# ---------------------------------------------------------------------------

def _get_whisper_model():
    """Carica il modello Whisper in memoria (operazione lenta, eseguita una volta sola)."""
    global _whisper_model
    if _whisper_model is None:
        try:
            import whisper
        except ImportError:
            raise ImportError(
                "Il pacchetto 'openai-whisper' non è installato.\n"
                "Installa con: uv sync --extra whisper\n"
                "Oppure usa Gemini: TRANSCRIPTION_BACKEND = \"gemini\" in config.py."
            )
        print(f"Caricamento modello Whisper '{WHISPER_MODEL_SIZE}' (solo al primo avvio)...")
        _whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)
    return _whisper_model


def transcribe_with_whisper(audio_path: Path) -> str:
    """
    Trascrive un file audio localmente con Whisper.

    Non invia dati a server esterni. A differenza di Gemini, richiede ffmpeg installato nel sistema.
    Ritorna il testo trascritto come stringa.
    """
    model = _get_whisper_model()
    print(f"   [Whisper] Trascrizione locale di '{audio_path.name}'...")
    result = model.transcribe(str(audio_path), language=WHISPER_LANGUAGE)
    return result["text"]


# ---------------------------------------------------------------------------
# Preparazione dell'audio
# ---------------------------------------------------------------------------

def _extract_audio(source: Path, dst_dir: Path) -> list[Path]:
    """
    Estrae l'audio da un file audio o video e lo divide in pezzi da SEGMENT_MINUTES.

    Il risultato è .m4a mono a 64 kbit/s: per il parlato basta, e l'upload resta leggero.
    Ritorna i pezzi in ordine (uno solo se la registrazione è corta).
    """
    print(f"   [Audio] Preparo l'audio di '{source.name}'...")
    result = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-y", "-loglevel", "error", "-i", str(source),
         "-vn", "-ac", "1", "-c:a", "aac", "-b:a", "64k",
         "-f", "segment", "-segment_time", str(SEGMENT_MINUTES * 60), "-reset_timestamps", "1",
         str(dst_dir / "parte_%03d.m4a")],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    parts = sorted(dst_dir.glob("parte_*.m4a"))
    if result.returncode != 0 or not parts:
        if "does not contain any stream" in result.stderr:
            raise RuntimeError("il file non contiene audio")
        lines = result.stderr.strip().splitlines()
        raise RuntimeError(f"file non leggibile ({lines[0] if lines else 'errore sconosciuto'})")
    return parts


# ---------------------------------------------------------------------------
# Backend Gemini
# ---------------------------------------------------------------------------

def transcribe_with_gemini(audio_path: Path, api_pool: dict) -> str:
    """
    Trascrive un file audio o video tramite Google Files API + Gemini.

    I pezzi già trascritti restano in .cache/: se uno fallisce, al rilancio si riparte da lì.
    """
    stat = audio_path.stat()
    source_key = f"{audio_path.name}|{stat.st_size}|{stat.st_mtime_ns}|{SEGMENT_MINUTES}|{MODEL_TRANSCRIBER}"
    cache = PartCache(f"trascrizione_{audio_path.stem}")

    with tempfile.TemporaryDirectory() as tmp:
        parts = _extract_audio(audio_path, Path(tmp))
        texts = []
        for i, part in enumerate(parts):
            text = cache.get(i, source_key)
            if text is None:
                print(f"   [Gemini] Trascrizione parte {i + 1}/{len(parts)}...")
                text = _transcribe_part(part, list(api_pool))
                cache.put(i, source_key, text)
            else:
                print(f"   [Gemini] Parte {i + 1}/{len(parts)} già fatta.")
            texts.append(text.strip())
    return "\n\n".join(texts)


def _transcribe_part(part: Path, keys: list[str], max_retries: int = 5) -> str:
    """
    Upload → attesa elaborazione → trascrizione → cancellazione del file dai server Google.

    Ritenta in caso di errori di rete o server sovraccarico, passando alla chiave successiva se ce n'è più di una.
    """
    from google.genai import types

    exhausted: set[str] = set()     # chiavi con la quota giornaliera finita
    last_error = ""
    for attempt in range(max_retries + len(keys)):
        available = [k for k in keys if k not in exhausted]
        if not available:
            raise RuntimeError(DAILY_QUOTA_MESSAGE)
        key = available[attempt % len(available)]
        client = new_client(key, timeout=900)
        uploaded = None
        try:
            uploaded = client.files.upload(
                file=str(part),
                config=types.UploadFileConfig(mime_type="audio/mp4", display_name=part.name),
            )
            _wait_for_file_active(client, uploaded)
            response = client.models.generate_content(
                model=MODEL_TRANSCRIBER,
                contents=[
                    types.Part.from_uri(file_uri=uploaded.uri, mime_type="audio/mp4"),
                    PROMPT_TRANSCRIBER,
                ],
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    max_output_tokens=65536,
                    thinking_config=types.ThinkingConfig(include_thoughts=False, thinking_level="LOW"),
                ),
            )
            candidate = response.candidates[0] if response.candidates else None
            if candidate and candidate.finish_reason == types.FinishReason.MAX_TOKENS:
                raise ValueError("trascrizione troncata: abbassa SEGMENT_MINUTES in config.py")
            if not (response.text or "").strip():
                raise ValueError("risposta vuota")
            return response.text

        except Exception as e:
            last_error = str(e)
            if is_daily_quota_error(last_error):
                exhausted.add(key)
                continue
            wait = 15 * (attempt + 1)
            print(f"   [Gemini] Errore: {last_error[:200]}\n   [Gemini] Riprovo tra {wait}s...")
            time.sleep(wait)
        finally:
            if uploaded:
                try:
                    client.files.delete(name=uploaded.name)
                except Exception:
                    pass

    raise RuntimeError(f"Trascrizione fallita: {last_error[:300]}")


def _wait_for_file_active(client, uploaded_file, timeout: int = 120):
    """Attende fino a timeout secondi che il file caricato sia pronto per l'uso."""
    from google.genai import types as gtypes
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = client.files.get(name=uploaded_file.name)
        if status.state == gtypes.FileState.ACTIVE:
            return
        if status.state == gtypes.FileState.FAILED:
            raise RuntimeError(f"Elaborazione file fallita lato Google: {uploaded_file.name}")
        time.sleep(3)
    raise TimeoutError(f"Il file '{uploaded_file.name}' non è diventato ACTIVE entro {timeout}s.")


# ---------------------------------------------------------------------------
# Dispatcher pubblico
# ---------------------------------------------------------------------------

def transcribe_audio(audio_path: Path, api_pool: dict) -> str:
    """
    Trascrive un file audio o video usando il backend configurato.

    Parametri:
      audio_path : percorso al file audio o video da trascrivere
      api_pool   : pool API (usato solo dal backend "gemini")

    Ritorna il testo trascritto come stringa.
    Lancia ValueError se il backend configurato non è riconosciuto.
    """
    if TRANSCRIPTION_BACKEND == "whisper":
        return transcribe_with_whisper(audio_path)
    elif TRANSCRIPTION_BACKEND == "gemini":
        return transcribe_with_gemini(audio_path, api_pool)
    else:
        raise ValueError(
            f"Backend di trascrizione sconosciuto: '{TRANSCRIPTION_BACKEND}'. "
            "Valori validi: 'whisper', 'gemini'."
        )
