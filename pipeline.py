from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from cache import PartCache
from config import MAX_CONCURRENT_WORKERS, MODEL_NOTES, LANGUAGE, NOTES_LANGUAGE, OUTPUT_DIR, PROMPT_APPUNTI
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

    I blocchi riusciti restano in .cache/ finché la dispensa non è completa: se qualcuno fallisce
    si salva un file "_INCOMPLETO" e al rilancio si rifanno solo i blocchi mancanti.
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

    # 1. Divisione in chunk, tenendo quelli già fatti in un avvio precedente
    chunks = chunk_text(raw)
    cache = PartCache(f"appunti_{file_path.stem}")
    da = f"da {LANGUAGE}|" if NOTES_LANGUAGE != LANGUAGE else ""
    cache_keys = [f"{MODEL_NOTES}|{da}{PROMPT_APPUNTI['appunti']}|{c}" for c in chunks]
    results: list = [cache.get(i, k) for i, k in enumerate(cache_keys)]
    todo = [i for i, r in enumerate(results) if r is None]
    print(f"1. Testo diviso in {len(chunks)} blocchi" + (f" ({len(chunks) - len(todo)} già fatti)." if len(todo) < len(chunks) else "."))

    # 2. Raffinamento con Gemini Lite
    print(f"2. Raffinamento con Gemini Flash-Lite ({len(todo)} blocchi)...")
    refined = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(refine_chunk, (i, chunks[i], chunks, keys[n % len(keys)], api_pool))
            for n, i in enumerate(todo)
        ]
        for future in as_completed(futures):
            i, result = future.result()
            refined[i] = result

    # 3. Generazione dispense con Gemini Thinking
    print(f"\n3. Generazione dispense con Gemini Thinking ({len(todo)} blocchi)...")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(generate_notes_chunk, (i, refined[i], len(chunks), keys[n % len(keys)], api_pool))
            for n, i in enumerate(todo)
        ]
        for future in as_completed(futures):
            i, result = future.result()
            results[i] = result
            if not isinstance(result, Exception):
                cache.put(i, cache_keys[i], result)

    # 4. Assemblaggio e salvataggio
    failed = [r for r in results if isinstance(r, Exception)]
    sections = [f"⚠️ SEZIONE MANCANTE: {r}" if isinstance(r, Exception) else str(r) for r in results]
    text = "\n\n---\n\n".join(sections)

    out_path = OUTPUT_DIR / f"{file_path.stem}_appunti.md"
    partial_path = OUTPUT_DIR / f"{file_path.stem}_appunti_INCOMPLETO.md"

    if failed:
        partial_path.write_text(text, encoding="utf-8")
        print(f"\n⚠️ Mancano {len(failed)} blocchi su {len(chunks)}: {failed[0]}")
        print(f"Salvato per ora: {partial_path}. Rilancia il programma per completarlo.")
        return

    out_path.write_text(text, encoding="utf-8")
    partial_path.unlink(missing_ok=True)
    cache.clear()
    print(f"Completato: {out_path}")
