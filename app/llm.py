"""Thin client for an OpenAI-compatible endpoint (Perun). Always temperature 0."""

import json

import httpx

from app import config


def enabled() -> bool:
    return config.llm_configured()


async def _complete(system: str, user: str, json_mode: bool = False) -> str | None:
    payload = {
        "model": config.LLM_MODEL,
        "temperature": 0,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"} if config.LLM_API_KEY else {}
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"{config.LLM_BASE_URL}/chat/completions", json=payload, headers=headers
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
    except Exception:
        return None


async def chat_json(system: str, user: str) -> dict | None:
    out = await _complete(system, user, json_mode=True)
    if not isinstance(out, str):
        return None
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


async def translate_lines(lines: list[str], lang: str) -> list[str] | None:
    """Translate fact lines one-to-one. The validator decides if the result may be shown."""
    out = await chat_json(
        "Translate each string into the target language. Keep every number, time, code, "
        "flight number, gate, article reference and URL exactly as is and in the same order. "
        "Add nothing. "
        'Reply as JSON: {"lines": [...]} with the same count and order.',
        json.dumps({"target_language": lang, "lines": lines}, ensure_ascii=False),
    )
    translated = out.get("lines") if out is not None else None
    if not isinstance(translated, list) or not all(isinstance(line, str) for line in translated):
        return None
    return translated
