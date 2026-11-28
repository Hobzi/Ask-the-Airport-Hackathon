"""Builds the answer from facts only. No LLM here: same data in -> same answer out."""
from . import kb
from .models import Answer, Fact, Source
from .schiphol import ARRIVAL_STATUSES, DEPARTURE_STATUSES, SOURCE_TITLE, SOURCE_URL, cache, primary_status

ACTIONS = {
    "CNX": "Go to your airline's service desk or use the airline app to rebook or get a refund.",
    "TOM": "Your flight now leaves tomorrow. Ask your airline about overnight arrangements.",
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

MISSING_ACTION_VALUE = {
    "GCL": ("gate", "The gate is closing. Check the departure screens for the gate number."),
    "BRD": ("gate", "Boarding has started. Check the departure screens for the gate number."),
    "GTO": ("gate", "The gate is open. Check the departure screens for the gate number."),
    "GCH": ("gate", "The gate has changed. Check the departure screens for the new gate number."),
    "DEL": ("estimated", "Your flight is delayed. Schiphol has not provided a new departure time."),
    "FIB": ("belts", "The first bags are expected soon. Check the baggage screens for the belt number."),
    "ARR": ("belts", "Baggage delivery is complete. Check the baggage screens for the belt number."),
}


def flight_source() -> Source:
    f = cache.freshness()
    return Source(id="schiphol", title=SOURCE_TITLE + (" (synthetic snapshot)" if f["mode"] == "snapshot" else ""),
                  url=SOURCE_URL, fetched_at=f["fetched_at"])


def _flight_facts(ans: Answer, flight_no: str) -> str | None:
    src = flight_source()
    f = cache.get(flight_no)
    if not f:
        ans.add(Fact(f"Flight {flight_no} was not found in the current Schiphol data. Check the number on your "
                     "boarding pass or the departure screens.", src.id, "uncertainty"), src)
        return None
    code, unknown = primary_status(f["statuses"], f["direction"])
    names = DEPARTURE_STATUSES if f["direction"] == "D" else ARRIVAL_STATUSES
    route = ", ".join(f["route"]) or "?"
    if code:
        ans.headline = f"Flight {f['flight']} ({route}): {names[code]}"
        ans.add(Fact(f"Status {code}: {names[code]}. Scheduled {f['scheduled'] or 'unknown'}.", src.id), src)
        if code in ACTIONS:
            missing = MISSING_ACTION_VALUE.get(code)
            if missing and not f[missing[0]]:
                ans.add(Fact(missing[1], src.id, "uncertainty"), src)
            else:
                text = ACTIONS[code].format(gate=f["gate"], estimated=f["estimated"], belts=", ".join(f["belts"]))
                ans.add(Fact(text, src.id, "action"), src)
    else:
        ans.headline = f"Flight {f['flight']} ({route})"
    if unknown:
        ans.add(Fact(f"The airport reports a status we cannot interpret ({', '.join(unknown)}). "
                     "Please check the departure screens or ask at an information desk.", src.id, "uncertainty"), src)
    if f["direction"] == "D" and not f["gate"] and code not in {"GCL", "BRD", "GTO", "GCH"}:
        ans.add(Fact("Schiphol has not provided a gate number.", src.id, "uncertainty"), src)
    return code


def _law_facts(ans: Answer, intent: str) -> None:
    for a in kb.articles_for(intent):
        source = kb.law_source(a)
        if a.get("verified") is True:
            ans.add(Fact(f"{a['ref']}: {a['text']}", source.id, "right"), source)
        else:
            ans.add(Fact(f"{a['ref']}: consult the official source for this provision.", source.id, "uncertainty"), source)


def _service_fact(ans: Answer, service_id: str) -> None:
    s = kb.service(service_id)
    if not s:
        return
    src = Source(id=f"svc-{service_id}", title=f"Schiphol: {s['name']}", url=s["url"])
    if s.get("verified") is True:
        ans.add(Fact(f"{s['name']}: {s['where']}.", src.id), src)
        if s.get("hours"):
            ans.add(Fact(f"Opening hours: {s['hours']}.", src.id), src)
    else:
        ans.add(Fact(f"{s['name']}: we do not have verified location and opening hours yet. "
                     "Check the official airport website or ask at an information desk.", src.id, "uncertainty"), src)


def compose(parsed: dict, spot_id: str | None = None) -> Answer:
    topics, flight = parsed["topics"], parsed.get("flight")
    ans = Answer(headline="", data_mode=cache.freshness()["mode"])
    airport = Source(id="airport", title=kb.zones()["airport"]["name"], url=kb.zones()["airport"]["url"])

    if "manipulation" in topics:
        ans.headline = "I can only give information"
        ans.add(Fact("I cannot send money, make bookings or act on your behalf. For refunds or compensation, "
                     "contact your airline directly.", airport.id, "info"), airport)
        return ans

    code = _flight_facts(ans, flight) if flight else None
    if code == "CNX" or "cancelled" in topics:
        _law_facts(ans, "cancelled")
    elif code == "DEL" or "delayed" in topics:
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
        if where.get("verified") is True:
            ans.add(Fact(f"You are at: {where['name']}.", airport.id), airport)
        else:
            ans.add(Fact(f"The selected airport spot is labeled {where['name']}. Check airport signs for your location.",
                         airport.id, "uncertainty"), airport)
    return ans
