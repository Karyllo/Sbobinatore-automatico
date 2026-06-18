from pathlib import Path
from google.genai import types

# --- Directory ---
INPUT_AUDIO_DIR  = Path("input_audio")          # file audio sorgente
INPUT_DIR        = Path("input_trascrizioni")    # trascrizioni .md (input pipeline)
OUTPUT_DIR       = Path("output_appunti")        # dispense finali

# ---------------------------------------------------------------------------
# LINGUA
# ---------------------------------------------------------------------------

# Lingua attiva: "en" | "it"
# Controlla i prompt inviati ai modelli e la lingua di trascrizione Whisper.
LANGUAGE = "en"

# ---------------------------------------------------------------------------
# TRASCRIZIONE AUDIO
# ---------------------------------------------------------------------------

# Backend attivo: "whisper" (locale, nessun dato inviato) | "gemini" (API Google)
TRANSCRIPTION_BACKEND = "whisper"

# Estensioni audio supportate da entrambi i backend
AUDIO_EXTENSIONS = {".mp3", ".mp4", ".m4a", ".wav", ".ogg", ".flac", ".webm", ".aiff", ".qta"}

# Formati supportati nativamente da Gemini — gli altri vengono convertiti in .m4a prima dell'upload
GEMINI_NATIVE_FORMATS = {".mp3", ".mp4", ".m4a", ".wav", ".ogg", ".flac", ".webm", ".aiff"}

# Mappa estensione → MIME type (usata dal backend Gemini per l'upload)
AUDIO_MIME_TYPES: dict[str, str] = {
    ".mp3":  "audio/mpeg",
    ".mp4":  "audio/mp4",
    ".m4a":  "audio/mp4",
    ".wav":  "audio/wav",
    ".ogg":  "audio/ogg",
    ".flac": "audio/flac",
    ".webm": "audio/webm",
    ".aiff": "audio/aiff",
}

# --- Impostazioni Whisper (backend "whisper") ---
# Dimensione modello: tiny | base | small | medium | large
# Più grande = più accurato ma più lento e più RAM richiesta
WHISPER_MODEL_SIZE = "medium"
WHISPER_LANGUAGE   = LANGUAGE   # segue automaticamente la lingua attiva

# --- Impostazioni Gemini Transcriber (backend "gemini") ---
# Gemini 1.5 Pro ha la finestra di contesto audio più lunga (fino a ~9.5h)
MODEL_TRANSCRIBER = "gemini-2.5-flash"

# --- Parametri di elaborazione ---
MAX_REFINER_RETRIES = 3
MAX_NOTES_RETRIES = 5
CHUNK_SIZE_WORDS = 850
MAX_CONCURRENT_WORKERS = 5

# Parole di contesto passate al refiner dal chunk precedente/successivo
CONTEXT_WINDOW_WORDS = 100

# Rate limit per modello (richieste al minuto)
LITE_RATE_LIMIT = 30
THINKING_RATE_LIMIT = 10

# ID dei modelli Gemini
MODEL_REFINER = "gemini-3.1-flash-lite-preview"
MODEL_NOTES   = "gemini-3-flash-preview"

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
