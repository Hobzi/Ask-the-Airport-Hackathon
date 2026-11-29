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

### Optional Perun integration

To connect Perun, fill in `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` in `.env`, set `LLM_ENABLED=true`, and restart the server. The base URL should end before `/chat/completions`.

When a passenger question misses the local knowledge base, Perun first returns the question in English. The chat searches the knowledge base again using that wording. If there is still no match, it ranks entries using shared terms from the verified question examples and sends Perun up to eight candidates. It uses the full catalog when no candidates can be ranked or when Perun receives the shortlist and finds no suitable entry. The chat renders the stored answer and source for the selected entry. Flight lookups and clear refusals use local rules. If Perun is unavailable, local answers and the uncertainty message are still available.

`/api/status` shows whether Perun is enabled in `llm`. The `perun` object reports request attempts, cumulative token usage reported by the provider, and the latest error. The counters apply to the running server process. A `null` token count means no usage has been reported yet. To exercise semantic matching, ask `What is the rule for liquids in EU?` and check that `perun.requests` increased.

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
question → local flight and knowledge-base matching
         → on a miss, optional Perun translation to English → retry knowledge-base matching
         → on a second miss, optional Perun match by meaning using ranked candidates
         → facts from: Schiphol flight cache · law knowledge base · airport services
         → answer built from facts only (deterministic, no LLM)
         → optional LLM translation, accepted only when each line preserves its literal fact values
```
- `app/schiphol.py`: Schiphol API adapter, status codes and priority, background poller (limit 100 req/min, honours `Retry-After`)
- `app/answer.py` attaches a source to each fact and uses published boarding times and delay details alongside the primary flight status.
- `app/validator.py` checks the count and order of numbers, times, codes and URLs in each translated line. This check covers literal values only. Rejected translations fall back to the English template.
- `app/intent.py` extracts flight numbers and prefers matches found in the Schiphol cache. For questions that miss the local knowledge base, it uses Perun to translate the question to English before matching again. Keyword rules remain available for local answers.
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
- [ ] Update the EU261 summaries before [Regulation (EU) 2026/2202](https://eur-lex.europa.eu/eli/reg/2026/2202/oj) applies on 23 October 2027
- [ ] QR codes for the demo spots
