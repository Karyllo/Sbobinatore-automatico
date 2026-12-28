import csv
from pathlib import Path
from google.genai import types

# --- Directory ---
INPUT_AUDIO_DIR  = Path("input_audio")          # file audio o video sorgente
INPUT_DIR        = Path("input_trascrizioni")    # trascrizioni .md (input pipeline)
OUTPUT_DIR       = Path("output_appunti")        # dispense finali
CACHE_DIR        = Path(".cache")                # pezzi già fatti, per riprendere dopo un errore

# ---------------------------------------------------------------------------
# LINGUA
# ---------------------------------------------------------------------------

# Lingua attiva: "it" | "en" | "es" (una per ogni colonna di lingue.csv)
# Controlla i prompt inviati ai modelli e la lingua di trascrizione Whisper.
LANGUAGE = "it"

# Lingua degli appunti: di solito la stessa della lezione. Per una lezione in spagnolo con gli appunti in italiano:
# LANGUAGE = "es" e NOTES_LANGUAGE = "it"
NOTES_LANGUAGE = LANGUAGE

# ---------------------------------------------------------------------------
# TRASCRIZIONE AUDIO
# ---------------------------------------------------------------------------

# Backend attivo: "gemini" (API Google, basta la chiave) | "whisper" (locale, da installare a parte)
TRANSCRIPTION_BACKEND = "gemini"

# File accettati in input_audio/. Dai video si estrae l'audio da soli, con ffmpeg.
AUDIO_EXTENSIONS = {".mp3", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".flac", ".aiff", ".wma", ".qta"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".wmv"}

# Gemini trascrive a pezzi di questa durata
SEGMENT_MINUTES = 10
SILENCE_MARK = "[SILENZIO]"      # risposta chiesta al modello quando nel pezzo non parla nessuno (es. la pausa)

# --- Impostazioni Whisper (backend "whisper") ---
# Si usa avviando con: avvia.bat whisper-gpu (scheda NVIDIA) oppure avvia.bat whisper (processore)
# Modello: "auto" sceglie "turbo" con la scheda NVIDIA e "small" sul processore.
# Oppure: tiny | base | small | medium | large-v3 | turbo (più grande = più accurato ma più lento)
WHISPER_MODEL_SIZE = "auto"
WHISPER_LANGUAGE   = LANGUAGE   # segue automaticamente la lingua attiva

# --- Impostazioni Gemini Transcriber (backend "gemini") ---
# Usa solo modelli con "transcribe" nel nome: quelli generici possono saltare pezzi di lezione (visto con flash-lite).
MODEL_TRANSCRIBER = "gemini-transcribe-1"
MODEL_TRANSCRIBER_FALLBACK = "gemini-3.5-transcribe"      # se il primo è sovraccarico o ha finito la quota

# --- Parametri di elaborazione ---
MAX_REFINER_RETRIES = 3
MAX_NOTES_RETRIES = 5
CHUNK_SIZE_WORDS = 850
MAX_CONCURRENT_WORKERS = 5

# Parole di contesto passate al refiner dal chunk precedente/successivo
CONTEXT_WINDOW_WORDS = 100

DAILY_QUOTA_MESSAGE = "quota giornaliera di Gemini finita: rilancia domani dopo le 9, si riprende da qui"

# Rate limit per modello (richieste al minuto)
LITE_RATE_LIMIT = 30
THINKING_RATE_LIMIT = 10

MISSING_MODEL_MESSAGE = "il modello {model} non esiste più: cambialo in config.py (README, «Aggiornare i modelli Gemini»)"

# ID dei modelli Gemini
# Sul piano gratuito ogni modello ha una quota giornaliera separata: usarne uno diverso per ogni fase
# evita che la trascrizione consumi le richieste che servono agli appunti.
MODEL_REFINER = "gemini-flash-lite-latest"      # "latest": Google lo aggiorna da solo
MODEL_NOTES   = "gemini-4-helium"
MODEL_NOTES_FALLBACK = "gemini-4-hydrogen"      # se il primo ha finito la quota o continua a dare errore (più lento)

# --- Safety settings ---
SAFETY_SETTINGS = [
    types.SafetySetting(category="HARM_CATEGORY_HARASSMENT",        threshold="BLOCK_ONLY_HIGH"),
    types.SafetySetting(category="HARM_CATEGORY_HATE_SPEECH",       threshold="BLOCK_ONLY_HIGH"),
    types.SafetySetting(category="HARM_CATEGORY_SEXUALLY_EXPLICIT", threshold="BLOCK_ONLY_HIGH"),
    types.SafetySetting(category="HARM_CATEGORY_DANGEROUS_CONTENT", threshold="BLOCK_ONLY_HIGH"),
]

# ---------------------------------------------------------------------------
# PROMPT: in lingue.csv, una riga per testo e una colonna per lingua
# ---------------------------------------------------------------------------

def leggi_lingue(file: Path = Path(__file__).resolve().parent / "lingue.csv") -> dict[str, dict[str, str]]:
    """Sigla della lingua → i suoi testi. Accetta anche il punto e virgola, che Excel in italiano usa quando salva."""
    with open(file, encoding="utf-8-sig", newline="") as f:
        intestazione = f.readline()
        f.seek(0)
        righe = list(csv.DictReader(f, delimiter=";" if ";" in intestazione else ","))
    lingue = [c for c in righe[0] if c and c not in ("testo", "nota")]
    return {l: {r["testo"]: (r[l] or "").replace("\r\n", "\n") for r in righe if r["testo"]} for l in lingue}


_LINGUE = leggi_lingue()
for _l in (LANGUAGE, NOTES_LANGUAGE):
    if _l not in _LINGUE:
        raise SystemExit(f"Lingua non disponibile: '{_l}' in config.py. Puoi scegliere: {', '.join(_LINGUE)}")
    if _vuoti := [k for k, v in _LINGUE[_l].items() if not v.strip()]:
        raise SystemExit(f"In lingue.csv, colonna '{_l}', mancano questi testi: {', '.join(_vuoti)}")
PROMPT = _LINGUE[LANGUAGE]                      # per trascrivere e ripulire
PROMPT_APPUNTI = _LINGUE[NOTES_LANGUAGE]        # per scrivere gli appunti
# in fondo alle istruzioni per gli appunti; se la lezione è in un'altra lingua si chiede anche di tradurre
EXTRA_APPUNTI = PROMPT_APPUNTI["appunti_extra"] + ("\n\n" + PROMPT_APPUNTI["traduzione"] if NOTES_LANGUAGE != LANGUAGE else "")
