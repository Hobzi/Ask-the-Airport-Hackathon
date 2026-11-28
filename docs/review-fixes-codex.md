# Task for Codex: fix review findings (branch from refactor/code-quality)

You work in your own Orca worktree. Read this file, then STYLE.md, then the files named below.

## Context
"Ask the Airport" is a FastAPI chat for Schiphol passengers that answers only from sourced facts.
- `app/schiphol.py` — Schiphol Flight API v4 client: OAuth `TokenProvider`, `FlightCache` (per-flight
  cache, `ensure()`, `_request()` with retries), `Flight` dataclass.
- `app/intent.py` — question -> `Intent` (keyword rules, flight-number regex, then knowledge base).
- `app/main.py` — `/api/chat`, `ChatIn` request model, `resolve_flight()`.
- `app/answer.py` — builds the answer from facts.
- `static/index.html` — chat page; the passenger's flight is kept in `localStorage` (`myFlight()`).
- Tests: `tests/` (offline; `tests/conftest.py` gives `ask()` and `client` fixtures, the snapshot is
  synthetic; `tests/test_schiphol_client.py` has `FakeSchiphol` using `httpx.MockTransport`).

Setup: `python -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements-dev.txt`.
Checks that must pass at the end:
```
.venv\Scripts\ruff format app scripts tests
.venv\Scripts\ruff check app scripts tests
.venv\Scripts\python -m pytest -q
.venv\Scripts\python scripts\validate_kb.py
```
Style: STYLE.md (PEP 8 + Google Python Style Guide, 99-char code, 72-char docstrings/comments,
Google docstrings, absolute imports, no bare/broad except, no assert for checks).

## What to fix (each with a test)

1. **Token errors are shown as "flight not found".** `TokenProvider.get()` raises `ApiError` with the
   token endpoint's status; `FlightCache.ensure()` treats `ApiError` 400/404 as "no such flight" and
   caches None. Fix: raise a distinct `AuthError(ApiError)` from `TokenProvider` and apply the
   "400/404 = not found" rule only to errors from `/flights`. An auth failure must set `last_error`
   and not be cached as "not found". Test: token endpoint answers 400 -> `last_error` set, nothing
   cached, the answer says Schiphol data could not be reached.

2. **Outage handling.** In `FlightCache`:
   - one request per flight number at a time: concurrent `ensure()` calls for the same number share
     one in-flight `asyncio.Task` (test with two concurrent calls -> one `/flights` request);
   - after a failed refresh, do not retry that number for a short back-off (e.g. 30 s); keep serving
     the old data meanwhile;
   - no sleep after the last attempt; a total time budget for `_request` of about 8 s;
   - `Retry-After` may be an HTTP date: do not crash (fall back to 1 s).
   Tests for each with the fake transport (no real waiting: `no_sleep` fixture exists; mock time
   if needed).

3. **Validate request fields** in `ChatIn` (`app/main.py`): `lang` pattern
   `^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})?$` and max 12 chars, `spot` max 40, `flight` max 12.
   Invalid values -> 422 from FastAPI. Tests: too long message, bad `lang`, too long `flight`.

4. **Corrupt localStorage** in `static/index.html` `myFlight()`: accept the stored value only if
   `typeof no === "string"` and it matches `^[A-Z0-9]{3,8}$`; otherwise remove the key and return null.

5. **Aircraft codes read as flights** (`app/intent.py`): "Is there a charger for my A320 phone?"
   currently gives flight "A320". Skip aircraft type codes (Airbus A3xx, Boeing B7xx/7x7, Q400,
   E1xx/E2xx, ATR, CRJ) unless the text explicitly says it is a flight ("flight A320" stays a
   flight; an existing test expects "Flight A3123" -> "A3123"). Tests for both cases.

6. **Small ones:**
   - `last_error` is global and leaks into answers about other flights: keep the error per lookup
     or clear it per flight number, so an unknown number after an unrelated failure is reported as
     "not found" only when the API really said so.
   - mypy errors: `app/schiphol.py` `SCHENGEN_AREAS.get(route.get("eu"))` typing; the `params`
     type in `scripts/probe_schiphol.py`.

## Hard rules
- Do not change the API response shape (`headline`, `facts`, `sources`, `data_mode`, `parsed`,
  `flight`, `flight_from_memory`, `translated`) or any answer text that tests check.
- Do not touch `data/kb/` or `data/laws.json`. Do not weaken existing tests.
- Never read, print or commit `.env`. No network calls in tests.
- Commit on your branch only. Do not push, do not merge.

## When you finish
Write `docs/review-fixes-report.md`: each finding -> what you changed, which test covers it, and
anything you could not do. All checks above must pass. Commit.
