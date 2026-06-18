from config import INPUT_DIR, INPUT_AUDIO_DIR, OUTPUT_DIR, AUDIO_EXTENSIONS
from api_pool import load_api_keys, create_api_pool
from transcriber import transcribe_audio
from pipeline import process_transcription


def main():
    try:
        keys = load_api_keys()
        pool = create_api_pool(keys)
        print(f"Caricate {len(keys)} chiavi API.")
    except ValueError as e:
        print(e)
        return

    INPUT_AUDIO_DIR.mkdir(exist_ok=True)
    INPUT_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)

    # --- FASE 0: Trascrizione audio → testo ---
    audio_files: list = sorted(
        f for f in INPUT_AUDIO_DIR.iterdir()
        if f.suffix.lower() in AUDIO_EXTENSIONS
    )

    if audio_files:
        print(f"\nTrovati {len(audio_files)} file audio da trascrivere.")
        for audio in audio_files:
            transcript_path = INPUT_DIR / f"{audio.stem}.md"
            if transcript_path.exists():
                print(f"Salto trascrizione {audio.name}: file .md già esistente.")
                continue
            try:
                print(f"Trascrizione: {audio.name}...")
                text = transcribe_audio(audio, pool)
                transcript_path.write_text(text, encoding="utf-8")
                print(f"Trascrizione salvata: {transcript_path.name}")
            except Exception as e:
                print(f"Errore trascrizione {audio.name}: {e}")

    # --- FASE 1: Conversione trascrizioni → dispense ---
    files: list = sorted(INPUT_DIR.glob("*.md"))
    if not files:
        print(f"Nessun file .md trovato in '{INPUT_DIR}'.")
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
