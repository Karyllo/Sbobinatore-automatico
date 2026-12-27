# Sbobinatore Automatico

Dalla registrazione di una lezione (audio **o video**) agli appunti in Markdown, con titoli e formule.

**Non devi installare niente prima.** Python e il resto si scaricano da soli al primo avvio, e solo quello che serve. Ti serve una chiave gratuita di Google, che si crea su [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

## Installazione da terminale

**Windows** (PowerShell):

```powershell
git clone https://github.com/Karyllo/Sbobinatore-automatico.git
cd Sbobinatore-automatico
.\avvia.bat
```

**Mac e Linux:**

```bash
git clone https://github.com/Karyllo/Sbobinatore-automatico.git
cd Sbobinatore-automatico
sh avvia.command
```

Al primo avvio incolla la chiave quando te la chiede. Fatto.

Se il terminale dice che `git` non esiste: su Windows scrivi `winget install --id Git.Git -e`, poi chiudi e riapri il terminale; su Mac scrivi `xcode-select --install`.

## Aggiornamento da terminale

Apri il terminale nella cartella del programma e scrivi:

```bash
git pull
```

Poi avvia come al solito. Chiave, trascrizioni e appunti restano al loro posto.

Se dice che hai modifiche locali (per esempio in `config.py`), scrivi `git stash` e ripeti `git pull`: le tue modifiche vengono messe da parte, non cancellate.

**Se avevi la versione di prima, che installava Whisper:** dopo `git pull` scrivi una volta `uv sync`, che toglie quello che non serve più.

## Senza terminale

Pulsante verde **Code → Download ZIP** in questa pagina, estrai la cartella e fai doppio clic su `avvia.bat` (Windows) o `avvia.command` (Mac).

Per aggiornare, scarica lo ZIP nuovo e copia nella cartella nuova `.env`, `input_trascrizioni` e `output_appunti` da quella vecchia.

## Uso

1. Metti la registrazione nella cartella `input_audio`.
2. Avvia: `.\avvia.bat` su Windows, `sh avvia.command` su Mac e Linux, oppure doppio clic sullo stesso file.
3. Trovi gli appunti in `output_appunti`.

## Se qualcosa non va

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
| `MODEL_TRANSCRIBER` | `gemini-3.5-flash` | modello per la trascrizione |
| `MODEL_REFINER` | `gemini-3.1-flash-lite` | modello che ripulisce il testo |
| `MODEL_NOTES` | `gemini-4-helium` | modello che scrive gli appunti |

Ogni modello ha una quota giornaliera separata: per questo le tre fasi ne usano tre diversi.

### Trascrivere sul proprio computer con Whisper

Utile se hai una **scheda NVIDIA** o se non vuoi mandare la registrazione a Google. Gli appunti li scrive comunque Gemini, quindi la chiave serve lo stesso e il testo della trascrizione viene inviato.

Basta aggiungere una parola all'avvio, dal terminale nella cartella del programma. La prima volta scarica anche Whisper:

| | Windows | Mac e Linux |
|---|---|---|
| **Con scheda NVIDIA** (scarica più di 1 GB) | `.\avvia.bat whisper-gpu` | `sh avvia.command whisper-gpu` |
| **Senza scheda** (lento e meno preciso) | `.\avvia.bat whisper` | `sh avvia.command whisper` |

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
