import hashlib
import shutil

from config import CACHE_DIR


class PartCache:
    """
    Pezzi già completati di una lezione (trascrizione o appunti), salvati in .cache/.

    Se un pezzo fallisce, al rilancio si rifà solo quello. La chiave dipende dal contenuto:
    se cambiano il testo o il modello, il pezzo vecchio non viene riusato.
    """

    def __init__(self, name: str):
        self.dir = CACHE_DIR / name

    def _path(self, index: int, key: str):
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]
        return self.dir / f"{index:03d}_{digest}.md"

    def get(self, index: int, key: str) -> str | None:
        path = self._path(index, key)
        return path.read_text(encoding="utf-8") if path.exists() else None

    def put(self, index: int, key: str, text: str):
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self._path(index, key)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)

    def clear(self):
        shutil.rmtree(self.dir, ignore_errors=True)
