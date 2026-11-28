import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, intent, llm, validator
from .answer import compose
from .schiphol import cache


@asynccontextmanager
async def lifespan(app: FastAPI):
    cache.load_snapshot()  # something to serve immediately; replaced by live data when the poller succeeds
    task = asyncio.create_task(cache.poll_forever()) if config.schiphol_configured() else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Ask the Airport", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=config.ROOT / "static"), name="static")


class ChatIn(BaseModel):
    message: str
    spot: str | None = None
    lang: str | None = None  # e.g. "uk", "sk"; None or "en" = no translation


@app.get("/")
def index():
    return FileResponse(config.ROOT / "static" / "index.html")


@app.get("/api/status")
def status():
    return {"flights": cache.freshness(), "llm": llm.enabled()}


@app.post("/api/chat")
async def chat(body: ChatIn):
    parsed = await intent.parse(body.message, exists=lambda flight: cache.get(flight) is not None)
    ans = compose(parsed, body.spot)
    out = ans.to_dict()
    out["parsed"] = parsed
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
