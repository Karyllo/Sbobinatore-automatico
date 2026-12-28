# Sbobinatore Automatico

Dalla registrazione di una lezione (audio **o video**) agli appunti in Markdown, con titoli e formule.

**Non devi installare niente prima.** Python e il resto si scaricano da soli al primo avvio, e solo quello che serve. Ti serve una chiave gratuita di Google, che si crea su [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

## Dal browser, senza installare niente (versione di prova)

Apri **[karyllo.github.io/Sbobinatore-automatico](https://karyllo.github.io/Sbobinatore-automatico/)**, incolla la chiave (o più di una, se ne hai di account Google diversi), trascina le registrazioni (anche una cartella intera) e scarica gli appunti. Meglio con Chrome o Edge aggiornati; la scheda deve restare aperta mentre lavora. I file della pagina sono in `docs/`.

Se non va, o se vuoi usare Whisper, segui le istruzioni qui sotto.

## Come si apre il terminale

Il terminale è una finestra in cui scrivi un comando e premi Invio.

- **Windows:** apri in Esplora file la cartella in cui vuoi lavorare, clicca sulla barra in alto con il percorso, scrivi `powershell` e premi Invio.
- **Mac:** premi Cmd + Spazio, scrivi `Terminale` e premi Invio. Poi scrivi `cd`, uno spazio, trascina la cartella dentro la finestra e premi Invio.
- **Linux:** tasto destro dentro la cartella → «Apri nel terminale».
- **Linux dentro Windows (WSL, per esempio Ubuntu):** apri Ubuntu dal menu Start e segui le istruzioni per Linux. Vedi [Se usi WSL](#se-usi-wsl).

Per **installare** aprilo nella cartella in cui vuoi mettere il programma, per esempio Documenti. Per **aggiornare e avviare** aprilo nella cartella `Sbobinatore-automatico`.

## Installazione da terminale

Scrivi una riga alla volta e premi Invio dopo ognuna.

**Windows:**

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

Al primo avvio incolla la chiave quando te la chiede (su Windows si incolla con il tasto destro). Fatto.

Se il terminale dice che `git` non esiste: su Windows scrivi `winget install --id Git.Git -e`, poi chiudi e riapri il terminale; su Mac scrivi `xcode-select --install`; su Ubuntu e Debian `sudo apt install git`.

### Se usi WSL

WSL è il terminale Linux dentro Windows. Valgono i comandi di «Mac e Linux»: `avvia.bat` non serve.

- **Installa nella cartella di Linux** (quella in cui si apre il terminale), non sotto `/mnt/c`, dove tutto è più lento.
- **Per metterci le registrazioni**, dalla cartella `Sbobinatore-automatico` scrivi `explorer.exe .` (con il punto): si apre in Esplora file e trascini i file in `input_audio`. Gli appunti li trovi allo stesso modo in `output_appunti`.
- **Se hai una scheda NVIDIA** e vuoi usare Whisper: il driver si installa **solo in Windows**, mai dentro Linux. Se in WSL il comando `nvidia-smi` mostra la scheda, è a posto: usa `sh avvia.command whisper-gpu`.

## Aggiornamento da terminale

Nella cartella `Sbobinatore-automatico` scrivi:

```bash
git pull
```

Poi avvia come al solito: se servono librerie nuove le scarica da solo. Chiave, trascrizioni e appunti restano al loro posto.

Se dice che hai modifiche locali ("local changes"), scrivi `git stash` e ripeti `git pull`. Le tue modifiche a `config.py` vengono messe da parte: se ti servono ancora, rifalle nel file nuovo.

**Se avevi la versione di prima, che installava Whisper:** puoi scrivere una volta `uv sync`, che lo toglie e libera spazio. Non è obbligatorio.

## Senza terminale

Pulsante verde **Code → Download ZIP** in questa pagina, estrai la cartella e fai doppio clic su `avvia.bat` (Windows) o `avvia.command` (Mac).

Per aggiornare, scarica lo ZIP nuovo e copia nella cartella nuova `.env`, `input_trascrizioni` e `output_appunti` da quella vecchia.

## Uso

1. Metti la registrazione, audio o video, nella cartella `input_audio`.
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
| `LANGUAGE` | `"it"` | lingua della lezione: `"it"`, `"en"` o `"es"` (vedi [Aggiungere una lingua](#aggiungere-una-lingua)) |
| `NOTES_LANGUAGE` | come `LANGUAGE` | lingua degli appunti. Per avere in italiano gli appunti di una lezione in spagnolo: `LANGUAGE = "es"` e `NOTES_LANGUAGE = "it"`. La trascrizione resta nella lingua della lezione |
| `MODEL_…` | | i modelli di Gemini: vedi sotto |

### Aggiungere una lingua

I testi stanno in `lingue.csv`: una riga per ogni testo, una colonna per lingua. Si apre con Excel, Numbers o Fogli Google.

1. Aggiungi una colonna e nella prima riga scrivi la sigla della lingua, per esempio `fr` per il francese (sono le sigle di Whisper: `fr`, `de`, `pt`…).
2. Riempi la colonna traducendo i testi. Non tradurre le parole tra graffe, come `{chunk_text}`, e `[SILENZIO]`.
3. Salva di nuovo come CSV (UTF-8) e in `config.py` scrivi `LANGUAGE = "fr"`.

### Aggiornare i modelli Gemini

Google fa uscire modelli nuovi, ne ritira altri e a volte cambia i nomi. **Se tutto funziona, non cambiare niente:** un modello più nuovo non è per forza migliore, e nel piano gratuito può avere limiti più bassi di uno vecchio.

**Quando serve:** se nella finestra compare `il modello … non esiste più`. Se invece leggi `503` o `high demand` il modello è solo sovraccarico: basta riprovare più tardi.

**Come si fa:** prima prova `git pull`, perché il nome potrebbe essere già aggiornato. Altrimenti:

1. Apri l'[elenco dei modelli](https://ai.google.dev/gemini-api/docs/models). Per un modello ritirato, guarda prima la pagina [deprecations](https://ai.google.dev/gemini-api/docs/deprecations): indica il sostituto consigliato, anche quando è cambiato solo il nome.
2. Scegli i candidati con questa tabella:

   | Riga in `config.py` | Cosa fa | Ora è | Cosa cercare |
   |---|---|---|---|
   | `MODEL_TRANSCRIBER` | trascrive | `gemini-transcribe-1` | uno con **`transcribe`** nel nome, senza `live` |
   | `MODEL_TRANSCRIBER_FALLBACK` | trascrive, se il primo è occupato | `gemini-3.5-transcribe` | un altro con `transcribe`, senza `live` |
   | `MODEL_REFINER` | ripulisce il testo | `gemini-flash-lite-latest` | di solito niente: `latest` lo aggiorna Google. Se dà problemi, uno con `flash-lite` |
   | `MODEL_NOTES` | scrive gli appunti | `gemini-4-helium` | un modello di testo con «thinking». È la fase che conta di più per la qualità |
   | `MODEL_NOTES_FALLBACK` | scrive gli appunti, se il primo ha finito la quota o dà errore | `gemini-4-hydrogen` | un altro modello di testo con «thinking» |

3. Confronta i candidati su queste cose, in quest'ordine:
   - **è gratuito?** Nella pagina del modello, alla voce **Free Tier**, deve esserci «Free of charge»;
   - **quante richieste al giorno (RPD)?** Le vedi su [aistudio.google.com/rate-limit](https://aistudio.google.com/rate-limit) con il tuo account. Per una lezione di due ore servono circa 12 richieste per trascrivere e circa 15 per gli appunti: con un limite più basso ci vogliono più giorni;
   - **qual è il nome esatto?** È scritto alla voce **Model code**.
4. Apri `config.py` con un editor di testo (Blocco note va bene), sostituisci solo il nome tra virgolette e salva:

   ```python
   MODEL_NOTES   = "nome-del-modello-nuovo"
   ```

5. Prova con una registrazione corta e confronta il risultato con appunti fatti prima. Se è peggio, rimetti il nome vecchio (se esiste ancora) o prova un altro candidato.

**Da evitare:**

- per trascrivere, i modelli generici: nelle prove `flash-lite` saltava pezzi di lezione;
- i nomi con `image`, `tts`, `live`, `embedding`: fanno altro;
- i nomi con `preview`: possono sparire con due settimane di preavviso;
- lo stesso modello per appunti e pulizia: ogni modello ha una quota giornaliera separata, e così la finisci prima.

### Trascrivere sul proprio computer con Whisper

Utile se hai una **scheda NVIDIA** o se non vuoi mandare la registrazione a Google. Gli appunti li scrive comunque Gemini, quindi la chiave serve lo stesso e il testo della trascrizione viene inviato.

Basta aggiungere una parola all'avvio, dal terminale nella cartella del programma. La prima volta scarica anche Whisper:

| | Windows | Mac e Linux |
|---|---|---|
| **Con scheda NVIDIA** (scarica più di 1 GB) | `.\avvia.bat whisper-gpu` | `sh avvia.command whisper-gpu` |
| **Senza scheda** (lento e meno preciso) | `.\avvia.bat whisper` | `sh avvia.command whisper` |

Con la scheda NVIDIA usa il modello `turbo`, senza usa `small`: si cambia con `WHISPER_MODEL_SIZE`. Non serve installare CUDA, bastano i driver aggiornati della scheda. Con WSL vale la colonna «Mac e Linux» e il driver è quello di Windows. La parte con la scheda NVIDIA non è ancora stata provata su un computer vero: se non parte, usa la trascrizione normale con Gemini.

## Com'è fatto

| File | Cosa fa |
|---|---|
| `main.py` | trova le registrazioni e lancia le due fasi |
| `transcriber.py` | estrae l'audio, lo divide in pezzi da 10 minuti e lo trascrive |
| `chunker.py` | divide la trascrizione in blocchi da circa 850 parole |
| `workers.py` | ripulisce ogni blocco e scrive gli appunti |
| `pipeline.py` | mette in fila i blocchi e salva il risultato |
| `cache.py` | conserva le parti già fatte, per riprendere |
| `api_pool.py`, `rate_limiter.py` | chiave, limiti al minuto, tempi massimi |
| `config.py` | impostazioni |
| `lingue.csv` | le istruzioni per il modello, una colonna per lingua |
