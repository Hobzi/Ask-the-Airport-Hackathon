import json
import re
from collections import defaultdict
from functools import lru_cache
from math import sqrt

from . import config
from .models import Source


QUESTION_ALIASES = {
    "checkin-schiphol-arrival-advice-001": (
        "How early should I get to the airport?", "За сколько приезжать в аэропорт?",
    ),
    "facilities-schiphol-wifi-connect-001": (
        "How do I connect to Wi-Fi?", "Как подключиться к Wi-Fi?", "Как подключиться к вайфаю?",
    ),
    "facilities-schiphol-powerbank-location-001": (
        "Where is the powerbank station?", "Can I find a powerbank station?", "Где взять пауэрбанк в Схипхоле?",
    ),
    "baggage-schiphol-storage-location-001": (
        "Where can I leave my luggage?", "Where can I store my luggage?", "Где камера хранения?",
    ),
    "transport-train-ticket-purchase-005": (
        "Where can I buy a train ticket at Schiphol?", "Где купить билет на поезд в Схипхоле?",
    ),
    "parking-schiphol-p1-address-001": (
        "Where is P1 parking?", "What is the address of Schiphol P1 parking?", "Где находится парковка P1?",
    ),
    "parking-schiphol-p6-reservation-001": (
        "Do I need to book P6 Valet parking?", "Нужно ли бронировать парковку P6 Valet?",
    ),
    "parking-schiphol-p3-shuttle-001": (
        "How often does the P3 Long Term Sheltered shuttle run?", "Есть ли шаттл с крытой парковки P3?",
    ),
    "transport-schiphol-taxi-rank-001": (
        "Where can I get a taxi at Schiphol?", "Where is the taxi rank?", "Где стоянка такси в Схипхоле?",
    ),
    "transport-schiphol-taxi-app-pickup-001": (
        "Where do I pick up my Uber at Schiphol?", "Where is the Bolt pickup point?",
        "Где сесть в Uber в Схипхоле?", "Где посадка в Bolt?",
    ),
    "transport-schiphol-ticket-machines-001": (
        "Where are the public transport ticket machines?", "Где автоматы по продаже билетов на транспорт?",
    ),
    "transport-schiphol-amsterdam-bus-001": (
        "Which bus goes from Schiphol to Amsterdam?", "Is there a night bus from Schiphol to Amsterdam?",
        "Какой автобус едет из Схипхола в Амстердам?", "Есть ли ночной автобус из Схипхола в Амстердам?",
    ),
    "passenger_rights-sturgeon-arrival-threshold-001": (
        "How is the 3-hour delay measured under Sturgeon?",
    ),
    "security-schiphol-empty-drinking-bottle-001": (
        "Can I take an empty water bottle through security?", "Можно ли пронести пустую бутылку через досмотр?",
    ),
    "passport_schengen-visa-depends-on-trip-012": (
        "Do I need a visa for the Netherlands?", "Нужна ли мне виза в Нидерланды?",
    ),
}
QUESTION_WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)?")
COURTESY_WORDS = {"please", "thanks", "пожалуйста", "спасибо"}
QUESTION_FILLER = {
    "a", "an", "the", "i", "my", "me", "you", "your", "is", "are", "was", "do", "does", "can", "could",
    "at", "in", "of", "on", "to", "for", "and", "schiphol", "airport",
}
QUESTION_QUALIFIERS = {
    "after", "before", "cabin", "checked", "empty", "full", "hold", "inside", "large", "larger", "less", "more",
    "never", "no", "non", "not", "only", "outside", "smaller", "under", "with", "without",
}
# Loose matches are limited to practical questions. Rights, entry requirements and similar rules use explicit examples.
PARAPHRASE_TOPICS = {"baggage", "checkin", "facilities", "lost_found"}
SEARCH_FILLER = QUESTION_FILLER | {
    "about", "am", "be", "been", "between", "did", "flight", "flights", "from", "get", "has", "have", "how",
    "it", "may", "or", "should", "something", "than", "that", "them", "there", "this", "we",
    "were", "what", "when", "where", "which", "who", "will", "with", "would",
}
SEARCH_EQUIVALENTS = {
    "babies": "baby", "infant": "baby", "infants": "baby", "toddler": "baby", "toddlers": "baby",
    "bath": "wash", "bathe": "wash", "baggage": "luggage", "liquids": "liquid",
}
GUIDANCE_CANDIDATE_LIMIT = 8


