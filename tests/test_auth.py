"""Staff sign-in, and that nothing with candidate data is open without it."""

import getpass
import re
from dataclasses import replace

import jwt
import pytest

from talash import auth, create_login
from talash.settings import get_settings

from .conftest import TEST_PASSWORD, TEST_USERNAME

PUBLIC = {("/", "get"), ("/health", "get"), ("/auth/login", "post"), ("/admin/cache/cv-hashes/reset", "post")}


def login(client, username=TEST_USERNAME, password=TEST_PASSWORD):
    return client.post("/auth/login", json={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_every_other_route_needs_a_sign_in(anonymous):
    """Reads the routes from the app, so a new one cannot be left open by accident."""
    paths = anonymous.get("/openapi.json").json()["paths"]
    protected = {(path, method) for path, methods in paths.items() for method in methods} - PUBLIC
    assert len(protected) == 15
    for path, method in protected:
        response = anonymous.request(method, path.replace("{candidate_id}", "1"))
        assert (path, response.status_code) == (path, 401)
        assert response.headers["www-authenticate"] == "Bearer"


def test_public_routes_stay_public(anonymous):
    assert anonymous.get("/").status_code == anonymous.get("/health").status_code == 200


def test_sign_in_opens_the_api(anonymous):
    body = login(anonymous).json()
    assert (body["token_type"], body["expires_in"]) == ("bearer", 12 * 3600)
    assert anonymous.get("/candidates", headers=bearer(body["access_token"])).json() == []


@pytest.mark.parametrize(
    ("username", "password"), [(TEST_USERNAME, "wrong"), ("someone", TEST_PASSWORD), ("É", "é"), (TEST_USERNAME, TEST_PASSWORD + " ")]
)
def test_wrong_details_get_the_same_answer(anonymous, username, password):
    response = login(anonymous, username, password)
    assert (response.status_code, response.json()["detail"]) == (401, "Wrong username or password")


@pytest.mark.parametrize("body", [b'{"username": "", "password": ""}', b"{}"])
def test_unusable_details_are_refused(anonymous, body):
    response = anonymous.post("/auth/login", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_repeated_failures_pause_sign_in(anonymous, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(auth.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(auth, "verify_password", lambda password, stored: password == TEST_PASSWORD)

    assert [login(anonymous, password="wrong").status_code for _ in range(auth.MAX_FAILURES)] == [401] * auth.MAX_FAILURES
    paused = login(anonymous)  # The right password must not get through either.
    assert (paused.status_code, paused.headers["retry-after"]) == (429, "60")

    clock[0] += auth.FAILURE_WINDOW_SECONDS
    assert login(anonymous).status_code == 200


def test_tokens_that_must_not_work(anonymous, set_env):
    settings = get_settings()
    good = auth.create_token(settings)
    key = auth._signing_key(settings)
    header, payload, signature = good.split(".")
    bad = {
        "expired": auth.create_token(replace(settings, session_hours=-1)),
        "other secret": auth.create_token(replace(settings, auth_secret="z" * 40)),
        "changed password": auth.create_token(replace(settings, admin_password_hash="scrypt:other")),
        "other user": auth.create_token(replace(settings, admin_username="someone")),
        "unsigned": jwt.encode({"sub": TEST_USERNAME, "exp": 9999999999}, None, algorithm="none"),
        "without expiry": jwt.encode({"sub": TEST_USERNAME}, key, algorithm="HS256"),
        "changed payload": f"{header}.{payload[:-2]}AA.{signature}",
        "not a token": "abc",
    }
    assert anonymous.get("/candidates", headers=bearer(good)).status_code == 200
    for reason, token in bad.items():
        assert (reason, anonymous.get("/candidates", headers=bearer(token)).status_code) == (reason, 401)
    assert anonymous.get("/candidates", headers={"Authorization": f"Basic {good}"}).status_code == 401

    set_env(SESSION_HOURS="1")
    assert login(anonymous).json()["expires_in"] == 3600


@pytest.mark.parametrize(
    "broken", [{"ADMIN_USERNAME": ""}, {"ADMIN_PASSWORD_HASH": ""}, {"AUTH_SECRET": ""}, {"AUTH_SECRET": "too short"}]
)
def test_incomplete_setup_keeps_everything_closed(anonymous, set_env, broken):
    good = auth.create_token(get_settings())
    set_env(**broken)
    assert login(anonymous).status_code == 503
    assert anonymous.get("/candidates", headers=bearer(good)).status_code == 401
    assert anonymous.get("/health").status_code == 200


@pytest.mark.parametrize("stored", ["plain-password", "scrypt:1:2", "bcrypt:2:8:1:AAAA:AAAA", "scrypt:3:8:1:AAAA:AAAA", "scrypt:x:8:1:AAAA:AAAA"])
def test_damaged_password_hash_is_a_setup_error(anonymous, set_env, stored):
    set_env(ADMIN_PASSWORD_HASH=stored)
    assert login(anonymous).status_code == 503


def test_browsers_may_send_the_token(anonymous):
    response = anonymous.options("/candidates", headers={
        "Origin": "http://frontend.test", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization",
    })
    assert response.status_code == 200
    assert "authorization" in response.headers["access-control-allow-headers"].lower()
    refused = anonymous.get("/candidates", headers={"Origin": "http://frontend.test"})
    assert refused.headers["access-control-allow-origin"] == "http://frontend.test"


def test_setup_command_output_can_be_used(anonymous, set_env, monkeypatch, capsys):
    monkeypatch.setattr(getpass, "getpass", lambda prompt: "a long enough password")
    assert create_login.main(["ahmad"]) == 0
    printed = capsys.readouterr().out
    assert "a long enough password" not in printed
    set_env(**dict(re.findall(r"^(\w+)=(.+)$", printed, re.MULTILINE)))
    assert login(anonymous, "ahmad", "a long enough password").status_code == 200


@pytest.mark.parametrize("answers", [["short"], ["a long enough password", "a different password"]])
def test_setup_command_refuses_weak_or_mistyped_passwords(monkeypatch, capsys, answers):
    monkeypatch.setattr(getpass, "getpass", lambda prompt: answers.pop(0))
    assert create_login.main(["ahmad"]) == 1
    assert capsys.readouterr().out == ""
