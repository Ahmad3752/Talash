"""Settings, the Redis cache and the import-time behaviour of the app."""

import subprocess
import sys

import pytest
import redis

from talash import db_connect, redis_cache
from talash.reset_cv_hash_cache import main as reset_cache
from talash.settings import PROJECT_ROOT, get_settings


def test_defaults_and_fallback_names(set_env):
    set_env(DATABASE_URL="", SUPABASE_DATABASE_URL="postgres://u:p@h/db", FRONTEND_URL=" http://a.test , http://b.test,",
            OPENROUTER_KEY="", OPENROUTER_API_KEY="second", GROQ_API_KEY="single", EMAIL_USER="me@example.com", MAX_UPLOAD_MB="")
    settings = get_settings()
    assert settings.database_url == "postgresql://u:p@h/db"
    assert settings.frontend_urls == ("http://a.test", "http://b.test")
    assert (settings.openrouter_key, settings.groq_keys) == ("second", ("single",))
    assert (settings.sender_email, settings.max_upload_mb) == ("me@example.com", 50)


def test_numbered_keys_win_over_the_single_key(set_env):
    set_env(LITELLM_GEMINI_API_KEY1="one", LITELLM_GEMINI_API_KEY3="three", GEMINI_API_KEY="single")
    assert get_settings().gemini_keys == ("one", "three")


def test_invalid_number_names_the_variable(set_env):
    set_env(SMTP_PORT="smtp")
    with pytest.raises(ValueError, match="SMTP_PORT must be a whole number"):
        get_settings()


def test_settings_do_not_print_secrets():
    assert "test-password" not in repr(get_settings())


def test_missing_database_url_is_explained(set_env):
    set_env(DATABASE_URL="")
    db_connect.get_engine.cache_clear()
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        db_connect.get_engine()


def test_importing_the_app_connects_to_nothing():
    """Importing used to open the database and create tables."""
    code = (
        "import socket\n"
        "def refuse(*a, **k): raise SystemExit('network used on import')\n"
        "socket.socket.connect = refuse\n"
        "from talash.main import app\n"
        "from talash import db_connect\n"
        "assert db_connect.get_engine.cache_info().currsize == 0\n"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr


def test_cache_round_trip_with_expiry(fake_redis, set_env):
    set_env(REDIS_CV_TTL_SECONDS="60")
    assert redis_cache.get_cached_candidate_id("text") is None
    redis_cache.mark_as_cached("text", "cv_1")
    assert redis_cache.get_cached_candidate_id("text") == "cv_1"
    assert list(fake_redis.ttls.values()) == [60]


def test_redis_being_down_never_raises(monkeypatch):
    class Down:
        def __getattr__(self, name):
            def fail(*args, **kwargs):
                raise redis.ConnectionError("down")
            return fail

    monkeypatch.setattr(redis_cache, "_get_client", lambda: Down())
    assert redis_cache.get_cached_candidate_id("text") is None
    redis_cache.mark_as_cached("text", "cv_1")
    assert redis_cache.ping() is False


def test_malformed_redis_url_never_raises(set_env):
    set_env(REDIS_URL="localhost:6379")
    redis_cache._get_client.cache_clear()
    assert redis_cache.get_cached_candidate_id("text") is None
    redis_cache.mark_as_cached("text", "cv_1")
    assert redis_cache.ping() is False


def test_reset_command_only_deletes_when_confirmed(fake_redis, capsys):
    fake_redis.data = {"cv_hash:a": "cv_1", "other": "kept"}
    assert reset_cache([]) == 0
    assert "cv_hash:a" in fake_redis.data
    assert reset_cache(["--confirm"]) == 0
    assert fake_redis.data == {"other": "kept"}
