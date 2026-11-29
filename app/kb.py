"""Static knowledge: passenger rights, services and the knowledge base.

Knowledge base entries (data/kb/entries.jsonl) hold sourced answers with
example questions. A passenger question is matched to an entry in two
steps:

1. Exact match with an example question or an alias from
   data/guidance.json (after normalising case, punctuation and courtesy
   words).
2. Scored match, only when the rules in app.intent found no topic: the
   important words of the question must be covered by the examples of
   one entry, clearly better than by any other entry. Rare words weigh
   more than common ones. Only practical topics are matched this way;
   passenger rights and entry requirements need an exact example.

Callers must not modify the dicts returned by the cached loaders.
"""

import json
import math
import re
from collections import Counter
from functools import cache

from app import config
from app.models import MapLink, Source

_WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)?")
_COURTESY = frozenset({"please", "thanks", "пожалуйста", "спасибо"})
# Words that carry no meaning for matching.
_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "i",
        "my",
        "me",
        "you",
        "your",
        "we",
        "our",
        "us",
        "it",
        "this",
        "that",
        "there",
        "here",
        "is",
        "are",
        "was",
        "be",
        "am",
        "do",
        "does",
        "did",
        "can",
        "could",
        "should",
        "must",
        "will",
        "would",
        "have",
        "has",
        "had",
        "need",
        "get",
        "go",
        "take",
        "bring",
        "find",
        "how",
        "what",
        "where",
        "when",
        "which",
        "who",
        "why",
        "any",
        "some",
        "much",
        "many",
        "at",
        "in",
        "of",
        "on",
        "to",
        "for",
        "and",
        "or",
        "by",
        "from",
        "through",
        "via",
        "if",
        "so",
        "just",
        "also",
        "now",
        "something",
        "anything",
        "schiphol",
        "airport",
    ]
)
# Words that change a question's meaning; a match must contain them.
_QUALIFIERS = frozenset(
    [
        "after",
        "before",
        "cabin",
        "checked",
        "empty",
        "full",
        "hold",
        "inside",
        "large",
        "larger",
        "less",
        "more",
        "never",
        "no",
        "non",
        "not",
        "only",
        "outside",
        "smaller",
        "under",
        "with",
        "without",
    ]
)
# Topics that may be matched by score. Rights, entry requirements
# and similar rules need an exact example question.
SCORED_TOPICS = frozenset(
    {
        "baggage",
        "checkin",
        "facilities",
        "lost_found",
        "parking",
        "security",
        "transfer",
        "transport",
    }
)
MIN_COVERAGE = 0.75  # Share of the question's word weight an entry must cover.
MIN_MARGIN = 0.15  # Lead the best entry needs over the second best.
MAX_SINGLE_WORD_ENTRIES = 3  # A one-word question may match up to 3.
MAX_RESULTS = 2  # Entries shown together when they fit equally well.
_STEM_SUFFIXES = (("ies", "y"), ("ing", ""), ("es", ""), ("s", ""))
_MIN_STEM = 3


# ---------- loaders ----------


def _read_json(name: str) -> dict:
    return json.loads((config.DATA / name).read_text(encoding="utf-8"))


@cache
def laws() -> dict:
    """Returns data/laws.json: EU261 and Regulation 1107/2006."""
    return _read_json("laws.json")


@cache
def zones() -> dict:
    """Returns data/zones.json: the airport, QR spots, services."""
    return _read_json("zones.json")


@cache
def _guidance_config() -> dict:
    return _read_json("guidance.json")


@cache
def _entries_by_id() -> dict[str, dict]:
    with (config.DATA / "kb" / "entries.jsonl").open(encoding="utf-8") as file:
        entries = (json.loads(line) for line in file if line.strip())
        return {entry["id"]: entry for entry in entries}


@cache
def _articles_by_id() -> dict[str, dict]:
    return {article["id"]: article for article in laws()["articles"]}


# ---------- text normalisation ----------


def _words(text: str) -> tuple[str, ...]:
    """Splits a question into lower-case words, minus courtesies."""
    text = re.sub(r"\bwi[\s-]+fi\b", "wifi", text.casefold().replace("’", "'"))
    text = re.sub(r"\bcheck[\s-]+in\b", "checkin", text)
    return tuple(word for word in _WORD.findall(text) if word not in _COURTESY)


def _stem(word: str) -> str:
    """Strips an English ending, so "buses" and "bus" compare equal."""
    for suffix, replacement in _STEM_SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= _MIN_STEM:
            return word[: -len(suffix)] + replacement
    return word


def _content(words: tuple[str, ...]) -> frozenset[str]:
    """Returns the stems of the meaningful words."""
    return frozenset(_stem(word) for word in words if word not in _STOPWORDS)


