import os
from google import genai
from google.genai import types
from dotenv import load_dotenv

from rate_limiter import RateLimiter
from config import LITE_RATE_LIMIT, THINKING_RATE_LIMIT, SAFETY_SETTINGS

load_dotenv()  # carica .env dalla directory di lavoro, senza sovrascrivere variabili già presenti


def load_api_keys() -> list[str]:
    """Carica le chiavi API da GOOGLE_API_KEY_ACCOUNT1 fino alla prima variabile mancante."""
    keys = []
    for i in range(1, 50):
        key = os.getenv(f"GOOGLE_API_KEY_ACCOUNT{i}")
        if key:
            keys.append(key)
        else:
            break
    if not keys:
        raise ValueError(
            "Nessuna API Key trovata.\n"
            "Crea un file .env nella root del progetto con:\n"
            "  GOOGLE_API_KEY_ACCOUNT1=AIza..."
        )
    return keys


def create_api_pool(keys: list[str]) -> dict:
    """
    Costruisce il pool di configurazioni API.

    Ritorna un dizionario {api_key: {lite_limiter, thinking_limiter}}
    con rate limiter separati per i due modelli.
    """
    return {
        key: {
            'lite_limiter':     RateLimiter(LITE_RATE_LIMIT),
            'thinking_limiter': RateLimiter(THINKING_RATE_LIMIT),
        }
        for key in keys
    }


def safe_api_call(client: genai.Client, model_id: str, prompt: str, config: types.GenerateContentConfig):
    """
    Esegue una singola chiamata al modello e normalizza il risultato.

    Ritorna (text, None) in caso di successo, (None, error_str) in caso di errore.
    """
    try:
        response = client.models.generate_content(model=model_id, contents=prompt, config=config)
        return response.text, None
    except Exception as e:
        return None, str(e)
