"""Password hashing (PBKDF2-SHA256, stdlib only), the session secret and brute-force rate limiting."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time

from .config import DATA_DIR

ITERATIONS = 240_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS).hex()
    return f"pbkdf2_sha256${ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    test = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations)).hex()
    return hmac.compare_digest(test, digest)


def session_secret() -> str:
    """SECRET_KEY from the environment, else one generated once and kept in the data dir."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = DATA_DIR / "secret_key"
    if not path.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_urlsafe(48))
        path.chmod(0o600)
    return path.read_text().strip()


def signup_open(user_count: int) -> bool:
    """The first account is always allowed (it becomes admin); ALLOW_SIGNUP=0 closes sign-up after that."""
    return user_count == 0 or os.environ.get("ALLOW_SIGNUP", "1") == "1"


class RateLimiter:
    """In-memory failure counter: after `limit` failures within `window` seconds, a key is blocked
    until the window passes. Per process, which is fine for one server; resets on restart."""

    def __init__(self, limit: int, window: int):
        self.limit, self.window = limit, window
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        hits = [t for t in self._hits.get(key, []) if now - t < self.window]
        self._hits[key] = hits
        return hits

    def blocked(self, *keys: str) -> bool:
        now = time.time()
        with self._lock:
            return any(len(self._recent(k, now)) >= self.limit for k in keys if k)

    def fail(self, *keys: str) -> None:
        now = time.time()
        with self._lock:
            if len(self._hits) > 20000:  # don't grow without bound under attack
                self._hits.clear()
            for k in keys:
                if k:
                    self._recent(k, now).append(now)

    def reset(self, *keys: str) -> None:
        with self._lock:
            for k in keys:
                self._hits.pop(k, None)


login_limiter = RateLimiter(limit=8, window=15 * 60)   # per IP and per email
gate_limiter = RateLimiter(limit=10, window=15 * 60)   # per IP
