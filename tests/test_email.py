"""Building and sending recommendation emails."""

import smtplib

import pytest

from talash.utils import email


class FakeSMTP:
    sent: list = []
    failure: Exception | None = None

    def __init__(self, host, port, timeout):
        assert timeout > 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context):
        assert context.check_hostname

    def login(self, username, password):
        if FakeSMTP.failure:
            raise FakeSMTP.failure

    def send_message(self, message):
        FakeSMTP.sent.append(message)


@pytest.fixture(autouse=True)
def smtp(monkeypatch):
    monkeypatch.setattr(FakeSMTP, "sent", [])
    monkeypatch.setattr(FakeSMTP, "failure", None)
    monkeypatch.setattr(email.smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


def build(**overrides):
    values = {"candidate_name": "Jane", "overall_score": 71.5, "overall_grade": "GOOD",
              "recommendations": ["Publish more"], "summary_interpretation": "Solid."}
    return email.build_recommendation_email_html(**{**values, **overrides})


def test_text_from_the_cv_is_escaped():
    attack = "<script>alert(1)</script>"
    html = build(candidate_name=attack, recommendations=[attack], summary_interpretation=attack, overall_grade=attack)
    assert "<script>" not in html.lower()
    assert html.count("&lt;script&gt;alert(1)&lt;/script&gt;") == 4  # the name appears twice


def test_message_is_sent_with_its_headers():
    result = email.send_email("jane@example.com", "Hello — Zoë\r\nBcc: victim@example.com", build())
    message = FakeSMTP.sent[0]
    assert result == {"success": True}
    assert message["To"] == "jane@example.com"
    assert message["From"] == "TALASH System <sender@example.com>"
    assert message["Subject"] == "Hello — Zoë Bcc: victim@example.com"
    assert message["Bcc"] is None
    assert message.get_content_type() == "text/html"


@pytest.mark.parametrize("address", ["a@example.com, b@example.com", "a@example.com\nBcc: b@example.com", "nobody", "a b@example.com"])
def test_only_a_single_valid_address_is_accepted(address):
    assert email.send_email(address, "Hi", "x")["error"] == "The recipient email address is not valid"
    assert FakeSMTP.sent == []


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (smtplib.SMTPAuthenticationError(535, b"user sender@example.com rejected"), "The mail server rejected the configured login"),
        (smtplib.SMTPServerDisconnected("internal host 10.0.0.1"), "The email could not be sent"),
        (TimeoutError("internal host 10.0.0.1"), "The email could not be sent"),
    ],
)
def test_failures_give_a_safe_message(monkeypatch, failure, message):
    monkeypatch.setattr(FakeSMTP, "failure", failure)
    assert email.send_email("jane@example.com", "Hi", "x") == {"success": False, "error": message}


def test_missing_credentials(set_env):
    set_env(EMAIL_PASSWORD="")
    assert "SMTP credentials not configured" in email.send_email("jane@example.com", "Hi", "x")["error"]
