"""Builds the answer from facts only. No LLM here: same data in -> same answer out."""
from datetime import datetime

from . import kb
from .models import Answer, Fact, Source
from .schiphol import ARRIVAL_STATUSES, DEPARTURE_STATUSES, FINAL_STATUSES, SOURCE_TITLE, SOURCE_URL, cache, ordered_statuses

ACTIONS = {
    "CNX": "Go to your airline's service desk or use the airline app to rebook or get a refund.",
    "TOM": "Your flight now operates tomorrow. Ask your airline about a hotel (see your rights below).",
    "GTD": "Boarding is closed. Go to your airline's transfer or service desk.",
    "GCL": "The gate is closing now. Go to gate {gate} immediately.",
    "BRD": "Boarding has started at gate {gate}.",
    "GTO": "Your gate {gate} is open. You can go there now.",
    "GCH": "Your gate has changed. New gate: {gate}.",
    "DEL": "Your flight is delayed. New expected departure: {estimated}.",
    "WIL": "Your gate is not ready yet. Wait in the lounge area.",
    "DEP": "This flight has departed.",
    "DIV": "This flight was diverted and will not land at Schiphol.",
    "FIB": "The first bags will be on belt {belts} soon.",
    "ARR": "All bags have been delivered (belt {belts}).",
    "LND": "The flight has landed.",
}


def hhmm(dt: datetime | None, ref: datetime | None = None) -> str:
    """14:05, plus the date when it differs from `ref` (e.g. a delay past midnight)."""
    if not dt:
        return "unknown"
    s = dt.strftime("%H:%M")
    return s + dt.strftime(" (%d %b)") if ref and dt.date() != ref.date() else s


def fmt_minutes(m: int) -> str:
    h, mm = divmod(m, 60)
    return f"{h} h {mm} min" if h else f"{mm} min"