def _qualifiers(words: tuple[str, ...]) -> frozenset[str]:
    """Returns meaning-changing words: negations, sizes, numbers."""
    return frozenset(
        word
        for word in words
        if word in _QUALIFIERS or word.endswith("n't") or any(c.isdigit() for c in word)
    )


# ---------- indexes ----------


def _example_questions(entry_id: str) -> tuple[str, ...]:
    aliases = _guidance_config()["question_aliases"].get(entry_id, ())
    return (*_entries_by_id()[entry_id]["question_examples"], *aliases)


@cache
def _exact_index() -> dict[tuple[str, ...], frozenset[str]]:
    index: dict[tuple[str, ...], set[str]] = {}
    for entry_id in _entries_by_id():
        for question in _example_questions(entry_id):
            index.setdefault(_words(question), set()).add(entry_id)
    return {key: frozenset(ids) for key, ids in index.items()}


@cache
def _scored_index() -> tuple[dict[str, frozenset[str]], dict[str, frozenset[str]], Counter]:
    """Returns stems and qualifiers per entry, entries per stem."""
    stems: dict[str, frozenset[str]] = {}
    qualifiers: dict[str, frozenset[str]] = {}
    for entry_id, entry in _entries_by_id().items():
        if entry["topic"] not in SCORED_TOPICS:
            continue
        words = tuple(w for q in _example_questions(entry_id) for w in _words(q))
        stems[entry_id] = _content(words)
        qualifiers[entry_id] = _qualifiers(words)
    frequency = Counter(stem for entry_stems in stems.values() for stem in entry_stems)
    return stems, qualifiers, frequency


# ---------- matching ----------


def match_guidance(message: str, *, scored: bool = True) -> tuple[str, ...]:
    """Finds the knowledge base entries that answer a question.

    Args:
        message: The passenger's question.
        scored: Whether to try the scored match after the exact match.
            The caller disables it when the rules already found a topic.

    Returns:
        One entry id; two ids of the same topic when both fit
        equally well (e.g. the taxi rank and the ride-hailing pickup
        point); or an empty tuple when no entry answers clearly.
    """
    words = _words(message)
    ids = _exact_index().get(words)
    if ids is not None:
        return tuple(ids) if len(ids) == 1 else ()
    return _scored_match(words) if scored else ()


def _scored_match(words: tuple[str, ...]) -> tuple[str, ...]:
    stems, qualifiers, frequency = _scored_index()
    known = {stem for stem in _content(words) if stem in frequency}
    if not known:
        return ()
    if len(known) == 1 and frequency[next(iter(known))] > MAX_SINGLE_WORD_ENTRIES:
        return ()  # One common word, e.g. "transfer", is too vague.
    entries = len(stems)
    weight = {stem: math.log(1 + entries / frequency[stem]) for stem in known}
    # An unknown word ("Heathrow") counts as the rarest, so a question
    # about something we do not cover does not match by its other words.
    unknown = len(_content(words) - frequency.keys())
    total = sum(weight.values()) + unknown * math.log(1 + entries)
    asked = _qualifiers(words)
    scores = {
        entry_id: sum(weight[stem] for stem in known & entry_stems) / total
        for entry_id, entry_stems in stems.items()
        if asked <= qualifiers[entry_id]
    }
    ranked = sorted(scores, key=scores.__getitem__, reverse=True)
    best = ranked[0] if ranked else None
    if best is None or scores[best] < MIN_COVERAGE:
        return ()
    close = [entry_id for entry_id in ranked if scores[best] - scores[entry_id] < MIN_MARGIN]
    if len(close) == 1:
        return (best,)
    topics = {_entries_by_id()[entry_id]["topic"] for entry_id in close}
    if len(close) == MAX_RESULTS and len(topics) == 1:
        return tuple(close)
    return ()  # Several entries or topics fit equally well: do not guess.


# ---------- candidates for the LLM ----------

# More words to ignore when picking candidates, and synonyms to fold.
_SEARCH_FILLER = _STOPWORDS | frozenset(
    {"about", "been", "between", "flight", "flights", "it", "may", "something", "than"}
    | {"them", "were", "with"}
)
_SEARCH_EQUIVALENTS = {
    "babies": "baby",
    "infant": "baby",
    "infants": "baby",
    "toddler": "baby",
    "toddlers": "baby",
    "bath": "wash",
    "bathe": "wash",
    "baggage": "luggage",
    "liquids": "liquid",
}
GUIDANCE_CANDIDATE_LIMIT = 8  # Entries offered to the LLM at a time.
MIN_SHARED_TERMS = 2  # One shared generic word is weak evidence.


@cache
def guidance_questions() -> dict[str, str]:
    """Returns one example question per entry, for the LLM to pick."""
    return {
        entry_id: entry["question_examples"][0] for entry_id, entry in _entries_by_id().items()
    }


