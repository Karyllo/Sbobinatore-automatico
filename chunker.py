import re
import math

from config import CHUNK_SIZE_WORDS


def split_mechanically(text: str, num_chunks: int) -> list[str]:
    """
    Divide il testo in num_chunks blocchi di dimensione uniforme per parole.

    L'eventuale resto viene distribuito sui primi chunk (un'in più ciascuno)
    così nessun chunk è mai vuoto o sproporzionato.
    """
    words = text.split()
    if not words:
        return []

    base_size = len(words) // num_chunks
    remainder = len(words) % num_chunks
    chunks, cursor = [], 0

    for i in range(num_chunks):
        size = base_size + (1 if i < remainder else 0)
        chunks.append(" ".join(words[cursor:cursor + size]))
        cursor += size

    return chunks


def chunk_text(raw: str) -> list[str]:
    """
    Prepara e divide una trascrizione grezza in chunk pronti per la pipeline.

    Normalizza gli spazi bianchi, calcola il numero ottimale di chunk in base
    a CHUNK_SIZE_WORDS e delega la divisione a split_mechanically.
    """
    clean = re.sub(r'\s+', ' ', raw).strip()
    num_chunks = max(1, math.ceil(len(clean.split()) / CHUNK_SIZE_WORDS))
    return split_mechanically(clean, num_chunks)
