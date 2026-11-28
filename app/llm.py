"""Thin client for an OpenAI-compatible LLM endpoint (Perun).

The LLM classifies questions and translates verified text. Requests
use temperature 0. A disabled, unconfigured, or failed endpoint
returns None and callers fall back to deterministic behaviour.
"""

import json
import logging

import httpx

from app import config

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 60
_TRANSLATE_PROMPT = (
    "Translate each string into the target language. Keep every number, time, code, "
    "flight number, gate, article reference and URL exactly as is and in the same order. "
    'Add nothing. Reply as JSON: {"lines": [...]} with the same count and order.'
)


def enabled() -> bool:
    """Whether Perun is enabled and ready to receive requests."""
    return config.LLM_ENABLED and config.llm_configured()


async def _complete(system: str, user: str, json_mode: bool = False) -> str | None:
    """Sends one chat completion request; returns the text or None."""
    if not enabled():
        return None
    payload: dict = {
        "model": config.LLM_MODEL,
        "temperature": 0,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"} if config.LLM_API_KEY else {}
    url = f"{config.LLM_BASE_URL}/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
        # The chat works without the LLM; record why it was skipped.
        logger.warning("LLM request failed (%s): %s", type(error).__name__, error)
        return None


async def chat_json(system: str, user: str) -> dict | None:
    """Asks for a JSON object; returns None if the reply is not one."""
    reply = await _complete(system, user, json_mode=True)
    if not isinstance(reply, str):
        return None
    try:
        data = json.loads(reply)
    except json.JSONDecodeError:
        logger.warning("LLM reply is not valid JSON")
        return None
    return data if isinstance(data, dict) else None


async def translate_lines(lines: list[str], lang: str) -> list[str] | None:
    """Translates text lines one to one.

    The result still has to pass app.validator before it may be shown.

    Args:
        lines: Verified English lines.
        lang: Target language code, e.g. "uk".

    Returns:
        The translated lines, or None if the reply has the wrong shape.
    """
    request = json.dumps({"target_language": lang, "lines": lines}, ensure_ascii=False)
    reply = await chat_json(_TRANSLATE_PROMPT, request)
    translated = reply.get("lines") if reply is not None else None
    if not isinstance(translated, list) or not all(isinstance(line, str) for line in translated):
        return None
    return translated
