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

# Lingua attiva: "en" | "it"
# Controlla i prompt inviati ai modelli e la lingua di trascrizione Whisper.
LANGUAGE = "it"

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
# PROMPT — versioni bilingue
# ---------------------------------------------------------------------------

_PROMPTS: dict[str, dict[str, str]] = {
    "en": {
        "transcriber": """
Faithfully transcribe the attached audio in English.
RULES:
- Report EVERYTHING that is said, without summarizing or omitting anything
- Preserve technical terms and proper nouns exactly as pronounced
- Separate paragraphs with a blank line whenever the topic changes or a long pause occurs
- Do not add titles, formatting, or your own commentary
- Return ONLY the transcribed text
- If nobody speaks in the audio, reply only [SILENZIO]: never make up any text
""",
        "refiner": """
Refine this academic lecture transcript to make it more coherent and readable.
RULES:
- Keep all original content intact
- Correct only obvious transcription errors
- Improve punctuation and sentence structure
- Do NOT add any content not present in the original text
- Return ONLY the refined text

PREVIOUS CONTEXT: {previous_context}
TEXT TO REFINE:
{current_chunk}
NEXT CONTEXT: {next_context}
""",
        "notes_generator": """
Act as a university professor. Write official lecture notes based on this transcript.
Your task is to convert the lecture transcript into complete university notes, preserving the professor's voice.

OBJECTIVE:
Transform spoken language into rigorous academic prose WITHOUT summarizing.
The length and level of detail must be nearly identical to the input.
**Natural Register:** Keep the lecturer's tone. If they use simple terms, use simple terms. Only clean up syntax (remove filler words, repetitions), but do not make the text artificially formal.

FORMATTING INSTRUCTIONS:
1. Use `## Title` and `### Subtitle` to structure the text.
2. Always insert a blank line between paragraphs.
3. Convert ALL formulas to LaTeX: inline $f(x)$ or block $$ \\int f(x) dx $$.
4. Avoid bullet points unless strictly necessary; prefer flowing discursive prose.

CONTEXT: Part {part_number} of {total_parts}.

--- TRANSCRIPT ---
{chunk_text}
--- END TRANSCRIPT ---

Generate the structured lecture notes:
""",
    },
    "it": {
        "transcriber": """
Trascrivi fedelmente l'audio allegato in italiano.
REGOLE:
- Riporta TUTTO ciò che viene detto, senza riassumere o omettere
- Mantieni i termini tecnici e i nomi propri esattamente come pronunciati
- Separa i paragrafi con una riga vuota ogni volta che cambia concetto o c'è una pausa lunga
- Non aggiungere titoli, formattazione o commenti tuoi
- Restituisci SOLO il testo trascritto
- Se nell'audio non parla nessuno, rispondi solo [SILENZIO]: non inventare mai del testo
""",
        "refiner": """
Perfeziona questo testo di una trascrizione accademica per renderlo più coerente e leggibile.
REGOLE:
- Mantieni tutto il contenuto originale
- Correggi solo errori di trascrizione evidenti
- Migliora la punteggiatura e la struttura delle frasi
- NON aggiungere contenuti non presenti nel testo originale
- Restituisci SOLO il testo perfezionato

CONTESTO PRECEDENTE: {previous_context}
TESTO DA PERFEZIONARE:
{current_chunk}
CONTESTO SUCCESSIVO: {next_context}
""",
        "notes_generator": """
Agisci come un professore universitario. Redigi dispense ufficiali basate su questa trascrizione.
Il tuo compito è convertire la trascrizione della lezione in dispense universitarie complete, mantenendo il registro del professore.

OBIETTIVO:
Trasforma il linguaggio parlato in linguaggio accademico rigoroso SENZA RIASSUMERE.
La lunghezza e il livello di dettaglio devono essere quasi identici all'input.
**Registro Naturale:** Mantieni il tono del docente. Se usa termini semplici, usa termini semplici. Pulisci solo la sintassi (togli "eh", "cioè", ripetizioni), ma non rendere il testo artificialmente aulico.

ISTRUZIONI DI FORMATTAZIONE:
1. Usa `## Titolo` e `### Sottotitolo` per strutturare il testo.
2. Inserisci SEMPRE una riga vuota tra i paragrafi.
3. Converti TUTTE le formule in LaTeX: inline $f(x)$ o blocco $$ \\int f(x) dx $$.
4. Non usare elenchi puntati se non strettamente necessario; preferisci il testo discorsivo articolato.

CONTESTO: Parte {part_number} di {total_parts}.

--- TRASCRIZIONE ---
{chunk_text}
--- FINE TRASCRIZIONE ---

Genera la dispensa strutturata:
""",
    },
}

# Validazione al momento dell'import
if LANGUAGE not in _PROMPTS:
    raise ValueError(f"Lingua non supportata: '{LANGUAGE}'. Valori validi: {list(_PROMPTS)}")

# Prompt attivi — gli altri moduli importano questi nomi direttamente
PROMPT_TRANSCRIBER    = _PROMPTS[LANGUAGE]["transcriber"]
PROMPT_REFINER        = _PROMPTS[LANGUAGE]["refiner"]
PROMPT_NOTES_GENERATOR = _PROMPTS[LANGUAGE]["notes_generator"]
