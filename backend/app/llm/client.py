"""One small interface over three LLM providers.

`complete_json` asks for JSON and validates it with Pydantic. If anything goes wrong it raises
LLMError, and the calling agent falls back to its built-in rules, so the app never gets stuck.
In mock mode `get_llm()` returns None and the rules are used directly.

The order of preference is: the main provider (LLM_PROVIDER), then the fallback (LLM_FALLBACK, by
default a local Qwen model in Ollama), then the built-in rules.
"""
import json
import os
import re
import threading
import time
from typing import Callable, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .. import config

T = TypeVar("T", bound=BaseModel)

# Defaults checked against each provider's documentation in December 2026. Override with LLM_MODEL.
DEFAULT_MODELS = {"gemini": "gemini-3.5-flash-lite", "groq": "openai/gpt-oss-120b", "ollama": "qwen3.5:4b"}


class LLMError(RuntimeError):
    """The model could not give a usable reply. The message is safe to show (it never holds a key)."""


COOLDOWN_SECONDS = 60
_failed_at: dict[str, float] = {}  # provider -> when it last failed
_warming: set[str] = set()


def ollama_url() -> str:
    return os.getenv("OLLAMA_URL", "http://localhost:11434")


class LLM:
    def __init__(self, provider: str, model: str, key: str = ""):
        self.provider, self.model, self._key = provider, model, key

    # Each method returns (url, headers, body) and knows where the reply text sits.
    def _request(self, system: str, user: str) -> tuple[str, dict, dict]:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if self.provider == "gemini":
            return (f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                    {"x-goog-api-key": self._key},
                    {"systemInstruction": {"parts": [{"text": system}]},
                     "contents": [{"role": "user", "parts": [{"text": user}]}],
                     "generationConfig": {"responseMimeType": "application/json", **self._thinking()}})
        if self.provider == "groq":
            return ("https://api.groq.com/openai/v1/chat/completions", {"Authorization": f"Bearer {self._key}"},
                    {"model": self.model, "messages": messages, "temperature": 0.1,
                     "response_format": {"type": "json_object"}})
        return (ollama_url() + "/api/chat", {},
                {"model": self.model, "messages": messages, "format": "json", "stream": False, "think": False, "keep_alive": "30m",
                 "options": {"temperature": 0.1, "num_ctx": 8192}})

    def loaded(self) -> bool:
        """Can it answer quickly? A local model that is not in memory yet can take minutes to load."""
        if self.provider != "ollama":
            return True
        try:
            running = httpx.get(ollama_url() + "/api/ps", timeout=3).json().get("models", [])
        except (httpx.HTTPError, ValueError):
            return True  # let the real request report what is wrong
        return any(m.get("name") == self.model for m in running)

    def warm_up(self) -> None:
        """Load a local model in the background so that the next request can use it."""
        if self.model in _warming:
            return
        _warming.add(self.model)

        def load():
            try:  # a request with no prompt only loads the model
                httpx.post(ollama_url() + "/api/generate", json={"model": self.model, "keep_alive": "30m",
                                                                 "options": {"num_ctx": 8192}}, timeout=600)
            except httpx.HTTPError:
                pass
            finally:
                _warming.discard(self.model)

        threading.Thread(target=load, daemon=True).start()

    def _thinking(self) -> dict:
        """Gemini 3 and newer think deeply by default. Our tasks are short, so ask for less and answer sooner."""
        level = config.GEMINI_THINKING
        return {"thinkingConfig": {"thinkingLevel": level}} if level and "-2." not in self.model else {}

    def _text(self, data: dict) -> str:
        if self.provider == "gemini":
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if self.provider == "groq":
            return data["choices"][0]["message"]["content"]
        return data["message"]["content"]

    def complete_text(self, system: str, user: str) -> str:
        url, headers, body = self._request(system, user)
        for attempt in range(2):
            try:
                # A local model may need a long first load from disk.
                limit = max(config.LLM_TIMEOUT, 180) if self.provider == "ollama" else config.LLM_TIMEOUT
                res = httpx.post(url, headers=headers, json=body, timeout=limit)
            except httpx.TimeoutException as exc:
                raise LLMError(f"{self.provider} took too long to reply") from exc
            except httpx.HTTPError as exc:
                raise LLMError(f"could not reach {self.provider}") from exc
            if res.status_code in (429, 500, 503) and attempt == 0:
                time.sleep(2)
                continue
            break
        if res.status_code != 200:
            reason = {400: "rejected the request (check the API key and model name)", 401: "rejected the API key",
                      403: "rejected the API key", 404: f"does not know the model '{self.model}'",
                      429: "rate limit reached"}.get(res.status_code, f"returned error {res.status_code}")
            if res.status_code == 429 and "PerDay" in res.text:
                reason = f"daily free quota used up for {self.model}"
            raise LLMError(f"{self.provider} {reason}")
        try:
            return self._text(res.json())
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError(f"{self.provider} sent an empty reply") from exc

    def complete_json(self, system: str, user: str, schema: type[T], notify: Callable[[str], None] | None = None) -> T:
        text = self.complete_text(system, user)
        match = re.search(r"\{.*\}", text or "", re.S)  # tolerate code fences around the JSON
        try:
            return schema.model_validate(json.loads(match.group(0) if match else ""))
        except (ValueError, ValidationError) as exc:
            raise LLMError("the model's reply was not in the expected format") from exc


