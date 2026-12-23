"""Chat completion through litellm, falling back Groq -> Gemini -> OpenRouter."""

import itertools
import json
import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache

from langchain_openai import ChatOpenAI

from .settings import OPENROUTER_BASE_URL, get_settings

# Otherwise importing litellm downloads its price list from GitHub on every start.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

import litellm  # noqa: E402

logger = logging.getLogger(__name__)

# A stale OPENROUTER_API_BASE overrides the base_url passed below.
os.environ.pop("OPENROUTER_API_BASE", None)


@dataclass
class LLMResponse:
    content: str


class LLMClient:
    def __init__(self):
        settings = get_settings()
        self.timeout = settings.llm_timeout_seconds
        self.openrouter_key = settings.openrouter_key
        self._groq_keys = itertools.cycle(settings.groq_keys or (None,))
        self._gemini_keys = itertools.cycle(settings.gemini_keys or (None,))

    def _providers(self):
        yield "groq", {"model": "groq/llama-3.3-70b-versatile", "api_key": next(self._groq_keys)}
        yield "gemini", {"model": "gemini/gemini-2.0-flash", "api_key": next(self._gemini_keys)}
        if self.openrouter_key:
            yield "openrouter", {
                "model": "openrouter/auto",
                "api_key": self.openrouter_key,
                "base_url": OPENROUTER_BASE_URL,
            }

    def chat(self, user_prompt: str, system_prompt: str | None = None) -> LLMResponse:
        messages = [{"role": "user", "content": user_prompt}]
        if system_prompt:
            messages.insert(0, {"role": "system", "content": system_prompt})

        last_error: Exception | None = None
        for name, options in self._providers():
            options = {key: value for key, value in options.items() if value}
            try:
                response = litellm.completion(
                    messages=messages, temperature=0.7, timeout=self.timeout, **options
                )
                content = response.choices[0].message.content
                if not content:
                    raise ValueError("empty reply")
                return LLMResponse(content)
            except Exception as exc:  # any provider failure moves on to the next one
                # The exception text can repeat the prompt, which contains CV data.
                logger.warning("LLM provider %s failed: %s", name, type(exc).__name__)
                last_error = exc

        raise RuntimeError("All LLM providers failed") from last_error


@lru_cache
def _get_client() -> LLMClient:
    return LLMClient()


def litellm_chat(user_prompt: str, system_prompt: str | None = None) -> LLMResponse:
    return _get_client().chat(user_prompt, system_prompt)


def openrouter_model(max_tokens: int | None = None) -> ChatOpenAI:
    """The GPT-4o mini model used for CV extraction and institution scoring."""
    settings = get_settings()
    return ChatOpenAI(
        model="openai/gpt-4o-mini",
        api_key=settings.openrouter_key or "missing-openrouter-key",
        base_url=OPENROUTER_BASE_URL,
        temperature=0.7,
        max_tokens=max_tokens,
        timeout=settings.llm_timeout_seconds,
    )


def strip_code_fences(text: str) -> str:
    return re.sub(r"^```(?:json)?\s*|```$", "", text.strip(), flags=re.MULTILINE).strip()


def parse_json_object(text: str) -> dict:
    """Parse the JSON object in an LLM reply that may add fences or prose around it."""
    cleaned = strip_code_fences(text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            raise ValueError("No JSON object in the LLM reply") from None
        parsed = json.loads(match.group())
    if not isinstance(parsed, dict):
        raise ValueError("The LLM reply is not a JSON object")
    return parsed
