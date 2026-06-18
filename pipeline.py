from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import MAX_CONCURRENT_WORKERS, OUTPUT_DIR
from chunker import chunk_text
from workers import refine_chunk, generate_notes_chunk


def process_transcription(file_path: Path, api_pool: dict):
    """
    Esegue l'intera pipeline di conversione su un singolo file di trascrizione.

    Fasi:
      1. Lettura e divisione in chunk
      2. Raffinamento parallelo con Gemini Flash-Lite
      3. Generazione parallela delle dispense con Gemini Thinking
      4. Assemblaggio e salvataggio dell'output
    """
    print(f"\n--- Elaborazione: {file_path.name} ---")

    try:
        raw = file_path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"Errore lettura file: {e}")
        return

    if not raw.strip():
        print("File vuoto, salto.")
        return

    keys = list(api_pool.keys())
    max_workers = min(len(keys), MAX_CONCURRENT_WORKERS)

    # 1. Divisione in chunk
    chunks = chunk_text(raw)
    print(f"1. Testo diviso in {len(chunks)} blocchi.")

    # 2. Raffinamento con Gemini Lite
    print(f"2. Raffinamento con Gemini Flash-Lite ({len(chunks)} blocchi)...")
    refined = [""] * len(chunks)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(refine_chunk, (i, c, chunks, keys[i % len(keys)], api_pool))
            for i, c in enumerate(chunks)
        ]
        for future in as_completed(futures):
            i, result = future.result()
            refined[i] = result

    # 3. Generazione dispense con Gemini Thinking
    print(f"\n3. Generazione dispense con Gemini Thinking ({len(refined)} blocchi)...")
    results = [None] * len(refined)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(generate_notes_chunk, (i, c, len(refined), keys[i % len(keys)], api_pool))
            for i, c in enumerate(refined)
        ]
        for future in as_completed(futures):
            i, result = future.result()
            results[i] = result

    # 4. Assemblaggio e salvataggio
    sections = []
    for res in results:
        sections.append(f"⚠️ ERRORE: {res}" if isinstance(res, Exception) else str(res))

    out_path = OUTPUT_DIR / f"{file_path.stem}_appunti.md"
    out_path.write_text("\n\n---\n\n".join(sections), encoding="utf-8")
    print(f"Completato: {out_path}")
