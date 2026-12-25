"""Single entry point for LLM calls: Groq, then Anthropic, then OpenRouter."""
from __future__ import annotations

import httpx

from app.config import settings
from app.utils.logger import get_logger

log = get_logger(__name__)

_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

Message = dict[str, str]


def llm_available(groq_api_key: str | None = None) -> bool:
    return bool(
        groq_api_key or settings.groq_api_key
        or settings.anthropic_api_key or settings.openrouter_api_key
    )


def _openai_style(url: str, key: str, model: str, system: str,
                  messages: list[Message], max_tokens: int, temperature: float) -> str:
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": model,
            "messages": [{"role": "system", "content": system}, *messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
        timeout=25.0,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _anthropic(system: str, messages: list[Message], max_tokens: int) -> str:
    import anthropic

    # The Messages API requires the conversation to open with a user turn.
    while messages and messages[0]["role"] != "user":
        messages = messages[1:]
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=25.0)
    reply = client.messages.create(
        model=settings.anthropic_model, max_tokens=max_tokens,
        system=system, messages=messages,
    )
    return "".join(b.text for b in reply.content if b.type == "text").strip()


def complete(system: str, messages: list[Message] | str, *, max_tokens: int = 500,
             temperature: float = 0.3, groq_api_key: str | None = None) -> str:
    """Return the first provider's reply, or "" if none is configured or working."""
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]

    providers = []
    groq_key = groq_api_key or settings.groq_api_key
    if groq_key:
        providers.append(("Groq", lambda: _openai_style(
            _GROQ_URL, groq_key, settings.groq_model, system, messages, max_tokens, temperature)))
    if settings.anthropic_api_key:
        providers.append(("Anthropic", lambda: _anthropic(system, messages, max_tokens)))
    if settings.openrouter_api_key:
        providers.append(("OpenRouter", lambda: _openai_style(
            _OPENROUTER_URL, settings.openrouter_api_key, settings.openrouter_model,
            system, messages, max_tokens, temperature)))

    for name, call in providers:
        try:
            reply = call()
            if reply:
                return reply
        except Exception as e:
            log.warning(f"[LLM] {name} failed: {type(e).__name__}: {e}")
    return ""
