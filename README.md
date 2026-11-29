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
Open http://localhost:8000. A QR code for a spot points to `http://<host>:8000/?spot=lounge-2` (spots are in `data/zones.json`). Print the cards with `python scripts/make_qr_cards.py https://<demo-host>`; run it again whenever the demo address changes.
Select **Where am I?** to see the last QR location saved on this device, even after reopening the chat. A new scan replaces it. The browser keeps it for a day. For the first 20 minutes the assistant can use it as the route origin, including when Perun picks a destination from the knowledge base. Older scans are reported with their age and a request to scan again.
Tests: `pytest -q` (offline, no keys needed).

### Code style
The code follows [STYLE.md](STYLE.md): PEP 8 and the Google Python Style Guide, 99-character
code lines, 72-character comments and docstrings. Before a commit:
```bash
pip install -r requirements-dev.txt
ruff format app scripts tests
ruff check app scripts tests
pytest -q
```

Without keys the app still runs: flights come from a **synthetic snapshot** (labelled in the UI), and answers use English templates without an LLM.

### Optional Perun integration

To connect Perun, fill in `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` in `.env`, set `LLM_ENABLED=true`, and restart the server. The base URL should end before `/chat/completions`.

When a passenger question misses the local knowledge base, Perun first returns the question in English. The chat searches the knowledge base again using that wording. If there is still no match, it ranks entries using shared terms from the verified question examples and sends Perun up to eight candidates. It uses the full catalog when no candidates can be ranked or when Perun receives the shortlist and finds no suitable entry. The chat renders the stored answer and source for the selected entry. Flight lookups and clear refusals use local rules. If Perun is unavailable, local answers and the uncertainty message are still available.

`/api/status` shows whether Perun is enabled in `llm`. The `perun` object reports request attempts, cumulative token usage reported by the provider, and the latest error. The counters apply to the running server process. A `null` token count means no usage has been reported yet. To exercise semantic matching, ask `What does the EU allow for liquids in hand luggage?` and check that `perun.requests` increased.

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
- `app/schiphol.py`: Schiphol Public Flight API v4 client. OAuth token cached and renewed automatically; flights fetched on demand and cached per flight (10 min / 2 min / 30 s depending on time to departure); retries on 429, 5xx and timeouts; codeshares resolved via `mainFlight`.
- `app/answer.py` attaches a source to each fact and uses published boarding times and delay details alongside the primary flight status.
- `app/validator.py` checks the count and order of numbers, times, codes and URLs in each translated line. This check covers literal values only. Rejected translations fall back to the English template.
- `app/intent.py` extracts flight numbers from the passenger's message, prefers matches found in the Schiphol cache and uses keyword rules. For questions that miss the local knowledge base, it uses Perun (if enabled) to translate the question to English before matching again, then lets Perun pick an entry from ranked candidates.
- `data/laws.json` holds source-checked summaries for EU261 and Regulation 1107/2006. Only entries marked `verified: true` are shown as rights.
- `data/zones.json` holds sourced Schiphol pharmacy and mobility assistance details, plus the QR spots: their level, zone (before security, Lounge 1, or the intercontinental Lounges 2 and 3) and place on the official Schiphol airport map.
- `data/map_links.json` links places from our answers to the official Schiphol airport map (`schiphol.nl/en/airport-maps/?location=...`), with their level and zone, all checked on that map. With a fresh QR scan (under 20 minutes), the answer starts with the way there: which level to take and which signs to follow, or that security or passport control is in the way. The browser keeps the scan for a day and sends its age; the server stores nothing.
- `data/kb/entries.jsonl` supplies sourced answers across all topics in the passenger knowledge base. A question first needs an exact match with an example question or an alias from `data/guidance.json`. When the keyword rules find no topic, a scored match follows: rare words weigh more, one entry must clearly win (two entries of the same topic are shown together), and only practical topics qualify; passenger rights and entry rules need an exact example. `data/guidance.json` also lists which entries to show for rule topics such as lost property. Validate the source registry and entries with `python scripts/validate_kb.py`.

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
- [ ] Update the EU261 summaries before [Regulation (EU) 2026/2202](https://eur-lex.europa.eu/eli/reg/2026/2202/oj) applies on 23 October 2027
- [x] QR codes for the demo spots