def _search_terms(words: tuple[str, ...]) -> frozenset[str]:
    return frozenset(_SEARCH_EQUIVALENTS.get(w, w) for w in words if w not in _SEARCH_FILLER)


@cache
def _term_index() -> dict[str, frozenset[str]]:
    index: dict[str, set[str]] = {}
    for question, ids in _exact_index().items():
        for term in _search_terms(question):
            index.setdefault(term, set()).update(ids)
    return {term: frozenset(ids) for term, ids in index.items()}


def guidance_candidates(message: str) -> dict[str, str]:
    """Ranks entries for the LLM by rare words shared with examples.

    Returns:
        Up to GUIDANCE_CANDIDATE_LIMIT entry ids with an example
        question each, best first.
    """
    terms = _search_terms(_words(message))
    index = _term_index()
    weights: dict[str, list[float]] = {}
    for term in sorted(terms & index.keys()):
        weight = 1 / math.sqrt(len(index[term]))
        for entry_id in index[term]:
            weights.setdefault(entry_id, []).append(weight)
    needed = min(MIN_SHARED_TERMS, len(terms))
    scores = {entry_id: sum(w) for entry_id, w in weights.items() if len(w) >= needed}
    ranked = sorted(scores, key=lambda entry_id: (-scores[entry_id], entry_id))
    catalog = guidance_questions()
    return {entry_id: catalog[entry_id] for entry_id in ranked[:GUIDANCE_CANDIDATE_LIMIT]}


# ---------- answers ----------


def guidance(entry_id: str) -> tuple[str, Source]:
    """Returns the answer of a knowledge base entry and its source."""
    entry = _entries_by_id()[entry_id]
    url = entry["source_url"]
    source = Source(
        id=f"kb:{url}", title=entry["source_title"], url=url, fetched_at=entry["retrieved_at"]
    )
    return entry["answer"], source


def guidance_plan(topic: str) -> dict | None:
    """Returns the entries to show for a recognised topic, if any.

    Returns:
        A dict with "entries" (a list of {"entry", optional
        "condition"}) and an optional "headline", or None for topics
        without a plan.
    """
    return _guidance_config()["topics"].get(topic)


def entry_ids() -> frozenset[str]:
    """Returns the ids of all knowledge base entries."""
    return frozenset(_entries_by_id())


def articles_for(intent: str) -> list[dict]:
    """Returns the law articles for an intent, e.g. "cancelled"."""
    return [_articles_by_id()[i] for i in laws()["intent_articles"].get(intent, [])]


def law_source(article: dict) -> Source:
    """Returns the source (regulation or ruling) of a law article."""
    source = laws()["sources"][article["source"]]
    return Source(id=article["source"], title=source["title"], url=source["url"])


def service(service_id: str) -> dict | None:
    """Returns an airport service, e.g. "pharmacy"."""
    return next((s for s in zones()["services"] if s["id"] == service_id), None)


@cache
def _map_links() -> dict:
    return _read_json("map_links.json")


def map_place(key: str) -> MapLink | None:
    """Returns the official map link for an entry or service.

    Args:
        key: A knowledge base entry id, or "svc:<id>" for a service.
    """
    return destination(_map_links()["for"].get(key, ""))


def destination(key: str) -> MapLink | None:
    """Returns the map pin for a facility entrance or pier."""
    place = _map_links()["places"].get(key)
    if place is None:
        return None
    return MapLink(
        key=key,
        name=place["name"],
        url=map_url(place["location"]),
        level=place["level"],
        zone=place["zone"],
        sign=place["sign"],
    )


@cache
def _routes() -> dict:
    return _read_json("routes.json")


def verified_steps(spot_id: str, key: str) -> list[tuple[str, Source]]:
    """Returns sourced steps in walking order for a verified route."""
    catalog = _routes()
    route = catalog["spots"].get(spot_id, {}).get(key)
    if not route or route["verified"] is not True:
        return []
    steps = []
    for step_id in route["steps"]:
        step = catalog["steps"][step_id]
        ref = step["source"]
        if ref.startswith(_map_links()["base_url"]):
            source = Source(id=ref, title="Schiphol airport map", url=ref)
        else:
            _, source = guidance(ref)
        steps.append((step["text"], source))
    return steps


def map_url(location: str) -> str:
    """Returns the official map URL of a location id."""
    return _map_links()["base_url"] + location


def level_name(level: int) -> str:
    """Returns the map's name of a floor, e.g. "Plaza & Arrivals"."""
    return _map_links()["levels"][str(level)]


def spot(spot_id: str | None) -> dict | None:
    """Returns the QR spot a passenger scanned, if known."""
    return zones()["spots"].get(spot_id or "")


def fresh_spot(spot_id: str | None, age: int | None) -> dict | None:
    """Returns a known scan that can still serve as a route origin."""
    if age is not None and age > config.SPOT_FRESH_MINUTES:
        return None
    return spot(spot_id)
