# Ask the Airport · Schiphol

Code Europe Hackathon 2026, Challenge #6. Passengers scan a QR code at the airport and a chat opens in the browser.
No app to install and no login. Answers come **only from verifiable facts**, and every line links to its source.

## Run
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # optional: Schiphol + LLM keys
uvicorn app.main:app --reload
```
Open http://localhost:8000. The QR code for a spot points to `http://<host>:8000/?spot=pier-d` (spots are in `data/zones.json`).
Tests: `pytest -q`

Without keys the app still runs: flights come from a **synthetic snapshot** (labelled in the UI), and answers use English templates without an LLM.

## How it works
```
question → intent (rules first, LLM only if rules find nothing)
         → facts from: Schiphol flight cache · law knowledge base · airport services
         → answer built from facts only (deterministic, no LLM)
         → optional LLM translation, accepted only when each line preserves its literal fact values
```
- `app/schiphol.py`: Schiphol API adapter, status codes and priority, background poller (limit 100 req/min, honours `Retry-After`)
- `app/answer.py`: composes the answer from facts; every fact has a `source_id`
- `app/validator.py` checks the count and order of numbers, times, codes and URLs in each translated line. This check covers literal values only. Rejected translations fall back to the English template.
- `app/intent.py` extracts flight numbers from the passenger's message and uses keyword rules with an optional LLM fallback for topics.
- `data/laws.json`: EU261 and Reg. 1107/2006 summaries with article references (`verified` flag)
- `data/zones.json`: QR spots and airport services (placeholders until verified)

Uncertainty is shown, not hidden: unknown status codes, missing gate, unknown flight, unverified service data, stale or snapshot data.
The assistant only reads data. It refuses requests to send money or act on someone's behalf.

## Data sources and attribution
| Data | Source | Licence / terms |
|---|---|---|
| Flights | [Schiphol Public Flight API](https://developer.schiphol.nl/) | Free for non-commercial use, registration |
| Passenger rights | [Regulation (EC) 261/2004](https://eur-lex.europa.eu/eli/reg/2004/261/oj), EUR-Lex | © European Union, reuse allowed |
| Reduced mobility | [Regulation (EC) 1107/2006](https://eur-lex.europa.eu/eli/reg/2006/1107/oj), EUR-Lex | © European Union, reuse allowed |
| Airport services | [schiphol.nl](https://www.schiphol.nl/en/) (TODO) | |
| Demo flights | `data/flights_snapshot.json` | Synthetic, made up for the demo |

## TODO
- [ ] Schiphol key: check the v4 field names in `normalize()` against a real response
- [ ] Perun: set `LLM_BASE_URL` / `LLM_MODEL`
- [ ] Check every `laws.json` entry against EUR-Lex and set `verified: true`
- [ ] Fill in `zones.json` services (pharmacy, assistance) from schiphol.nl
- [ ] QR codes for the demo spots
