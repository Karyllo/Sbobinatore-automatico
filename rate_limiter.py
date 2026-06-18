import time
from threading import Lock
from collections import deque


class RateLimiter:
    """Sliding-window rate limiter thread-safe per quote API al minuto."""

    def __init__(self, requests_per_minute: int):
        self.requests_per_minute = requests_per_minute
        self.timestamps: deque = deque()
        self.lock = Lock()

    def acquire(self):
        """Blocca il thread finché non è disponibile uno slot nella finestra di 60s."""
        with self.lock:
            now = time.monotonic()
            while self.timestamps and self.timestamps[0] <= now - 60:
                self.timestamps.popleft()

            if len(self.timestamps) >= self.requests_per_minute:
                wait = 60 - (now - self.timestamps[0])
                if wait > 0:
                    time.sleep(wait + 0.5)

            self.timestamps.append(time.monotonic())
