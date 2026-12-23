"""Staff sign-in: one account from the environment, and signed tokens that expire."""

import base64
import hashlib
import hmac
import secrets
import threading
import time

import jwt

from .settings import Settings, get_settings

MIN_PASSWORD_LENGTH = 12
MIN_SECRET_LENGTH = 32

# 32 MB per check. The parameters are stored with the hash, so they can be raised later.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**15, 8, 1
_SCRYPT_MAX_MEMORY = 64 * 1024 * 1024

_ALGORITHM = "HS256"

MAX_FAILURES = 10
FAILURE_WINDOW_SECONDS = 60


class LoginNotConfigured(RuntimeError):
    """The sign-in settings are missing or unusable."""


class TooManyAttempts(RuntimeError):
    """Sign-in is paused because of recent wrong passwords."""


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode()


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=_SCRYPT_MAX_MEMORY)


def hash_password(password: str) -> str:
    # Joined with ":" because docker compose and shells treat "$" as a variable.
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, _SCRYPT_N, _SCRYPT_R, _SCRYPT_P)
    return f"scrypt:{_SCRYPT_N}:{_SCRYPT_R}:{_SCRYPT_P}:{_encode(salt)}:{_encode(digest)}"


def verify_password(password: str, stored: str) -> bool:
    """Raises LoginNotConfigured if `stored` did not come from hash_password."""
    try:
        scheme, n, r, p, salt, expected = stored.split(":")
        if scheme != "scrypt":
            raise ValueError("unknown scheme")
        actual = _scrypt(password, base64.urlsafe_b64decode(salt), int(n), int(r), int(p))
        return hmac.compare_digest(actual, base64.urlsafe_b64decode(expected))
    except ValueError as exc:
        raise LoginNotConfigured("ADMIN_PASSWORD_HASH is not valid") from exc


def is_configured(settings: Settings) -> bool:
    secret = settings.auth_secret or ""
    return bool(settings.admin_username and settings.admin_password_hash and len(secret) >= MIN_SECRET_LENGTH)


class LoginGuard:
    """Checks one password at a time and pauses sign-in after repeated failures.

    One at a time because each check needs 32 MB. Failures are counted for the whole
    service, not per address: behind the host's proxy every visitor has the same one.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._failures: list[float] = []

    def check(self, username: str, password: str, settings: Settings) -> bool:
        with self._lock:
            now = time.monotonic()
            self._failures = [at for at in self._failures if now - at < FAILURE_WINDOW_SECONDS]
            if len(self._failures) >= MAX_FAILURES:
                raise TooManyAttempts
            # Both are always checked, so the time taken does not reveal the username.
            password_ok = verify_password(password, settings.admin_password_hash)
            username_ok = hmac.compare_digest(username.encode(), settings.admin_username.encode())
            if not (password_ok and username_ok):
                self._failures.append(now)
                return False
            return True

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()


login_guard = LoginGuard()


def _signing_key(settings: Settings) -> bytes:
    # Includes the password hash, so changing the password ends every open session.
    return hmac.new(settings.auth_secret.encode(), settings.admin_password_hash.encode(), hashlib.sha256).digest()


def create_token(settings: Settings) -> str:
    now = int(time.time())
    claims = {"sub": settings.admin_username, "iat": now, "exp": now + settings.session_seconds}
    return jwt.encode(claims, _signing_key(settings), algorithm=_ALGORITHM)


def sign_in(username: str, password: str) -> str | None:
    """A session token, or None if the username or password is wrong."""
    settings = get_settings()
    if not is_configured(settings):
        raise LoginNotConfigured("ADMIN_USERNAME, ADMIN_PASSWORD_HASH and AUTH_SECRET are needed")
    return create_token(settings) if login_guard.check(username, password, settings) else None


def read_token(token: str) -> str | None:
    """The username in a valid token. Without a configured login no token is valid."""
    settings = get_settings()
    if not is_configured(settings):
        return None
    try:
        claims = jwt.decode(
            token, _signing_key(settings), algorithms=[_ALGORITHM], options={"require": ["sub", "exp"]}
        )
    except jwt.InvalidTokenError:
        return None
    return claims["sub"] if claims["sub"] == settings.admin_username else None
