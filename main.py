import sys

from config import INPUT_DIR, INPUT_AUDIO_DIR, OUTPUT_DIR, AUDIO_EXTENSIONS, VIDEO_EXTENSIONS, TRANSCRIPTION_BACKEND
from api_pool import ask_api_key, load_api_keys, create_api_pool
from cache import PartCache
from transcriber import transcribe_audio
from pipeline import process_transcription


def main():
    keys = load_api_keys() or ask_api_key()
    if not keys:
        print("Senza chiave non si può continuare. Rilancia quando ce l'hai.")
        return
    pool = create_api_pool(keys)

    INPUT_AUDIO_DIR.mkdir(exist_ok=True)
    INPUT_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)

    backend = "whisper" if "--whisper" in sys.argv else TRANSCRIPTION_BACKEND

    # --- FASE 0: Trascrizione audio → testo ---
    sources: list = sorted(f for f in INPUT_AUDIO_DIR.iterdir() if f.is_file() and not f.name.startswith("."))
    audio_files = [f for f in sources if f.suffix.lower() in AUDIO_EXTENSIONS | VIDEO_EXTENSIONS]
    for f in sources:
        if f not in audio_files:
            print(f"Ignoro {f.name}: formato non riconosciuto.")

    to_do = [f for f in audio_files if not (INPUT_DIR / f"{f.stem}.md").exists()]
    if audio_files:
        print(f"\nTrovati {len(audio_files)} file audio o video, {len(to_do)} da trascrivere.")
        for audio in audio_files:
            transcript_path = INPUT_DIR / f"{audio.stem}.md"
            if transcript_path.exists():
                print(f"Salto trascrizione {audio.name}: file .md già esistente.")
                continue
            try:
                print(f"Trascrizione: {audio.name}...")
                text = transcribe_audio(audio, pool, backend)
                transcript_path.write_text(text, encoding="utf-8")
                PartCache(f"trascrizione_{audio.stem}").clear()
                print(f"Trascrizione salvata: {transcript_path.name}")
            except Exception as e:
                print(f"Errore trascrizione {audio.name}: {e}")

    # --- FASE 1: Conversione trascrizioni → dispense ---
    files: list = sorted(INPUT_DIR.glob("*.md"))
    if not files:
        print(f"Niente da elaborare: metti una registrazione (audio o video) in '{INPUT_AUDIO_DIR}' e rilancia.")
        return

    print(f"\nTrovati {len(files)} file da elaborare.")
    for f in files:
        out_path = OUTPUT_DIR / f"{f.stem}_appunti.md"
        if out_path.exists():
            print(f"Salto {f.name}: output già esistente.")
            continue
        process_transcription(f, pool)


if __name__ == "__main__":
    main()
