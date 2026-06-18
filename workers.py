import time
import random

from google import genai
from google.genai import types

from api_pool import safe_api_call
from config import (
    MAX_REFINER_RETRIES, MAX_NOTES_RETRIES,
    CONTEXT_WINDOW_WORDS, SAFETY_SETTINGS,
    MODEL_REFINER, MODEL_NOTES,
    PROMPT_REFINER, PROMPT_NOTES_GENERATOR,
)


def refine_chunk(args: tuple):
    """
    Worker thread: raffina un singolo chunk con Gemini Flash-Lite.

    In caso di fallimento totale ritorna il chunk originale (fallback sicuro)
    così la pipeline non viene mai interrotta per errori di raffinamento.

    args: (index, chunk_text, all_chunks, api_key, api_pool)
    """
    i, chunk, all_chunks, api_key, api_pool = args
    part_number = i + 1

    time.sleep(random.uniform(0.1, 1.0))

    prev_ctx = "Inizio" if i == 0 \
        else " ".join(all_chunks[i - 1].split()[-CONTEXT_WINDOW_WORDS:])
    next_ctx = "Fine" if i >= len(all_chunks) - 1 \
        else " ".join(all_chunks[i + 1].split()[:CONTEXT_WINDOW_WORDS])

    prompt = PROMPT_REFINER.format(
        previous_context=prev_ctx,
        current_chunk=chunk,
        next_context=next_ctx,
    )

    for attempt in range(MAX_REFINER_RETRIES):
        try:
            client = genai.Client(api_key=api_key)
            api_pool[api_key]['lite_limiter'].acquire()

            config = types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=8192,
                safety_settings=SAFETY_SETTINGS,
            )

            text, error = safe_api_call(client, MODEL_REFINER, prompt, config)

            if text:
                print(f"      -> [Refine] Blocco {part_number} ok (Gemini Lite)")
                return i, text

            print(f"      -> [Refine] Errore blocco {part_number}: {error}")
            time.sleep(2)

        except Exception as e:
            print(f"      -> [Refine] Exception blocco {part_number}: {e}")
            time.sleep(2)

    print(f"      -> [Refine] Fallback originale per blocco {part_number}")
    return i, chunk


def generate_notes_chunk(args: tuple):
    """
    Worker thread: genera la dispensa da un chunk raffinato con Gemini Thinking.

    In caso di fallimento totale ritorna un oggetto Exception che l'orchestratore
    inserisce nel testo finale come banner di errore (la pipeline non si blocca).

    args: (index, chunk_text, total_chunks, api_key, api_pool)
    """
    i, chunk, total_chunks, api_key, api_pool = args
    part_number = i + 1

    time.sleep(random.uniform(1.0, 3.0))
    print(f"      -> [Thinking] Avvio blocco {part_number}/{total_chunks}...")

    prompt = PROMPT_NOTES_GENERATOR.format(
        chunk_text=chunk,
        part_number=part_number,
        total_parts=total_chunks,
    )
    prompt += "\n\nIMPORTANTE: Usa titoli, sottotitoli e vai a capo spesso."

    for attempt in range(MAX_NOTES_RETRIES):
        try:
            client = genai.Client(api_key=api_key)
            api_pool[api_key]['thinking_limiter'].acquire()

            config = types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=65536,
                top_p=0.95,
                thinking_config=types.ThinkingConfig(
                    include_thoughts=False,
                    thinking_level="HIGH",
                ),
                safety_settings=SAFETY_SETTINGS,
            )

            text, error = safe_api_call(client, MODEL_NOTES, prompt, config)

            if text:
                if len(text) > 500 and text.count('\n') < 5:
                    print(f"      -> [Thinking] Muro di testo rilevato, ritento...")
                    raise ValueError("Formattazione scadente")

                print(f"      -> [Thinking] Blocco {part_number} completato (Gemini Thinking)")
                return i, text

            if error and ("429" in error or "quota" in error.lower()):
                wait = 30 + (attempt * 20)
                print(f"      -> [Thinking] Quota esaurita, attendo {wait}s...")
                time.sleep(wait)
            else:
                print(f"      -> [Thinking] Errore: {error}")
                time.sleep(5)

        except Exception as e:
            print(f"      -> [Thinking] Exception blocco {part_number}: {e}")
            time.sleep(5)

    return i, Exception(f"Fallito dopo {MAX_NOTES_RETRIES} tentativi (blocco {part_number})")
