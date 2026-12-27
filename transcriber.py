"""
Modulo di trascrizione audio → testo.

Espone un'unica funzione pubblica `transcribe_audio()` che delega al backend
scelto (config.TRANSCRIPTION_BACKEND, oppure --whisper all'avvio):
  - "gemini"  : upload su Google Files API + trascrizione con Gemini (predefinito)
  - "whisper" : trascrizione locale con faster-whisper, da installare a parte (nessun dato inviato)
"""

import ctypes
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import imageio_ffmpeg

from api_pool import is_daily_quota_error, is_missing_model_error, new_client
from cache import PartCache
from config import (
    DAILY_QUOTA_MESSAGE,
    SEGMENT_MINUTES,
    SILENCE_MARK,
    WHISPER_MODEL_SIZE,
    WHISPER_LANGUAGE,
    MISSING_MODEL_MESSAGE,
    MODEL_TRANSCRIBER,
    MODEL_TRANSCRIBER_FALLBACK,
    PROMPT_TRANSCRIBER,
)

# Singleton del modello Whisper: viene caricato una sola volta alla prima chiamata
_whisper_model = None


# ---------------------------------------------------------------------------
# Backend Whisper
# ---------------------------------------------------------------------------

def _load_nvidia_libraries() -> bool:
    """
    Carica cuBLAS e cuDNN installati con l'extra whisper-gpu, così non serve configurare il sistema.

    Ritorna False se mancano: senza questo controllo Whisper si chiuderebbe di colpo a metà lavoro.
    """
    windows = sys.platform == "win32"
    names = ["cublas64_12.dll", "cudnn64_9.dll"] if windows else ["libcublas.so.12", "libcudnn.so.9"]
    spec = importlib.util.find_spec("nvidia")
    roots = [Path(p) for p in spec.submodule_search_locations] if spec else []
    folders = [d for root in roots for d in root.glob("*/bin" if windows else "*/lib")]
    if windows:
        for folder in folders:
            os.add_dll_directory(str(folder))
        os.environ["PATH"] = os.pathsep.join([*map(str, folders), os.environ.get("PATH", "")])
    try:
        for name in names:
            path = next((d / name for d in folders if (d / name).exists()), name)   # altrimenti quella di sistema
            ctypes.CDLL(str(path)) if windows else ctypes.CDLL(str(path), mode=ctypes.RTLD_GLOBAL)
        return True
    except OSError:
        return False


def _get_whisper_model():
    """Carica il modello Whisper (una volta sola), sulla scheda NVIDIA se si può, altrimenti sul processore."""
    global _whisper_model
    if _whisper_model is None:
        try:
            import ctranslate2
            from faster_whisper import BatchedInferencePipeline, WhisperModel
        except ImportError:
            raise ImportError(
                "Whisper non è installato.\n"
                "Avvia con \"avvia.bat whisper-gpu\" (scheda NVIDIA) o \"avvia.bat whisper\" (senza): lo installa da solo.\n"
                "Su Mac e Linux: sh avvia.command whisper"
            )
        gpu = ctranslate2.get_cuda_device_count() > 0
        if gpu and not _load_nvidia_libraries():
            print("   [Whisper] Scheda NVIDIA trovata, ma mancano le sue librerie: uso il processore, molto più lento.\n"
                  "             Per usare la scheda: avvia.bat whisper-gpu")
            gpu = False
        size = ("turbo" if gpu else "small") if WHISPER_MODEL_SIZE == "auto" else WHISPER_MODEL_SIZE
        print(f"   [Whisper] Carico il modello '{size}' {'sulla scheda NVIDIA' if gpu else 'sul processore'} "
              "(la prima volta lo scarica)...")
        if gpu:
            _whisper_model = BatchedInferencePipeline(WhisperModel(size, device="cuda", compute_type="float16"))
        else:
            _whisper_model = WhisperModel(size, device="cpu", compute_type="int8")
    return _whisper_model


