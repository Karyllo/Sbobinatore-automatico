"""
Modulo di trascrizione audio → testo.

Espone un'unica funzione pubblica `transcribe_audio()` che delega al backend
configurato in config.TRANSCRIPTION_BACKEND:
  - "whisper" : trascrizione locale con openai-whisper (nessun dato inviato)
  - "gemini"  : upload su Google Files API + trascrizione con Gemini
"""

import subprocess
import tempfile
import time
from pathlib import Path

from config import (
    TRANSCRIPTION_BACKEND,
    AUDIO_MIME_TYPES,
    GEMINI_NATIVE_FORMATS,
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
                "Installa con: uv add openai-whisper\n"
                "Assicurati anche che 'ffmpeg' sia installato nel sistema."
            )
        print(f"Caricamento modello Whisper '{WHISPER_MODEL_SIZE}' (solo al primo avvio)...")
        _whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)
    return _whisper_model


def transcribe_with_whisper(audio_path: Path) -> str:
    """
    Trascrive un file audio localmente con Whisper.

    Non invia dati a server esterni. Richiede ffmpeg installato nel sistema.
    Ritorna il testo trascritto come stringa.
    """
    model = _get_whisper_model()
    print(f"   [Whisper] Trascrizione locale di '{audio_path.name}'...")
    result = model.transcribe(str(audio_path), language=WHISPER_LANGUAGE)
    return result["text"]


# ---------------------------------------------------------------------------
# Conversione formati non supportati
# ---------------------------------------------------------------------------

def _convert_to_m4a(audio_path: Path) -> Path:
    """
    Converte un file audio in .m4a (AAC) usando ffmpeg.

    Usato come preprocessing per formati non supportati nativamente da Gemini
    (es. .qta di Apple Voice Memos). Il file convertito viene salvato in una
    directory temporanea e cancellato automaticamente dopo l'uso.
    """
    tmp_dir = Path(tempfile.mkdtemp())
    out_path = tmp_dir / f"{audio_path.stem}.m4a"
    print(f"   [Converter] Conversione {audio_path.suffix} → .m4a...")
    try:
        subprocess.run(
            ["ffmpeg", "-i", str(audio_path), "-c:a", "aac", "-q:a", "2",
             "-y", str(out_path)],
            check=True,
            capture_output=True,
        )
    except FileNotFoundError:
        raise RuntimeError(
            "ffmpeg non trovato. Installalo con: brew install ffmpeg"
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Conversione ffmpeg fallita: {e.stderr.decode()}")
    return out_path


# ---------------------------------------------------------------------------
# Backend Gemini
# ---------------------------------------------------------------------------

def transcribe_with_gemini(audio_path: Path, api_pool: dict, max_retries: int = 3) -> str:
    """
    Trascrive un file audio tramite Google Files API + Gemini.

    Flusso: upload del file → attesa elaborazione → generate_content → cancellazione file.
    Il file viene eliminato dai server Google dopo la trascrizione.
    Ritenta l'intera sequenza in caso di errori di rete (es. SSL).
    Ritorna il testo trascritto come stringa.
    """
    from google import genai
    from google.genai import types

    api_key = next(iter(api_pool))
    client  = genai.Client(api_key=api_key)

    # Converti in .m4a se il formato non è supportato nativamente da Gemini
    tmp_file = None
    if audio_path.suffix.lower() not in GEMINI_NATIVE_FORMATS:
        audio_path = _convert_to_m4a(audio_path)
        tmp_file = audio_path

    mime_type = AUDIO_MIME_TYPES.get(audio_path.suffix.lower(), "audio/mp4")

    last_error = None
    for attempt in range(1, max_retries + 1):
        uploaded = None
        try:
            if attempt > 1:
                print(f"   [Gemini] Tentativo {attempt}/{max_retries}...")
            print(f"   [Gemini] Upload di '{audio_path.name}' ({mime_type})...")
            uploaded = client.files.upload(
                file=str(audio_path),
                config=types.UploadFileConfig(mime_type=mime_type, display_name=audio_path.name),
            )
            _wait_for_file_active(client, uploaded)

            print(f"   [Gemini] Trascrizione in corso...")
            response = client.models.generate_content(
                model=MODEL_TRANSCRIBER,
                contents=[
                    types.Part.from_uri(file_uri=uploaded.uri, mime_type=mime_type),
                    PROMPT_TRANSCRIBER,
                ],
            )
            return response.text

        except Exception as e:
            last_error = e
            print(f"   [Gemini] Errore (tentativo {attempt}/{max_retries}): {e}")
            if attempt < max_retries:
                time.sleep(5 * attempt)
        finally:
            if uploaded:
                try:
                    client.files.delete(name=uploaded.name)
                    print(f"   [Gemini] File eliminato dai server Google.")
                except Exception:
                    pass

    # Pulizia file temporaneo anche in caso di fallimento totale
    if tmp_file and tmp_file.exists():
        tmp_file.unlink()
        tmp_file.parent.rmdir()

    raise RuntimeError(f"Trascrizione fallita dopo {max_retries} tentativi: {last_error}")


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
    Trascrive un file audio nel testo usando il backend configurato.

    Parametri:
      audio_path : percorso al file audio da trascrivere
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
