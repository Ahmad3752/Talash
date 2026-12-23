"""LLM fallback order, reply parsing and extraction clean-up."""

from types import SimpleNamespace

import pytest

from talash import cv_extraction, llm_client
from talash.cv_extraction import CVExtraction, clean_nulls, normalize_education


def reply(content):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


@pytest.fixture
def llm(monkeypatch, set_env):
    """Fakes litellm. `answers` maps a provider to its reply text or an exception."""
    state = SimpleNamespace(answers={}, calls=[])

    def completion(*, model, **options):
        provider = model.split("/")[0]
        state.calls.append((provider, options.get("api_key"), options["timeout"]))
        answer = state.answers.get(provider, ConnectionError("prompt with CV data"))
        if isinstance(answer, Exception):
            raise answer
        return reply(answer)

    monkeypatch.setattr(llm_client.litellm, "completion", completion)
    set_env(LITELLM_GROQ_API_KEY1="g1", LITELLM_GROQ_API_KEY2="g2", LITELLM_GEMINI_API_KEY1="m1", LLM_TIMEOUT_SECONDS="7")
    return state


def test_providers_are_tried_in_order(llm):
    llm.answers = {"groq": "", "gemini": ConnectionError(), "openrouter": "hello"}
    assert llm_client.LLMClient().chat("hi").content == "hello"
    assert llm.calls == [("groq", "g1", 7), ("gemini", "m1", 7), ("openrouter", "test-openrouter-key", 7)]


def test_keys_rotate_between_calls(llm):
    llm.answers = {"groq": "ok"}
    client = llm_client.LLMClient()
    for _ in range(3):
        client.chat("hi")
    assert [key for _, key, _ in llm.calls] == ["g1", "g2", "g1"]


def test_all_providers_failing_raises_without_logging_the_prompt(llm, caplog):
    with pytest.raises(RuntimeError, match="All LLM providers failed"):
        llm_client.LLMClient().chat("hi")
    assert "CV data" not in caplog.text


@pytest.mark.parametrize("text", ['{"a": 1}', '```json\n{"a": 1}\n```', 'Sure!\n{"a": 1}\nHope this helps'])
def test_json_is_found_in_a_reply(text):
    assert llm_client.parse_json_object(text) == {"a": 1}


@pytest.mark.parametrize("text", ["", "no json", "[1, 2]", "{broken"])
def test_replies_without_a_json_object_are_rejected(text):
    with pytest.raises(ValueError):
        llm_client.parse_json_object(text)


def test_cgpa_scale_is_guessed_when_missing_or_impossible():
    rows = [{"cgpa": 3.0, "cgpa_scale": None}, {"cgpa": 4.5, "cgpa_scale": 0}, {"cgpa": 8.0, "cgpa_scale": None},
            {"cgpa": 81.0, "cgpa_scale": 4.0}, {"cgpa": 900.0, "cgpa_scale": None}]
    assert [row["normalized_percentage"] for row in normalize_education(rows)] == [75.0, 90.0, 80.0, 81.0, None]


def test_placeholders_are_removed_from_lists():
    assert clean_nulls({"skills": ["Python", "N/A", ""], "name": " none "}) == {"skills": ["Python"], "name": None}


def extract(monkeypatch, result, skill_reply=None):
    def chat(prompt):
        if skill_reply is None:
            raise RuntimeError("All LLM providers failed")
        return SimpleNamespace(content=skill_reply)

    monkeypatch.setattr(cv_extraction, "_extraction_model", lambda: SimpleNamespace(invoke=lambda prompt: result))
    monkeypatch.setattr(cv_extraction, "litellm_chat", chat)
    return cv_extraction.extract_cv("text with {braces}")


WITH_A_JOB = {"experience": [{"role": "Welder"}]}


def test_listed_skills_are_not_marked_as_inferred(monkeypatch):
    result = extract(monkeypatch, CVExtraction(skills=["Python"]))
    assert (result["skills"], result["skills_inferred"]) == (["Python"], False)


@pytest.mark.parametrize(
    ("skill_reply", "skills"),
    [('```json\n["Welding", 5]\n```', ["Welding"]), ('{"skills": []}', []), ("not json", []), (None, [])],
)
def test_missing_skills_are_inferred_from_job_titles(monkeypatch, skill_reply, skills):
    result = extract(monkeypatch, CVExtraction.model_validate(WITH_A_JOB), skill_reply)
    assert (result["skills"], result["skills_inferred"]) == (skills, True)


def test_empty_extraction_is_an_error(monkeypatch):
    with pytest.raises(ValueError, match="no structured data"):
        extract(monkeypatch, None)