@lru_cache
def laws() -> dict:
    return json.loads((config.DATA / "laws.json").read_text(encoding="utf-8"))


@lru_cache
def zones() -> dict:
    return json.loads((config.DATA / "zones.json").read_text(encoding="utf-8"))


@lru_cache
def _entries_by_id() -> dict[str, dict]:
    with (config.DATA / "kb" / "entries.jsonl").open(encoding="utf-8") as file:
        entries = (json.loads(line) for line in file if line.strip())
        return {entry["id"]: entry for entry in entries}


def _question_key(text: str) -> tuple[str, ...]:
    text = re.sub(r"\bwi[\s-]+fi\b", "wifi", text.casefold().replace("’", "'"))
    text = re.sub(r"\bcheck[\s-]+in\b", "checkin", text)
    return tuple(word for word in QUESTION_WORD.findall(text) if word not in COURTESY_WORDS)


@lru_cache
def _question_index() -> dict[tuple[str, ...], set[str]]:
    index: dict[tuple[str, ...], set[str]] = {}
    for entry_id, entry in _entries_by_id().items():
        questions = (*entry["question_examples"], *QUESTION_ALIASES.get(entry_id, ()))
        for question in questions:
            index.setdefault(_question_key(question), set()).add(entry_id)
    return index


def _qualifiers(words: set[str]) -> set[str]:
    return {word for word in words if word in QUESTION_QUALIFIERS or word.endswith("n't") or re.search(r"\d", word)}


def match_guidance(message: str) -> str | None:
    key = _question_key(message)
    index = _question_index()
    if key in index:
        ids = index[key]
        return next(iter(ids)) if len(ids) == 1 else None

    words = set(key) - QUESTION_FILLER
    if len(words) < 3:
        return None
    qualifiers = _qualifiers(words)
    scores: dict[str, float] = {}
    for example, ids in index.items():
        example_words = set(example) - QUESTION_FILLER
        # Require every meaningful word in the question to occur in the example.
        if not words <= example_words or _qualifiers(example_words) != qualifiers:
            continue
        score = len(words) / len(example_words)
        if score >= 0.8:
            for entry_id in ids:
                if _entries_by_id()[entry_id]["topic"] in PARAPHRASE_TOPICS:
                    scores[entry_id] = max(scores.get(entry_id, 0), score)

    ranked = sorted(scores, key=scores.__getitem__, reverse=True)
    if ranked and (len(ranked) == 1 or scores[ranked[0]] - scores[ranked[1]] >= 0.1):
        return ranked[0]
    return None


@lru_cache
def guidance_questions() -> dict[str, str]:
    """One representative question per verified entry, for semantic matching."""
    return {entry_id: entry["question_examples"][0] for entry_id, entry in _entries_by_id().items()}


def _search_terms(question_key: tuple[str, ...]) -> set[str]:
    return {SEARCH_EQUIVALENTS.get(word, word) for word in question_key if word not in SEARCH_FILLER}


@lru_cache
def _guidance_term_index() -> dict[str, set[str]]:
    index = defaultdict(set)
    for example, entry_ids in _question_index().items():
        for term in _search_terms(example):
            index[term].update(entry_ids)
    return index


def guidance_candidates(message: str) -> dict[str, str]:
    """Rank entries for Perun using distinctive words shared with verified question examples."""
    terms = _search_terms(_question_key(message))
    index = _guidance_term_index()
    matches: dict[str, list[float]] = defaultdict(list)
    for term in sorted(terms & index.keys()):
        entry_ids = index[term]
        weight = 1 / sqrt(len(entry_ids))
        for entry_id in entry_ids:
            matches[entry_id].append(weight)

    # A single generic overlap is weak evidence for a question with several search terms.
    min_matches = min(2, len(terms))
    scores = {entry_id: sum(weights) for entry_id, weights in matches.items() if len(weights) >= min_matches}
    ranked = sorted(scores, key=lambda entry_id: (-scores[entry_id], entry_id))
    catalog = guidance_questions()
    return {entry_id: catalog[entry_id] for entry_id in ranked[:GUIDANCE_CANDIDATE_LIMIT]}


def guidance(entry_id: str) -> tuple[str, Source]:
    entry = _entries_by_id()[entry_id]
    url = entry["source_url"]
    return entry["answer"], Source(id=f"kb:{url}", title=entry["source_title"], url=url,
                                   fetched_at=entry["retrieved_at"])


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
