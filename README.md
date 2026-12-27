# Sbobinatore Automatico

Dalla registrazione di una lezione (audio **o video**) agli appunti in Markdown, con titoli e formule.

## Come si usa

1. **Scarica** il programma: pulsante verde **Code → Download ZIP** in questa pagina, poi estrai la cartella.
2. **Metti la registrazione** nella cartella `input_audio`.
3. **Avvia:**
   - **Windows:** doppio clic su `avvia.bat`
   - **Mac:** doppio clic su `avvia.command`
   - **Linux:** `sh avvia.command` da un terminale aperto nella cartella

Gli appunti escono in `output_appunti`.

**La prima volta** il programma scarica da solo quello che gli serve e ti chiede una chiave di Google AI Studio: si crea gratis su [aistudio.google.com/apikey](https://aistudio.google.com/apikey) e si incolla una volta sola. Non devi installare Python, ffmpeg o altro.

> **Se il sistema blocca l'avvio** perché il file arriva da internet:
> su Windows «Ulteriori informazioni» → «Esegui comunque»; su Mac Impostazioni di Sistema → Privacy e sicurezza → «Apri comunque».

## Cose utili da sapere

- **Formati:** audio `.mp3 .m4a .aac .wav .ogg .opus .flac .aiff .wma .qta`, video `.mp4 .mov .m4v .mkv .avi .webm .wmv`. Dai video l'audio si estrae da solo.
- **Limite giornaliero:** il piano gratuito di Google permette un certo numero di richieste al giorno. Se finiscono a metà, trovi un file `_INCOMPLETO`: rilancia il giorno dopo e il programma rifà solo le parti mancanti.
- **Rifare una lezione:** sposta o cancella il suo file in `output_appunti` e rilancia. Per rifare anche la trascrizione, fai lo stesso in `input_trascrizioni`.
- **Hai già una trascrizione?** Mettila come file `.md` in `input_trascrizioni` e salta la registrazione.
- **Privacy:** la registrazione viene caricata sui server di Google per la trascrizione e cancellata subito dopo. Il piano gratuito può usare i contenuti per migliorare i prodotti Google. Controlla di avere il permesso di usare la registrazione.
- **La chiave** sta nel file `.env`: non condividerlo con nessuno, neanche quando passi la cartella a un'altra persona.

## Impostazioni (facoltative)

Sono in `config.py`. Le più utili:

| Parametro | Predefinito | Cosa fa |
|---|---|---|
| `LANGUAGE` | `"it"` | lingua degli appunti: `"it"` o `"en"` |
| `TRANSCRIPTION_BACKEND` | `"gemini"` | chi trascrive: `"gemini"` o `"whisper"` |
| `MODEL_TRANSCRIBER` | `gemini-3.5-flash` | modello per la trascrizione |
| `MODEL_REFINER` | `gemini-3.1-flash-lite` | modello che ripulisce il testo |
| `MODEL_NOTES` | `gemini-4-helium` | modello che scrive gli appunti |

Ogni modello ha una quota giornaliera separata: per questo le tre fasi ne usano tre diversi.

### Trascrivere sul proprio computer con Whisper

Utile se hai una **scheda NVIDIA** o se non vuoi mandare la registrazione a Google. Gli appunti li scrive comunque Gemini, quindi la chiave serve lo stesso e il testo della trascrizione viene inviato.

1. Apri il terminale nella cartella del programma e scrivi **una** di queste righe:

   ```bash
   uv sync --extra whisper-gpu   # con scheda NVIDIA: scarica più di 1 GB di librerie
   uv sync --extra whisper       # senza: più leggero, ma lento e meno preciso
   ```

2. In `config.py` metti `TRANSCRIPTION_BACKEND = "whisper"`.
3. Avvia come al solito. La prima volta scarica anche il modello.

Con la scheda NVIDIA usa il modello `turbo`, senza usa `small`: si cambia con `WHISPER_MODEL_SIZE`. Non serve installare CUDA, bastano i driver aggiornati della scheda.

## Com'è fatto

| File | Cosa fa |
|---|---|
| `main.py` | trova le registrazioni e lancia le due fasi |
| `transcriber.py` | estrae l'audio, lo divide in pezzi da 45 minuti e lo trascrive |
| `chunker.py` | divide la trascrizione in blocchi da circa 850 parole |
| `workers.py` | ripulisce ogni blocco e scrive gli appunti |
| `pipeline.py` | mette in fila i blocchi e salva il risultato |
| `cache.py` | conserva le parti già fatte, per riprendere |
| `api_pool.py`, `rate_limiter.py` | chiave, limiti al minuto, tempi massimi |
| `config.py` | impostazioni e prompt |
