import re
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config, intent, llm, validator
from .answer import compose
from .schiphol import cache


@asynccontextmanager
async def lifespan(app: FastAPI):
    if config.schiphol_configured():
        cache.start()  # live API, flights fetched on demand
    else:
        cache.load_snapshot()  # synthetic data, labelled in the UI
    yield
    await cache.close()


app = FastAPI(title="Ask the Airport", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=config.ROOT / "static"), name="static")


class ChatIn(BaseModel):
    message: str = Field(max_length=1000)
    spot: str | None = None
    lang: str | None = None  # e.g. "uk", "sk"; None or "en" = no translation
    flight: str | None = None  # the passenger's flight remembered by the browser (localStorage), not by us


# Recognized flight topics and short follow-ups can refer to the remembered flight.
FLIGHT_TOPICS = {"boarding", "cancelled", "delayed", "rights", "reduced_mobility"}
LOST_PROPERTY_TOPICS = {"lost_found", "missing_checked_baggage"}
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


async def resolve_flight(body: ChatIn, parsed: dict) -> bool:
    """Fill parsed["flight"]. Returns True when it came from the browser's memory."""
    if parsed.get("kb_entry"):
        return False
    if not parsed.get("flight"):
        # "kl 1234" / "kl1234" (typed on a phone) is only trusted if the flight really exists.
        for code, strict in intent.flight_candidates(body.message)[:2]:
            if not strict and await cache.ensure(code):
                parsed["flight"] = code
                break
    from_memory = False
    remembered = (body.flight or "").replace(" ", "").upper()
    if not parsed.get("flight") and intent.FLIGHT_FULL.match(remembered):
        topics = set(parsed["topics"])
        has_flight_topic = any(
            pattern.search(body.message)
            for topic in topics & FLIGHT_TOPICS
            for pattern in intent.TOPIC_PATTERNS[topic]
        )
        if has_flight_topic or (
            not topics & LOST_PROPERTY_TOPICS and FLIGHT_FOLLOWUP.fullmatch(body.message.strip())
        ):
            parsed["flight"], from_memory = remembered, True
    if parsed.get("flight"):
        await cache.ensure(parsed["flight"])  # cache hit or exactly one API request
        if parsed["topics"] == ["unknown"]:
            parsed["topics"] = ["flight_status"]
    return from_memory


@app.get("/")
def index():
    return FileResponse(config.ROOT / "static" / "index.html")


@app.get("/api/status")
async def status():
    return {
        "flights": cache.freshness(),
        "api_calls": cache.api_calls,
        "llm": llm.enabled(),
        "perun": llm.diagnostics(),
    }


@app.post("/api/chat")
async def chat(body: ChatIn):
    parsed = await intent.parse(body.message, cache.exists)
    from_memory = await resolve_flight(body, parsed)
    ans = compose(parsed, body.spot)
    out = ans.to_dict()
    out["parsed"] = parsed
    # The browser stores this and sends it back with the next question. Only real flights are remembered.
    found = parsed.get("flight") and cache.get(parsed["flight"])
    out["flight"] = parsed["flight"] if found else None
    out["flight_from_memory"] = bool(from_memory and found)
    out["translated"] = False
    if body.lang and not body.lang.startswith("en") and llm.enabled():
        lines = [ans.headline] + [f.text for f in ans.facts]
        tr = await llm.translate_lines(lines, body.lang)
        if tr and validator.check_lines(lines, tr):  # otherwise keep the verified English text
            out["headline"] = tr[0]
            for f, t in zip(out["facts"], tr[1:]):
                f["text"] = t
            out["translated"] = True
    return out
