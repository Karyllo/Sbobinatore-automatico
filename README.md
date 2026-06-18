# Sbobinatore Automatico

Strumento per la generazione automatica di dispense universitarie a partire da registrazioni audio di lezioni. Il flusso completo va dall'audio grezzo alla dispensa formattata in Markdown.

---

## Indice

- [Panoramica](#panoramica)
- [Architettura](#architettura)
- [Flusso di lavoro](#flusso-di-lavoro)
- [Struttura del progetto](#struttura-del-progetto)
- [Installazione](#installazione)
- [Configurazione](#configurazione)
- [Utilizzo](#utilizzo)
- [Moduli](#moduli)
- [Gestione degli errori e resilienza](#gestione-degli-errori-e-resilienza)
- [Formati audio supportati](#formati-audio-supportati)
- [Note tecniche](#note-tecniche)

---

## Panoramica

**Sbobinatore** automatizza tre operazioni distinte:

1. **Trascrizione audio → testo** usando OpenAI Whisper (locale) o Google Gemini API
2. **Raffinamento della trascrizione** con Gemini Flash-Lite per correggere errori, punteggiatura e struttura
3. **Generazione di dispense accademiche** con Gemini (modalità Thinking) che trasforma il parlato informale in testo rigoroso con formule LaTeX e struttura con titoli e sottotitoli

L'intero processo è parallelo e fault-tolerant: un errore su un chunk non blocca l'elaborazione degli altri.

---

## Architettura

```
┌─────────────────────────────────────────────────────────┐
│                        main.py                          │
│  - Carica chiavi API                                    │
│  - Crea pool API con rate limiter                       │
│  - Fase 0: Trascrizione audio → MD                      │
│  - Fase 1: Avvia pipeline per ogni trascrizione         │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│                     pipeline.py                         │
│  1. Legge trascrizione                                  │
│  2. Divide in chunk (chunker.py)                        │
│  3. Raffina chunk in parallelo (workers.refine_chunk)   │
│  4. Genera dispense in parallelo (workers.gen_notes)    │
│  5. Assembla e salva output                             │
└────────────────────────┬────────────────────────────────┘
                         │
         ┌───────────────┴───────────────┐
         ▼                               ▼
┌────────────────┐             ┌─────────────────────┐
│  transcriber   │             │      workers.py      │
│  - Whisper     │             │  - refine_chunk()    │
│  - Gemini API  │             │  - gen_notes_chunk() │
│  - Conversione │             │  ThreadPoolExecutor  │
│    .qta → .m4a │             └─────────────────────┘
└────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│               api_pool.py + rate_limiter.py             │
│  - Pool di chiavi API con round-robin                   │
│  - Sliding-window rate limiter thread-safe              │
│  - Rate limit separato per modello lite / thinking      │
└─────────────────────────────────────────────────────────┘
```

---

## Flusso di lavoro

```
input_audio/
  └── lezione.m4a (o .mp3, .wav, .qta, ...)
          │
          │  [Fase 0] transcriber.py
          │  Backend: Whisper (locale) o Gemini API
          ▼
input_trascrizioni/
  └── lezione.md  ← trascrizione grezza
          │
          │  [Fase 1 - Step A] chunker.py
          │  Divide in chunk da ~850 parole con overlap di 100
          ▼
  [chunk 1] [chunk 2] ... [chunk N]
          │
          │  [Fase 1 - Step B] workers.refine_chunk()
          │  Gemini Flash-Lite, max 5 worker paralleli
          │  Correzione errori, punteggiatura, struttura
          ▼
  [chunk 1 raffinato] ... [chunk N raffinato]
          │
          │  [Fase 1 - Step C] workers.generate_notes_chunk()
          │  Gemini Thinking (HIGH), max 5 worker paralleli
          │  Trasformazione in linguaggio accademico + LaTeX
          ▼
output_appunti/
  └── lezione_appunti.md  ← dispensa finale
```

---

## Struttura del progetto

```
Sbobinatore/
├── main.py                  # Entry point
├── config.py                # Configurazione centralizzata (modelli, prompt, limiti)
├── api_pool.py              # Caricamento chiavi API e creazione pool
├── rate_limiter.py          # Sliding-window rate limiter thread-safe
├── chunker.py               # Suddivisione testo in chunk
├── transcriber.py           # Trascrizione audio (Whisper o Gemini)
├── workers.py               # Worker thread per raffinamento e generazione
├── pipeline.py              # Orchestrazione della pipeline completa
├── pyproject.toml           # Dipendenze del progetto (gestite con uv)
├── uv.lock                  # Lock file delle dipendenze
├── .env                     # Chiavi API Google (non committato)
├── .env.example             # Template per .env
├── .gitignore
├── input_audio/             # File audio sorgente (non committati)
├── input_trascrizioni/      # Trascrizioni .md (non committate)
└── output_appunti/          # Dispense generate (non committate)
```

---

## Installazione

### Prerequisiti

- Python >= 3.14
- [uv](https://github.com/astral-sh/uv) (package manager)
- [ffmpeg](https://ffmpeg.org/) (richiesto da Whisper e per la conversione di formati audio)

### Passaggi

```bash
# 1. Clona il repository
git clone https://github.com/Karyllo/Sbobinatore-automatico.git
cd Sbobinatore-automatico

# 2. Installa le dipendenze con uv
uv sync

# 3. Attiva il virtual environment
source .venv/bin/activate   # Linux/macOS
.venv\Scripts\activate      # Windows

# 4. Copia il template delle variabili d'ambiente
cp .env.example .env
# Apri .env e inserisci la tua chiave API Google
```

### Installazione ffmpeg

```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg

# Windows (con winget)
winget install ffmpeg
```

---

## Configurazione

### Chiavi API (`/.env`)

Il progetto supporta più chiavi API Google per distribuire le richieste e aumentare il throughput:

```env
GOOGLE_API_KEY_ACCOUNT1=AIza...
GOOGLE_API_KEY_ACCOUNT2=AIza...   # opzionale
GOOGLE_API_KEY_ACCOUNT3=AIza...   # opzionale
```

Con più chiavi, i worker vengono assegnati a chiavi diverse in round-robin, raddoppiando/triplicando il numero di richieste parallele possibili.

### Parametri principali (`config.py`)

| Parametro | Default | Opzioni | Descrizione |
|-----------|---------|---------|-------------|
| `LANGUAGE` | `"en"` | `"en"`, `"it"` | Lingua dei prompt e dell'output |
| `TRANSCRIPTION_BACKEND` | `"whisper"` | `"whisper"`, `"gemini"` | Backend per la trascrizione audio |
| `WHISPER_MODEL_SIZE` | `"medium"` | `tiny`, `base`, `small`, `medium`, `large` | Dimensione modello Whisper (qualità vs velocità) |
| `CHUNK_SIZE_WORDS` | `850` | intero | Parole per chunk nel processing |
| `CONTEXT_WINDOW_WORDS` | `100` | intero | Parole di contesto passate tra chunk adiacenti |
| `MAX_CONCURRENT_WORKERS` | `5` | intero | Worker paralleli massimi |
| `LITE_RATE_LIMIT` | `30` | intero | Richieste/minuto per modelli Flash-Lite |
| `THINKING_RATE_LIMIT` | `10` | intero | Richieste/minuto per modelli Thinking |
| `MAX_REFINER_RETRIES` | `3` | intero | Tentativi massimi per il raffinamento |
| `MAX_NOTES_RETRIES` | `5` | intero | Tentativi massimi per la generazione dispense |

### Modelli Gemini utilizzati

| Fase | Modello | Motivo |
|------|---------|--------|
| Trascrizione audio | `gemini-2.5-flash` | Finestra contesto audio lunga (~9.5h) |
| Raffinamento | `gemini-3.1-flash-lite-preview` | Veloce, economico, sufficiente per correzioni |
| Generazione dispense | `gemini-3-flash-preview` | Modalità Thinking per output strutturato e rigoroso |

### Backend di trascrizione

**Whisper (default)**
- Elaborazione locale, nessun dato inviato a server esterni
- Richiede più RAM e tempo
- Modelli: da `tiny` (veloce, meno accurato) a `large` (lento, più accurato)

**Gemini API**
- Carica il file su Google Files API, trascrive, poi lo cancella automaticamente
- Più veloce su file lunghi
- Richiede connessione e consuma quota API
- Supporta nativamente: `.mp3`, `.mp4`, `.m4a`, `.wav`, `.ogg`, `.flac`, `.webm`, `.aiff`
- Formati non supportati (es. `.qta`) vengono convertiti in `.m4a` tramite ffmpeg prima dell'upload

---

## Utilizzo

### Avvio base

```bash
python main.py
```

Il programma:
1. Cerca file audio in `input_audio/` e trascrive quelli senza `.md` corrispondente in `input_trascrizioni/`
2. Cerca `.md` in `input_trascrizioni/` e genera dispense per quelli senza `*_appunti.md` in `output_appunti/`

### Solo trascrizione (senza rigenerare le dispense)

Basta avere i file `.md` già presenti in `input_trascrizioni/`. La Fase 1 verrà saltata automaticamente se il file di output esiste già.

### Solo generazione dispense (skip trascrizione)

Posiziona i file `.md` direttamente in `input_trascrizioni/` e lascia vuota la cartella `input_audio/`. Il programma salterà la Fase 0.

### Struttura output

Il file finale viene salvato come:

```
output_appunti/
  └── {nome_file_originale}_appunti.md
```

Ogni sezione della dispensa è separata da `---`. Se un chunk ha generato un errore non recuperabile, nel file comparirà un banner:

```
⚠️ ERRORE nella generazione di questa sezione. Testo originale:
[testo del chunk raffinato]
```

---

## Moduli

### `main.py`

Entry point. Coordina le due fasi principali:
- Carica le chiavi API e crea il pool
- Crea le directory necessarie se non esistono
- Itera i file audio per la trascrizione (Fase 0), skippando quelli già trascritti
- Itera le trascrizioni per la generazione delle dispense (Fase 1), skippando quelle già elaborate

---

### `config.py`

Configurazione centralizzata. Contiene:
- Percorsi directory (`INPUT_AUDIO_DIR`, `INPUT_DIR`, `OUTPUT_DIR`)
- Parametri di comportamento (lingua, backend, dimensione chunk, worker, rate limit)
- Prompt in italiano e inglese per ciascuna fase (trascrizione, raffinamento, generazione)
- Safety settings per le API Gemini
- Mappa MIME type per i formati audio supportati

---

### `api_pool.py`

Gestione del pool di chiavi API:

```python
load_api_keys() -> list[str]
```
Legge le chiavi `GOOGLE_API_KEY_ACCOUNT1`, `ACCOUNT2`, ... dal file `.env`. Si ferma alla prima chiave mancante.

```python
create_api_pool(keys: list[str]) -> dict
```
Per ogni chiave crea due `RateLimiter` separati (uno per i modelli lite, uno per i modelli thinking) e li raggruppa in un dizionario.

```python
safe_api_call(client, model_id, prompt, config) -> (text | None, error | None)
```
Esegue una chiamata API e ritorna una tupla `(testo_risposta, None)` in caso di successo o `(None, messaggio_errore)` in caso di fallimento, senza sollevare eccezioni.

---

### `rate_limiter.py`

```python
class RateLimiter:
    def __init__(self, requests_per_minute: int)
    def acquire()
```

Implementa un **sliding-window rate limiter** thread-safe usando `collections.deque` e `threading.Lock`. Il metodo `acquire()` blocca il thread chiamante finché non è disponibile uno slot nella finestra temporale di 60 secondi. Usa `time.monotonic()` per resistenza agli aggiustamenti dell'orologio di sistema.

---

### `chunker.py`

```python
chunk_text(raw: str) -> list[str]
```
Normalizza gli spazi nel testo e lo divide in chunk da `CHUNK_SIZE_WORDS` parole ciascuno, distribuendo uniformemente le parole in eccesso sui primi chunk.

```python
split_mechanically(text: str, num_chunks: int) -> list[str]
```
Funzione interna che esegue la suddivisione effettiva per parole.

---

### `transcriber.py`

```python
transcribe_audio(audio_path: Path, api_pool: dict) -> str
```
Dispatcher pubblico che delega al backend configurato in `config.TRANSCRIPTION_BACKEND`.

```python
transcribe_with_whisper(audio_path: Path) -> str
```
Carica il modello Whisper come singleton (una volta sola per sessione) e trascrive il file localmente senza inviare dati a server.

```python
transcribe_with_gemini(audio_path: Path, api_pool: dict, max_retries: int = 3) -> str
```
- Converte il file in `.m4a` se il formato non è supportato nativamente
- Carica il file su Google Files API
- Attende che lo stato del file diventi `ACTIVE` (polling con timeout 120s)
- Chiama Gemini per la trascrizione
- Cancella il file da Google al termine
- Riprova fino a `max_retries` volte in caso di errori SSL o di rete

```python
_convert_to_m4a(audio_path: Path) -> Path
```
Converte l'audio in `.m4a` (AAC) tramite ffmpeg. Usato come preprocessing per i formati non supportati da Gemini (es. `.qta` di Apple Voice Memo).

---

### `workers.py`

```python
refine_chunk(args: tuple) -> tuple[int, str]
```
Worker thread per il raffinamento. Riceve l'indice del chunk, il testo, i chunk adiacenti (per contesto), la chiave API e il pool. Acquisisce un token dal rate limiter, chiama Gemini Flash-Lite, e ritorna il chunk originale come fallback sicuro se tutti i tentativi falliscono.

```python
generate_notes_chunk(args: tuple) -> tuple[int, str | Exception]
```
Worker thread per la generazione dispense. Usa Gemini in modalità Thinking con livello `HIGH`. Implementa:
- **Rilevamento "muro di testo"**: se la risposta supera 500 caratteri ma contiene meno di 5 a capo, considera il risultato non formattato e riprova
- **Gestione quota**: se l'API restituisce un errore 429, attende 30-80 secondi prima di riprovare
- **Jitter**: attesa casuale di 1-3 secondi tra tentativi per evitare picchi di traffico
- Ritorna un oggetto `Exception` (non solleva) in caso di fallimento totale, permettendo alla pipeline di continuare con gli altri chunk

---

### `pipeline.py`

```python
process_transcription(file_path: Path, api_pool: dict)
```
Orchestratore principale. Esegue in sequenza:

1. Legge la trascrizione dal file `.md`
2. Divide il testo in chunk con `chunker.chunk_text()`
3. Raffina i chunk in parallelo con `ThreadPoolExecutor` e `refine_chunk()`
4. Genera le dispense in parallelo con `ThreadPoolExecutor` e `generate_notes_chunk()`
5. Assembla i risultati mantenendo l'ordine originale dei chunk
6. Inserisce banner di errore per i chunk falliti
7. Salva il file finale in `output_appunti/`

Il numero di worker è `min(numero_chiavi_API, MAX_CONCURRENT_WORKERS)`.

---

## Gestione degli errori e resilienza

| Scenario | Comportamento |
|----------|--------------|
| File audio già trascritto | Salta la trascrizione, usa il `.md` esistente |
| Dispensa già generata | Salta l'elaborazione, file di output già presente |
| Errore nel raffinamento | Fino a 3 retry; se tutti falliscono, usa il chunk originale (la pipeline non si interrompe) |
| Errore nella generazione dispense | Fino a 5 retry; se tutti falliscono, inserisce banner ⚠️ nel file di output |
| Quota API esaurita (429) | Attesa automatica di 30-80 secondi prima di riprovare |
| Formato audio non supportato | Conversione automatica in `.m4a` tramite ffmpeg |
| Errore SSL/rete su Gemini | Retry automatico fino a `max_retries` |
| Timeout upload file Gemini | Timeout 120s con messaggio di errore chiaro |

---

## Formati audio supportati

| Estensione | Whisper | Gemini (nativo) | Gemini (via conversione) |
|------------|---------|-----------------|--------------------------|
| `.mp3` | ✅ | ✅ | — |
| `.mp4` | ✅ | ✅ | — |
| `.m4a` | ✅ | ✅ | — |
| `.wav` | ✅ | ✅ | — |
| `.ogg` | ✅ | ✅ | — |
| `.flac` | ✅ | ✅ | — |
| `.webm` | ✅ | ✅ | — |
| `.aiff` | ✅ | ✅ | — |
| `.qta` | ✅ | — | ✅ (→ .m4a) |

---

## Note tecniche

### Rate limiting

Ogni chiave API ha due rate limiter indipendenti:
- **Lite** (30 req/min): usato dal refiner (`gemini-flash-lite`)
- **Thinking** (10 req/min): usato dal generatore dispense

Con N chiavi API, il throughput effettivo è N×30 req/min per il raffinamento e N×10 req/min per la generazione.

### Contesto tra chunk

Per mantenere la coerenza tra chunk adiacenti, il refiner riceve le ultime `CONTEXT_WINDOW_WORDS` parole del chunk precedente e le prime `CONTEXT_WINDOW_WORDS` del chunk successivo come contesto aggiuntivo nel prompt. Questo riduce le discontinuità nella trascrizione raffinata.

### Singleton Whisper

Il modello Whisper viene caricato in memoria una sola volta alla prima chiamata (pattern singleton). I modelli più grandi (`large`) richiedono diversi GB di RAM e diversi secondi di caricamento, quindi questo evita di ricaricarli per ogni file.

### Sicurezza

- Il file `.env` con le chiavi API non viene mai committato (incluso nel `.gitignore`)
- I file audio caricati su Google vengono cancellati automaticamente dopo la trascrizione
- I safety settings Gemini sono impostati su `BLOCK_ONLY_HIGH` per tutte le categorie di contenuto dannoso
- Nessun dato sensibile viene loggato a console

### Dipendenze

Gestite con [uv](https://github.com/astral-sh/uv):

```toml
[project]
requires-python = ">=3.14"
dependencies = [
    "google-genai",       # SDK Google AI (Gemini)
    "openai-whisper",     # Trascrizione locale
    "python-dotenv",      # Caricamento variabili d'ambiente
]
```
