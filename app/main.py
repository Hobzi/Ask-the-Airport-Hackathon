"""FastAPI app: chat page, chat endpoint and status endpoint."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import config, intent, llm, validator
from app.answer import compose
from app.models import Answer, Intent
from app.schiphol import cache

MAX_MESSAGE_LENGTH = 1000
MAX_SPOT_AGE_MINUTES = 24 * 60  # The browser forgets a scan after a day.
LOOSE_FLIGHT_CANDIDATES = 2  # How many "kl 1234"-style tokens to check with the API.
# Topics where the remembered flight is what the passenger means.
# Topics whose keywords in a question tie it to the flight.
FLIGHT_TOPICS = frozenset({"boarding", "cancelled", "delayed", "rights", "reduced_mobility"})
LOST_PROPERTY_TOPICS = frozenset({"lost_found", "missing_checked_baggage"})
# Short follow-ups that mean the remembered flight; the whole question
# must match, so "let me know where the pharmacy is" does not.
FLIGHT_FOLLOWUP = re.compile(
    r"(?:where (?:do|should) i go(?: now)?|куда (?:мне )?идти|"
    r"(?:(?:what|which) )?(?:gate|terminal)(?: for my flight)?|"
    r"(?:what|where)(?: is|'s) (?:the|my) (?:gate|terminal)|"
    r"when (?:does my flight (?:depart|leave)|is (?:my flight|departure))|"
    r"(?:what is (?:the|my) )?flight status|my flight|check[ -]?in|departure|"
    r"где (?:мой )?(?:гейт|выход на посадку)|когда (?:мой )?(?:рейс|вылет)|"
    r"(?:мой )?рейс|гейт|вылет|політ|виліт|let|odlet)[.!?]*",
    re.IGNORECASE,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Uses live flight data if keys are set, else the snapshot."""
    if config.schiphol_configured():
        cache.start()
    else:
        cache.load_snapshot()
    yield
    await cache.close()


app = FastAPI(title="Ask the Airport", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=config.ROOT / "static"), name="static")


class ChatIn(BaseModel):
    """A passenger question sent by the chat page.

    Attributes:
        message: The question.
        spot: The QR spot the passenger scanned, if any.
        spot_age: Minutes since that scan, counted by the browser.
        spot_from_link: Whether the page was opened with this spot.
        lang: The passenger's language, e.g. "uk"; None for English.
        flight: The passenger's flight as remembered by the browser
            (localStorage). The server stores nothing about passengers.
    """

    message: str = Field(max_length=MAX_MESSAGE_LENGTH)
    spot: str | None = Field(default=None, max_length=40)
    spot_age: int | None = Field(default=None, ge=0, le=MAX_SPOT_AGE_MINUTES)
    spot_from_link: bool = True
    lang: str | None = Field(
        default=None, pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})?$", max_length=12
    )
    flight: str | None = Field(default=None, max_length=12)


async def _flight_from_message(message: str) -> str | None:
    """Returns a loosely typed flight ("kl 1234") the API knows."""
    for code, strict in intent.flight_candidates(message)[:LOOSE_FLIGHT_CANDIDATES]:
        if not strict and await cache.ensure(code):
            return code
    return None


def _means_remembered_flight(parsed: Intent, message: str) -> bool:
    """Whether the question means the remembered flight."""
    topics = set(parsed.topics)
    # Keywords in the question count; an LLM-guessed topic does not.
    if any(
        pattern.search(message)
        for topic in topics & FLIGHT_TOPICS
        for pattern in intent.TOPIC_PATTERNS[topic]
    ):
        return True
    return (
        not topics & LOST_PROPERTY_TOPICS
        and any(
            pattern.fullmatch(message.strip())
            for pattern in (FLIGHT_FOLLOWUP, intent.GATE_DIRECTIONS)
        )
    )


async def resolve_flight(body: ChatIn, parsed: Intent) -> bool:
    """Fills parsed.flight from the message or the browser's memory.

    Returns:
        True when the flight came from the browser's memory.
    """
    if parsed.kb_entries or intent.LOCATION in parsed.topics:
        return False
    if not parsed.flight:
        parsed.flight = await _flight_from_message(body.message)
    from_memory = False
    remembered = (body.flight or "").replace(" ", "").upper()
    if (
        not parsed.flight
        and intent.FLIGHT_FULL.match(remembered)
        and _means_remembered_flight(parsed, body.message)
    ):
        parsed.flight, from_memory = remembered, True
    if parsed.flight:
        await cache.ensure(parsed.flight)  # A cache hit, or exactly one API request.
        if parsed.topics == ["unknown"]:
            parsed.topics = ["flight_status"]
    return from_memory


async def _translate(out: dict, ans: Answer, lang: str | None) -> None:
    """Replaces the English text with a validated translation.

    When there is no LLM, or the translation changes any number, code or
    link, the verified English text stays.
    """
    if not lang or lang.startswith("en") or not llm.enabled():
        return
    lines = [ans.headline, *(fact.text for fact in ans.facts)]
    translated = await llm.translate_lines(lines, lang)
    if not translated or not validator.check_lines(lines, translated):
        return
    out["headline"] = translated[0]
    for fact, text in zip(out["facts"], translated[1:], strict=True):
        fact["text"] = text
    out["translated"] = True


@app.get("/")
def index() -> FileResponse:
    """Serves the chat page."""
    return FileResponse(config.ROOT / "static" / "index.html")


@app.get("/api/status")
def status() -> dict:
    """Reports the flight data mode, API usage and LLM availability."""
    return {
        "flights": cache.freshness(),
        "api_calls": cache.api_calls,
        "llm": llm.enabled(),
        "perun": llm.diagnostics(),
    }


@app.post("/api/chat")
async def chat(body: ChatIn) -> dict:
    """Answers a passenger question from verifiable facts."""
    parsed = await intent.parse(body.message, cache.exists)
    from_memory = await resolve_flight(body, parsed)
    spot = body.spot if body.spot_from_link or intent.LOCATION not in parsed.topics else None
    ans = compose(parsed, spot, body.spot_age)
    out = ans.to_dict()
    out["parsed"] = parsed.to_dict()
    # The browser stores the flight and sends it back; only real
    # flights are remembered.
    found = parsed.flight is not None and cache.get(parsed.flight) is not None
    out["flight"] = parsed.flight if found else None
    out["flight_from_memory"] = from_memory and found
    out["translated"] = False
    await _translate(out, ans, body.lang)
    return out
