"""Test setup: dummy settings, a throwaway database, and no way to reach a real service."""

import os
import socket

# Set before the app is imported. An empty value also stops a developer's own
# .env from being used, because python-dotenv never overrides a variable that exists.
os.environ.update({
    "DATABASE_URL": "sqlite://",
    "REDIS_URL": "redis://localhost:1/0",
    "OPENROUTER_KEY": "test-openrouter-key",
    "FRONTEND_URL": "http://frontend.test",
    "MAX_UPLOAD_MB": "1",
    "MAX_UPLOAD_PAGES": "10",
    "SMTP_SERVER": "smtp.invalid",
    "EMAIL_USER": "sender@example.com",
    "EMAIL_PASSWORD": "test-password",
    "AUTH_SECRET": "only-for-tests-" + "x" * 32,
})
for _name in (
    "SUPABASE_DATABASE_URL", "OPENROUTER_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "CV_CACHE_RESET_TOKEN",
    "REDIS_CV_TTL_SECONDS", "SMTP_PORT", "SMTP_TIMEOUT_SECONDS", "SENDER_EMAIL", "SENDER_NAME", "LOG_LEVEL",
    "LLM_TIMEOUT_SECONDS", "SESSION_HOURS",
    *(f"LITELLM_{provider}_API_KEY{i}" for provider in ("GROQ", "GEMINI") for i in range(1, 6)),
):
    os.environ[_name] = ""

import fitz  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from talash import auth, db_connect, redis_cache, settings  # noqa: E402

TEST_USERNAME = "staff"
TEST_PASSWORD = "only-for-tests"
os.environ.update(ADMIN_USERNAME=TEST_USERNAME, ADMIN_PASSWORD_HASH=auth.hash_password(TEST_PASSWORD))

_LOCAL_HOSTS = {None, "", "localhost", "127.0.0.1", "::1", b"localhost", b"127.0.0.1"}


@pytest.fixture(autouse=True)
def no_real_network(monkeypatch):
    real_getaddrinfo = socket.getaddrinfo

    def guarded(host, *args, **kwargs):
        if host not in _LOCAL_HOSTS:
            raise OSError(f"A test tried to reach {host}")
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", guarded)


@pytest.fixture
def set_env(monkeypatch):
    """Change environment variables and reload the settings."""

    def apply(**values):
        for name, value in values.items():
            monkeypatch.setenv(name, value)
        settings.get_settings.cache_clear()

    yield apply
    settings.get_settings.cache_clear()


@pytest.fixture
def database(tmp_path, set_env):
    set_env(DATABASE_URL=f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    db_connect.get_engine.cache_clear()
    db_connect._session_factory.cache_clear()
    db_connect.init_db()
    yield
    db_connect.get_engine().dispose()
    db_connect.get_engine.cache_clear()
    db_connect._session_factory.cache_clear()


class FakeRedis:
    def __init__(self):
        self.data, self.ttls = {}, {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key], self.ttls[key] = value, ex

    def scan_iter(self, match, count):
        return [key for key in self.data if key.startswith(match.rstrip("*"))]

    def delete(self, *keys):
        return sum(self.data.pop(key, None) is not None for key in keys)

    def ping(self):
        return True


@pytest.fixture
def fake_redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(redis_cache, "_get_client", lambda: fake)
    return fake


@pytest.fixture
def anonymous(database, fake_redis):
    """A client that is not signed in."""
    from talash.main import app

    auth.login_guard.reset()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def client(anonymous):
    anonymous.headers["Authorization"] = f"Bearer {auth.create_token(settings.get_settings())}"
    return anonymous


@pytest.fixture
def make_pdf():
    """Build a PDF with one page per text."""

    def build(*pages, **save_options) -> bytes:
        with fitz.open() as document:
            for text in pages:
                page = document.new_page()
                page.insert_textbox(fitz.Rect(40, 40, 560, 800), text, fontsize=9)
            return document.tobytes(**save_options)

    return build
