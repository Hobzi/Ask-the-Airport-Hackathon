import re
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import config, intent, llm, validator
from app.answer import compose
from app.schiphol import cache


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
    flight: str | None = (
        None  # the passenger's flight remembered by the browser (localStorage), not by us
    )


# Topics where the remembered flight is what the passenger means ("where do I go?", "is it delayed?").
FLIGHT_TOPICS = {
    "flight_status",
    "boarding",
    "cancelled",
    "delayed",
    "rights",
    "reduced_mobility",
    "unknown",
}
LOST_PROPERTY_TOPICS = {"lost_found", "missing_checked_baggage"}
FLIGHT_WORDS = re.compile(
    r"(?<!\w)(gate|board|check.?in|terminal|depart|my flight|flight|where do i go|"
    r"рейс|гейт|выход|посадк|регистрац|вылет|куда (мне )?идти|політ|виліт|let\b|odlet)",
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
        if topics & FLIGHT_TOPICS or (
            not topics & LOST_PROPERTY_TOPICS and FLIGHT_WORDS.search(body.message)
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
def status():
    return {"flights": cache.freshness(), "api_calls": cache.api_calls, "llm": llm.enabled()}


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