class FallbackLLM:
    """Tries each model in turn. A model that just failed is skipped for a minute,
    so one outage does not make every step of the demo wait for it again."""

    def __init__(self, models: list[LLM]):
        self.models = models
        self.model = models[0].model  # becomes the model that actually answered

    def complete_json(self, system: str, user: str, schema: type[T], notify: Callable[[str], None] | None = None) -> T:
        now = time.monotonic()
        ready = [m for m in self.models if now - _failed_at.get(m.provider, -COOLDOWN_SECONDS) >= COOLDOWN_SECONDS]
        errors = []
        for i, llm in enumerate(ready or self.models[-1:]):
            # As a backup, a local model must not make the user wait for it to load.
            if llm is not self.models[0] and not llm.loaded():
                llm.warm_up()
                errors.append(f"{llm.model} is still loading")
                if notify and i + 1 >= len(ready) and len(errors) == 1:
                    notify(f"{llm.model} is still loading")
                continue
            try:
                reply = llm.complete_json(system, user, schema)
            except LLMError as exc:
                # a used-up daily quota will not recover in a minute, so leave that model alone for an hour
                _failed_at[llm.provider] = time.monotonic() + (3600 if "daily" in str(exc) else 0)
                errors.append(str(exc))
                if notify and i + 1 < len(ready):
                    notify(f"{exc}. Switching to {ready[i + 1].model}.")
                continue
            _failed_at.pop(llm.provider, None)
            self.model = llm.model
            return reply
        raise LLMError("; ".join(errors))


def _build(provider: str, model: str) -> LLM | None:
    """One provider, or None if it is unknown or its key is missing."""
    if provider not in DEFAULT_MODELS:
        return None
    key = os.getenv(f"{provider.upper()}_API_KEY", "").strip()
    if provider != "ollama" and not key:
        return None
    return LLM(provider, model or DEFAULT_MODELS[provider], key)


def _chain() -> list[LLM]:
    if config.LLM_PROVIDER not in DEFAULT_MODELS:  # mock mode: no model at all
        return []
    models = [_build(config.LLM_PROVIDER, config.LLM_MODEL)]
    if config.LLM_FALLBACK != config.LLM_PROVIDER:
        models.append(_build(config.LLM_FALLBACK, config.LLM_FALLBACK_MODEL))
    return [m for m in models if m]


def get_llm() -> FallbackLLM | None:
    """The configured models, or None for offline mode."""
    models = _chain()
    return FallbackLLM(models) if models else None


def status() -> dict:
    models, wanted = _chain(), config.LLM_PROVIDER
    note = None
    if wanted in ("gemini", "groq") and not os.getenv(f"{wanted.upper()}_API_KEY", "").strip():
        note = f"{wanted.upper()}_API_KEY is not set in .env"
    if not models:
        return {"mode": "offline", "provider": "mock", "model": "built-in rules", "fallback": None, "note": note}
    return {"mode": "llm", "provider": models[0].provider, "model": models[0].model,
            "fallback": models[1].model if len(models) > 1 else None, "note": note}