def transcribe_with_whisper(audio_path: Path) -> str:
    """
    Trascrive un file audio o video localmente con Whisper, senza inviare la registrazione a nessuno.

    Ritorna il testo trascritto come stringa.
    """
    model = _get_whisper_model()
    print(f"   [Whisper] Trascrizione locale di '{audio_path.name}'...")
    segments, info = model.transcribe(str(audio_path), language=WHISPER_LANGUAGE, vad_filter=True)
    texts, next_step = [], 10
    for segment in segments:            # la trascrizione avviene qui, un pezzo alla volta
        texts.append(segment.text.strip())
        percent = 100 * segment.end / info.duration if info.duration else 0
        if percent >= next_step:
            print(f"   [Whisper] {int(percent)}%")
            next_step = percent + 10
    text = " ".join(texts).strip()
    if not text:
        raise RuntimeError("nel file non si sente nessuno parlare")
    return text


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
    if len(parts) > 1 and parts[-1].stat().st_size < 24_000:     # avanzo di meno di 3 secondi: il modello inventerebbe
        parts.pop()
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
            text = text.replace(SILENCE_MARK, "").strip()
            if i < len(parts) - 1 and len(text.split()) < 40 * SEGMENT_MINUTES:
                print(f"   [Gemini] Nota: nella parte {i + 1} ci sono poche parole. Normale se c'era una pausa.")
            texts.append(text)
    full_text = "\n\n".join(t for t in texts if t)
    if not full_text:
        raise RuntimeError("nel file non si sente nessuno parlare")
    return full_text


def _transcribe_part(part: Path, keys: list[str], max_retries: int = 5) -> str:
    """
    Upload → attesa elaborazione → trascrizione → cancellazione del file dai server Google.

    Se un modello è sovraccarico prova subito l'altro, poi aspetta e ricomincia (con la chiave dopo, se ce n'è più di una).
    """
    from google.genai import types

    options = [(k, m) for k in keys for m in (MODEL_TRANSCRIBER, MODEL_TRANSCRIBER_FALLBACK)]
    exhausted = set()               # coppie (chiave, modello) con la quota giornaliera finita
    missing = set()                 # modelli ritirati da Google
    last_error = ""
    for attempt in range(max_retries + len(options)):
        available = [o for o in options if o not in exhausted]
        if not available:
            if len(missing) == 2 or (missing and MODEL_TRANSCRIBER == MODEL_TRANSCRIBER_FALLBACK):
                raise RuntimeError("nessuno dei modelli per trascrivere esiste più: cambiali in config.py")
            raise RuntimeError(DAILY_QUOTA_MESSAGE)
        key, model = available[attempt % len(available)]
        client = new_client(key)
        uploaded = None
        try:
            uploaded = client.files.upload(
                file=str(part),
                config=types.UploadFileConfig(mime_type="audio/mp4", display_name=part.name),
            )
            _wait_for_file_active(client, uploaded)
            audio = types.Part.from_uri(file_uri=uploaded.uri, mime_type="audio/mp4")
            dedicated = "transcribe" in model      # fatti apposta per trascrivere: niente prompt né ragionamento
            response = client.models.generate_content(
                model=model,
                contents=[audio] if dedicated else [audio, PROMPT_TRANSCRIBER],
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    max_output_tokens=65536,
                    thinking_config=None if dedicated
                    else types.ThinkingConfig(include_thoughts=False, thinking_level="LOW"),
                ),
            )
            candidate = response.candidates[0] if response.candidates else None
            if candidate and candidate.finish_reason == types.FinishReason.MAX_TOKENS:
                raise ValueError("trascrizione troncata: abbassa SEGMENT_MINUTES in config.py")
            if dedicated and candidate and candidate.finish_reason == types.FinishReason.STOP and not response.text:
                return SILENCE_MARK
            if not (response.text or "").strip():
                raise ValueError("risposta vuota")
            return response.text

        except Exception as e:
            last_error = str(e)
            if is_daily_quota_error(last_error):
                exhausted.add((key, model))
                continue
            if is_missing_model_error(last_error):
                print(f"   [Gemini] Attenzione: {MISSING_MODEL_MESSAGE.format(model=model)}")
                exhausted.update((k, model) for k in keys)
                missing.add(model)
                continue
            wait = 3 if attempt == 0 else 15 * attempt
            print(f"   [Gemini] {model}: {last_error[:120]}\n   [Gemini] Riprovo tra {wait}s con l'altro modello...")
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

def transcribe_audio(audio_path: Path, api_pool: dict, backend: str) -> str:
    """
    Trascrive un file audio o video usando il backend configurato.

    Parametri:
      audio_path : percorso al file audio o video da trascrivere
      api_pool   : pool API (usato solo dal backend "gemini")
      backend    : "gemini" | "whisper"

    Ritorna il testo trascritto come stringa.
    Lancia ValueError se il backend configurato non è riconosciuto.
    """
    if backend == "whisper":
        return transcribe_with_whisper(audio_path)
    elif backend == "gemini":
        return transcribe_with_gemini(audio_path, api_pool)
    else:
        raise ValueError(
            f"Backend di trascrizione sconosciuto: '{backend}'. "
            "Valori validi: 'whisper', 'gemini'."
        )