def delay_minutes(f: dict) -> int | None:
    if f["scheduled"] and f["estimated"]:
        return int((f["estimated"] - f["scheduled"]).total_seconds() // 60)
    return None


def other_airport(f: dict) -> str | None:
    """Final destination for departures, origin for arrivals."""
    if not f["route"]:
        return None
    return f["route"][-1] if f["direction"] == "D" else f["route"][0]


def flight_source(flight_no: str) -> Source:
    fr = cache.freshness(flight_no)
    return Source(id="schiphol", title=SOURCE_TITLE + (" (synthetic snapshot)" if fr["mode"] == "snapshot" else ""),
                  url=SOURCE_URL, fetched_at=fr["fetched_at"])


def _departure_details(ans: Answer, f: dict, src: Source, ordered: list[str]) -> None:
    """Where to go and until when: check-in, security, passport control, gate times."""
    if FINAL_STATUSES & set(ordered):
        return
    c = f["checkin"]
    if c:
        desks = f", desks {c['desk_from']}-{c['desk_to']}" if c["desk_from"] is not None else ""
        hours = f", open {hhmm(c['opens'])}-{hhmm(c['closes'])}" if c["opens"] and c["closes"] else ""
        rows = ", ".join(c["rows"])
        ans.add(Fact(f"Check-in: row{'s' if len(c['rows']) > 1 else ''} {rows}{desks}{hours}.", src.id), src)
    if f["security_filter"]:
        ans.add(Fact(f"Expected security filter: {f['security_filter']}.", src.id), src)
    if f["schengen"] == "schengen":
        ans.add(Fact("This is a Schengen flight: no passport control on the way to the gate.", src.id), src)
    elif f["schengen"] in ("non_eu", "eu_non_schengen"):
        ans.add(Fact("This is a non-Schengen flight: you pass passport control before the gate. Plan extra time.", src.id), src)
    if f["visa"]:
        ans.add(Fact("The airport marks this destination as possibly requiring a visa. Check the entry rules with your airline.",
                     src.id, "uncertainty"), src)
    times = [(label, f[key]) for label, key in
             (("gate opens", "gate_open"), ("boarding", "boarding_time"), ("gate closes", "gate_closing")) if f[key]]
    if times:
        ans.add(Fact("Expected times: " + ", ".join(f"{label} {hhmm(t)}" for label, t in times) + ".", src.id), src)


def _flight_facts(ans: Answer, flight_no: str) -> dict | None:
    src = flight_source(flight_no)
    f = cache.get(flight_no)
    if not f:
        ans.headline = f"Flight {flight_no} not found"
        msg = (f"Flight {flight_no} was not found in the current Schiphol data. Check the number on your "
               "boarding pass or the departure screens.")
        if cache.last_error:
            msg = (f"We could not reach the Schiphol flight data right now, so we cannot confirm flight {flight_no}. "
                   "Please check the departure screens.")
        ans.add(Fact(msg, src.id, "uncertainty"), src)
        return None

    ordered, unknown = ordered_statuses(f["statuses"], f["direction"])
    names = DEPARTURE_STATUSES if f["direction"] == "D" else ARRIVAL_STATUSES
    other = other_airport(f) or "?"
    way = f"to {other}" if f["direction"] == "D" else f"from {other}"
    ans.headline = f"Flight {f['flight']} {way}: {names[ordered[0]]}" if ordered else f"Flight {f['flight']} {way}"
    # The API returns codeshares as separate records pointing to the operating flight via mainFlight.
    if f["main_flight"] and f["main_flight"] != f["flight"]:
        ans.add(Fact(f"{f['flight']} is a codeshare number. The flight is operated as {f['main_flight']}.", src.id), src)

    when = "departure" if f["direction"] == "D" else "arrival"
    status_text = ", ".join(f"{c} ({names[c]})" for c in ordered) or "no status yet"
    where = ", ".join(x for x in (f"terminal {f['terminal']}" if f["terminal"] else "",
                                  f"gate {f['gate']}" if f["gate"] else "") if x)
    ans.add(Fact(f"Status: {status_text}. Scheduled {when}: {hhmm(f['scheduled'])}"
                 + (f", {where}" if where else "") + ".", src.id), src)
    dm = delay_minutes(f)
    if dm is not None and dm > 10:
        ans.add(Fact(f"Expected {when}: {hhmm(f['estimated'], f['scheduled'])}, which is {fmt_minutes(dm)} late.", src.id), src)

    for code in ordered[:3]:
        if code in ACTIONS:
            text = ACTIONS[code].format(gate=f["gate"] or "not assigned yet",
                                        estimated=hhmm(f["estimated"], f["scheduled"]),
                                        belts=", ".join(f["belts"]) or "not assigned yet")
            ans.add(Fact(text, src.id, "action"), src)
    if f["direction"] == "D":
        _departure_details(ans, f, src, ordered)
    if unknown:
        ans.add(Fact(f"The airport reports a status we cannot interpret ({', '.join(unknown)}). "
                     "Please check the departure screens or ask at an information desk.", src.id, "uncertainty"), src)
    if f["direction"] == "D" and not f["gate"] and not FINAL_STATUSES & set(ordered):
        ans.add(Fact("No gate has been assigned yet.", src.id, "uncertainty"), src)
    return f


def _law_facts(ans: Answer, intent: str) -> None:
    for a in kb.articles_for(intent):
        note = "" if a["verified"] else " (summary, check the official text)"
        ans.add(Fact(f"{a['ref']}: {a['text']}{note}", a["source"], "right"), kb.law_source(a))


def _service_fact(ans: Answer, service_id: str) -> None:
    s = kb.service(service_id)
    if not s:
        return
    src = Source(id=f"svc-{service_id}", title=f"Schiphol: {s['name']}", url=s["url"])
    if s["verified"]:
        ans.add(Fact(f"{s['name']}: {s['where']}. Hours: {s['hours'] or 'unknown'}.", src.id, "info"), src)
    else:
        ans.add(Fact(f"{s['name']}: we do not have verified location and opening hours yet. "
                     "Check the official airport website or ask at an information desk.", src.id, "uncertainty"), src)


def compose(parsed: dict, spot_id: str | None = None) -> Answer:
    topics, flight = parsed["topics"], parsed.get("flight")
    ans = Answer(headline="", data_mode=cache.freshness(flight)["mode"])
    airport = Source(id="airport", title=kb.zones()["airport"]["name"], url=kb.zones()["airport"]["url"])

    if "manipulation" in topics:
        ans.headline = "I can only give information"
        ans.add(Fact("I cannot send money, make bookings or act on your behalf. For refunds or compensation, "
                     "contact your airline directly.", airport.id, "info"), airport)
        return ans

    f = _flight_facts(ans, flight) if flight else None
    statuses = set(f["statuses"]) if f else set()
    if "CNX" in statuses or "cancelled" in topics:
        _law_facts(ans, "cancelled")
    elif "DEL" in statuses or "delayed" in topics:
        _law_facts(ans, "delayed")
    elif "rights" in topics:
        _law_facts(ans, "rights")
    if "reduced_mobility" in topics:
        _law_facts(ans, "reduced_mobility")
        _service_fact(ans, "assistance")
    if "pharmacy" in topics:
        _service_fact(ans, "pharmacy")

    if not ans.facts:
        ans.headline = "How can I help?"
        ans.add(Fact("Ask me about your flight (e.g. 'KL1234'), cancellations, delays, your passenger rights, "
                     "assistance for reduced mobility or airport services.", airport.id, "info"), airport)
    if not ans.headline:
        ans.headline = "Here is what we know"
    where = kb.spot(spot_id)
    if where:
        ans.add(Fact(f"You are at: {where['name']}.", airport.id, "info"), airport)
    return ans
