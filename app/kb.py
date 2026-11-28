import json
from functools import lru_cache

from . import config
from .models import Source


@lru_cache
def laws() -> dict:
    return json.loads((config.DATA / "laws.json").read_text(encoding="utf-8"))


@lru_cache
def zones() -> dict:
    return json.loads((config.DATA / "zones.json").read_text(encoding="utf-8"))


def articles_for(intent: str) -> list[dict]:
    data = laws()
    by_id = {a["id"]: a for a in data["articles"]}
    return [by_id[i] for i in data["intent_articles"].get(intent, [])]


def law_source(article: dict) -> Source:
    s = laws()["sources"][article["source"]]
    return Source(id=article["source"], title=s["title"], url=s["url"])


def service(service_id: str) -> dict | None:
    return next((s for s in zones()["services"] if s["id"] == service_id), None)


def spot(spot_id: str | None) -> dict | None:
    return zones()["spots"].get(spot_id or "")
