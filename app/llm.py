"""Thin client for an OpenAI-compatible endpoint (Perun). Always temperature 0."""
import json

import httpx

from . import config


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
            r = await client.post(f"{config.LLM_BASE_URL}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
    except Exception:
        return None


async def chat_json(system: str, user: str) -> dict | None:
    out = await _complete(system, user, json_mode=True)
    try:
        return json.loads(out) if out else None
    except json.JSONDecodeError:
        return None


async def translate_lines(lines: list[str], lang: str) -> list[str] | None:
    """Translate fact lines one-to-one. The validator decides if the result may be shown."""
    out = await chat_json(
        "Translate each string into the target language. Keep every number, time, code, "
        "flight number, gate and article reference exactly as is. Add nothing. "
        'Reply as JSON: {"lines": [...]} with the same count and order.',
        json.dumps({"target_language": lang, "lines": lines}, ensure_ascii=False),
    )
    if not out or len(out.get("lines", [])) != len(lines):
        return None
    return out["lines"]
