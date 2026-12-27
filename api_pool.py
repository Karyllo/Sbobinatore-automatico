import os
from google import genai
from google.genai import types
from dotenv import load_dotenv, set_key

from rate_limiter import RateLimiter
from config import LITE_RATE_LIMIT, THINKING_RATE_LIMIT, SAFETY_SETTINGS

load_dotenv()  # carica .env dalla directory di lavoro, senza sovrascrivere variabili già presenti


def new_client(key: str, timeout: int = 300) -> genai.Client:
    """Client Gemini con un tempo massimo (secondi): senza, una richiesta può restare appesa per sempre."""
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=timeout * 1000))


def load_api_keys() -> list[str]:
    """Carica le chiavi API da GOOGLE_API_KEY_ACCOUNT1 fino alla prima variabile mancante."""
    keys = []
    for i in range(1, 50):
        key = (os.getenv(f"GOOGLE_API_KEY_ACCOUNT{i}") or "").strip()
        if not key or key.endswith("..."):      # vuota, o il segnaposto di .env.example
            break
        keys.append(key)
    return keys


def _is_valid(key: str) -> bool:
    """Controllo gratuito (elenco dei modelli). Se manca la rete non si blocca: l'errore uscirà dopo."""
    try:
        client = new_client(key, timeout=10)      # in una variabile: senza, la libreria lo chiude prima della richiesta
        client.models.list(config={"page_size": 1})
        return True
    except Exception as e:
        return "API_KEY_INVALID" not in str(e) and "API key not valid" not in str(e)


def ask_api_key() -> list[str]:
    """Primo avvio: chiede la chiave e la salva in .env, così non serve creare il file a mano."""
    print("Primo avvio: serve una chiave di Google AI Studio (gratuita).\n"
          "  1. Apri https://aistudio.google.com/apikey e accedi con un account Google\n"
          "  2. Crea una chiave e copiala\n")
    while True:
        try:
            key = input("Incolla qui la chiave e premi Invio: ").strip()
        except EOFError:
            return []
        if not key:
            return []
        print("Controllo la chiave...")
        if _is_valid(key):
            break
        print("Google non accetta questa chiave: controlla di averla copiata tutta.")
    set_key(".env", "GOOGLE_API_KEY_ACCOUNT1", key)
    print("Chiave salvata nel file .env. Non condividere quel file con nessuno.\n")
    return [key]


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


def is_quota_error(error: str) -> bool:
    return "429" in error or "quota" in error.lower()


def is_daily_quota_error(error: str) -> bool:
    """Quota giornaliera finita: riprovare tra un minuto non serve, torna il giorno dopo."""
    return is_quota_error(error) and "perday" in error.lower().replace("_", "").replace(" ", "")


def is_missing_model_error(error: str) -> bool:
    """Modello ritirato da Google, o nome scritto male in config.py."""
    return "404" in error and "models/" in error
