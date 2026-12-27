import time
import random

from google.genai import types

from api_pool import is_daily_quota_error, is_missing_model_error, is_quota_error, new_client, safe_api_call
from config import (
    MAX_REFINER_RETRIES, MAX_NOTES_RETRIES,
    CONTEXT_WINDOW_WORDS, SAFETY_SETTINGS,
    MODEL_REFINER, MODEL_NOTES, MODEL_NOTES_FALLBACK,
    PROMPT_REFINER, PROMPT_NOTES_GENERATOR, DAILY_QUOTA_MESSAGE, MISSING_MODEL_MESSAGE,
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
            client = new_client(api_key)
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

            if error and is_missing_model_error(error):
                print(f"      -> [Refine] Attenzione: {MISSING_MODEL_MESSAGE.format(model=MODEL_REFINER)}")
                break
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

    In caso di fallimento totale ritorna un oggetto Exception: la pipeline prosegue con gli
    altri blocchi e al rilancio rifà solo quelli falliti.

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

    # prima il modello principale con tutte le chiavi (cominciando dalla propria), poi la riserva
    models = list(dict.fromkeys((MODEL_NOTES, MODEL_NOTES_FALLBACK)))
    keys = [api_key] + [k for k in api_pool if k != api_key]
    options = [(m, k) for m in models for k in keys]
    failures, missing = 0, set()

    while failures < MAX_NOTES_RETRIES:
        # 'exhausted': modelli che con quella chiave hanno finito la quota giornaliera
        available = [(m, k) for m, k in options if m not in api_pool[k].get('exhausted', ())]
        if not available:
            return i, Exception(DAILY_QUOTA_MESSAGE)
        # gli ultimi due tentativi vanno alla riserva: il principale potrebbe essere sovraccarico
        model, api_key = available[0]
        if failures >= MAX_NOTES_RETRIES - 2:
            model, api_key = next((o for o in available if o[0] == MODEL_NOTES_FALLBACK), available[0])
        try:
            client = new_client(api_key, timeout=420)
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

            text, error = safe_api_call(client, model, prompt, config)

            if text:
                if len(text) > 500 and text.count('\n') < 5:
                    print(f"      -> [Thinking] Muro di testo rilevato, ritento...")
                    raise ValueError("Formattazione scadente")

                print(f"      -> [Thinking] Blocco {part_number} completato ({model})")
                return i, text

            if error and is_daily_quota_error(error):
                api_pool[api_key].setdefault('exhausted', set()).add(model)
                continue
            if error and is_missing_model_error(error):
                print(f"      -> [Thinking] Attenzione: {MISSING_MODEL_MESSAGE.format(model=model)}")
                missing.add(model)
                if missing >= set(models):
                    return i, Exception(MISSING_MODEL_MESSAGE.format(model=model))
                options = [o for o in options if o[0] != model]
                continue
            failures += 1
            if failures >= MAX_NOTES_RETRIES:
                break
            if error and is_quota_error(error):
                wait = 10 + (failures * 20)
                print(f"      -> [Thinking] Troppe richieste al minuto, attendo {wait}s...")
            else:
                wait = 15 * failures      # di solito 503: modello sovraccarico
                print(f"      -> [Thinking] Errore: {(error or 'risposta vuota')[:200]}. Riprovo tra {wait}s...")
            time.sleep(wait)

        except Exception as e:
            print(f"      -> [Thinking] Exception blocco {part_number}: {e}")
            failures += 1
            time.sleep(5)

    return i, Exception(f"blocco {part_number} non riuscito dopo più tentativi")
