# Task for Codex: finish the chat design (Schiphol style) and redesign the answer messages

You work in your own Orca worktree on a branch made from `feature/design`. Read this whole file first.

## The product
"Ask the Airport": a chat for passengers at Amsterdam Schiphol (hackathon challenge "Ask the Airport").
Passengers scan a QR code and the chat opens in the phone browser. Many of them are **stressed** (cancelled
flight, gate change, late for boarding). Judges score: accuracy 35%, practical value 25%,
transparency of sources and uncertainty 20%, technical execution 20%.

The backend is FastAPI (`app/`). The whole UI is one file: `static/index.html` (HTML + CSS + JS, no build step).

## Run it
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000.
- Without `.env` the app runs on **synthetic demo flights** (try `KL1234` cancelled, `HV5678` delayed + gate change,
  `KL0645` boarding, `KL1999` arrival, `XX0001` unknown status).
- For **live Schiphol data**, copy `D:\Hackathon\.env` into your worktree root. Never commit `.env` (it is in `.gitignore`).
  With live data, use real flight numbers from the departures board (e.g. find a delayed or cancelled flight).
- Tests: `.venv\Scripts\python -m pytest -q` must stay green (70 tests now).

## Part 1: finish the design in the style of schiphol.nl
Current `static/index.html` already has a first version. Finish and polish it **by these style rules**:

| Token | Value | Use |
|---|---|---|
| ink | `#2E3F42` | header background, main text |
| bg | `#EDF6FC` | page background |
| sky | `#C8E2F0`, `#B9D5E5` | light blocks, pill tracks, chips |
| blue | `#2670C7` | primary action, active pill, "what to do now" |
| gold | `#C9B46A` (approx.) | header title |
| orange | `#E8742A` (approx.) | thin rule under the header, attention |

- Shapes: pills fully rounded (`9999px`), cards `16px` radius, white search-like input with a round blue send button.
- Typography: clean sans-serif (system font stack). **Do not** use Schiphol's own font ("RSG") or any Schiphol logo,
  images or other brand assets. Keep the footer line "Hackathon prototype — not an official Schiphol service".
- Mobile first (375 px wide) and a centred column on desktop (max ~720 px).
- All states must look finished: empty/welcome, sending ("Checking…"), error, data badge (live / outdated / demo),
  "Your flight ✕" chip, long answers, answers with only uncertainty.
- Accessibility: WCAG AA contrast, visible keyboard focus, buttons with labels, `aria-live` for new answers,
  text that can be enlarged without breaking the layout.

## Part 2: redesign how answer messages look (main goal)
The user does **not** like how answers look now. Make them **intuitive at a glance for a stressed passenger**:
1. One glance = "what is happening + what do I do now". Status (e.g. Cancelled / Delayed / Boarding / Gate change)
   and the next action must be the most visible things.
2. Then the key numbers a passenger looks for: gate, terminal, times (scheduled / expected / boarding / gate closing),
   check-in rows and desks, security filter, passport control (Schengen or not). Consider a compact layout
   (e.g. a small "boarding-pass"-like block or labelled rows) instead of a long bullet list.
3. Uncertainty ("Schiphol has not provided a gate", "may be out of date", "not found") must stay clearly visible,
   never hidden.
4. Passenger rights and sources: available but folded, so they do not overwhelm.
5. Non-flight answers (pharmacy, assistance, "How can I help?") must also look good and clear.
6. Use the real answers as your test material: ask the demo flights above and, with `.env`, real flights.

### How answer data arrives (`POST /api/chat`)
```json
{
  "headline": "Flight KL1275 (CPH): Gate change",
  "facts": [{"text": "...", "source_id": "schiphol", "kind": "info|action|right|uncertainty"}],
  "sources": [{"id": "schiphol", "title": "...", "url": "...", "fetched_at": "ISO or null"}],
  "data_mode": "live|stale|snapshot|none",
  "flight": "KL1275 or null", "flight_from_memory": false, "translated": false
}
```
Facts are plain English strings built in `app/answer.py` (for example "Expected departure: 17:20, which is 30 min late.",
"Check-in: rows 6, 7, 8, desks 1-10, open 13:50-16:10.", "Expected security filter: VF1.").

If a clean layout really needs structured data (gate, times, status code), you may **add new optional fields**
to the response in `app/answer.py` / `app/models.py` (for example a `flight_card` object), but:
- keep every existing field and its meaning, so the existing tests and the current UI logic keep working;
- every value shown must come from the data, never invented; every shown fact must still link to its source;
- add tests for any new field.
Prefer a frontend-only solution if it is good enough.

## Hard rules
- Do not change `app/intent.py`, `app/validator.py`, `app/llm.py`, `app/schiphol.py` (other people own them).
- Keep: the source link for every fact, visible uncertainty, the remembered-flight chip and `localStorage` logic,
  the quick-question chips, the disclaimer.
- No external CDNs, fonts or trackers (the demo must work offline on the hackathon Wi-Fi).
- Never commit `.env` or any key. Do not push and do not merge: commit on your branch only; we review first.

## When you finish
1. Check in a browser at 375 px and at desktop width, with demo flights and (if `.env`) live flights:
   cancelled, delayed, boarding, arrival, unknown flight, pharmacy, "Where do I go?" after a flight.
2. `pytest -q` green.
3. Write `docs/design-report.md`: what changed and why, before/after description, what you could not verify.
4. Commit on your branch.
