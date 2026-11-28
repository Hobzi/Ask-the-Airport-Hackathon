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

### Demo smoke test

With the app running in snapshot mode, try these questions in the browser.

| Question | Check in the answer |
|---|---|
| When does boarding for KL0645 start? | Boarding at E18 and the published boarding time, with a synthetic-data label. |
| My flight KL1234 was cancelled and I use a wheelchair. Where can I get help? | Airport assistance, how to check for rebooking and where to find airline desks, followed by sourced passenger rights. |
| Is there a pharmacy at the airport and when is it open? | Directions before and after security, 24/7 opening hours and a Schiphol source. |
| I lost my phone at Schiphol. What should I do? | The Lost & Found desk near Arrivals and the online option after leaving the airport. |
| Where can I store my luggage? | The location of Baggage Storage at Arrivals, with a Schiphol source. |
| Can I take an empty water bottle through security? | Schiphol's guidance on empty drinking bottles, with its source. |
| Where can I buy a train ticket at Schiphol? | Ticket purchase options from NS. |
| Which bus goes from Schiphol to Amsterdam? | Daytime and night bus routes, with a Schiphol source. |
| Where do I pick up my Uber at Schiphol? | Directions to the designated app pick-up point. |

## How it works
```
question → intent (rules first, LLM only if rules find nothing)
         → facts from: Schiphol flight cache · law knowledge base · airport services
         → answer built from facts only (deterministic, no LLM)
         → optional LLM translation, accepted only when each line preserves its literal fact values
```
- `app/schiphol.py`: Schiphol Public Flight API v4 client. OAuth token cached and renewed automatically; flights fetched on demand and cached per flight (10 min / 2 min / 30 s depending on time to departure); retries on 429, 5xx and timeouts; codeshares resolved via `mainFlight`.
- `app/answer.py` attaches a source to each fact and uses published boarding times and delay details alongside the primary flight status.
- `app/validator.py` checks the count and order of numbers, times, codes and URLs in each translated line. This check covers literal values only. Rejected translations fall back to the English template.
- `app/intent.py` extracts flight numbers from the passenger's message, prefers matches found in the Schiphol cache and uses keyword rules with an optional LLM fallback for topics.
- `data/laws.json` holds source-checked summaries for EU261 and Regulation 1107/2006. Only entries marked `verified: true` are shown as rights.
- `data/zones.json` holds sourced Schiphol pharmacy and mobility assistance details, plus demo QR spot labels.
- `data/kb/entries.jsonl` supplies sourced answers across all topics in the passenger knowledge base. The chat uses the recorded question examples and selected alternate phrasings. It accepts close word matches only for practical topics, with checks for scope and ambiguity. Validate the source registry and entries with `python scripts/validate_kb.py`.

Uncertainty is shown, not hidden: unknown status codes, missing gate, unknown flight, unverified service data, stale or snapshot data.
The assistant only reads data. It refuses requests to send money or act on someone's behalf.

## Data sources and attribution
| Data | Source | Licence / terms |
|---|---|---|
| Flights | [Schiphol Public Flight API](https://developer.schiphol.nl/) | Free for non-commercial use, registration |
| Passenger rights | [Regulation (EC) 261/2004](https://eur-lex.europa.eu/eli/reg/2004/261/oj), EUR-Lex | © European Union, reuse allowed |
| Reduced mobility | [Regulation (EC) 1107/2006](https://eur-lex.europa.eu/eli/reg/2006/1107/oj), EUR-Lex | © European Union, reuse allowed |
| Airport services | [Schiphol pharmacy](https://www.schiphol.nl/en/at-schiphol/services/pharmacy/), [requesting assistance](https://www.schiphol.nl/en/assistance/request/) | |
| Demo flights | `data/flights_snapshot.json` | Synthetic, made up for the demo |

## TODO
- [ ] Schiphol key: check the v4 field names in `normalize()` against a real response
- [ ] Perun: set `LLM_BASE_URL` / `LLM_MODEL`
- [ ] Update the EU261 summaries before [Regulation (EU) 2026/2202](https://eur-lex.europa.eu/eli/reg/2026/2202/oj) applies on 23 October 2027
- [ ] QR codes for the demo spots
