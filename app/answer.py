"""Builds the answer from facts only. No LLM here: same data in -> same answer out."""

from datetime import datetime

from app import kb
from app.models import Answer, Fact, Source
from app.schiphol import (
    ARRIVAL_STATUSES,
    DEPARTURE_STATUSES,
    FINAL_STATUSES,
    SOURCE_TITLE,
    SOURCE_URL,
    cache,
    primary_status,
)

ACTIONS = {
    "TOM": "Schiphol expects departure on a later date than scheduled. Ask your airline about overnight arrangements.",
    "GTD": "Boarding is closed. Go to your airline's transfer or service desk.",
    "GCL": "The gate is closing now. Go to gate {gate} immediately.",
    "BRD": "Boarding has started at gate {gate}.",
    "GTO": "Your gate {gate} is open. You can go there now.",
    "GCH": "Your gate has changed. New gate: {gate}.",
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
    "FIB": (
        "belts",
        "The first bags are expected soon. Check the baggage screens for the belt number.",
    ),
    "ARR": (
        "belts",
        "Baggage delivery is complete. Check the baggage screens for the belt number.",
    ),
}

GATE_ACTIONS = {"GCL", "BRD", "GTO", "GCH"}
BOARDING_ENDED = {"GTD", "DEP"}


def hhmm(dt: datetime | str | None, ref: datetime | None = None) -> str:
    """14:05, plus the date when it differs from `ref` (e.g. a delay past midnight)."""
    if not dt:
        return "unknown"
    if isinstance(dt, str):  # defensive: data that was not normalized
        return dt
    s = dt.strftime("%H:%M")
    return (
        s + dt.strftime(" (%d %b)") if isinstance(ref, datetime) and dt.date() != ref.date() else s
    )


def fmt_minutes(m: int) -> str:
    h, mm = divmod(m, 60)
    return f"{h} h {mm} min" if h else f"{mm} min"


def delay_minutes(f: dict) -> int | None:
    if isinstance(f["scheduled"], datetime) and isinstance(f["estimated"], datetime):
        return int((f["estimated"] - f["scheduled"]).total_seconds() // 60)
    return None


def flight_source(freshness: dict) -> Source:
    title = SOURCE_TITLE + (" (synthetic snapshot)" if freshness["mode"] == "snapshot" else "")
    return Source(id="schiphol", title=title, url=SOURCE_URL, fetched_at=freshness["fetched_at"])


def _departure_details(ans: Answer, f: dict, src: Source, code: str | None) -> None:
    """Where to go before the gate: check-in, security filter, passport control, visa."""
    if code in FINAL_STATUSES:
        return
    c = f.get("checkin")
    if c:
        desks = f", desks {c['desk_from']}-{c['desk_to']}" if c["desk_from"] is not None else ""
        hours = (
            f", open {hhmm(c['opens'])}-{hhmm(c['closes'])}" if c["opens"] and c["closes"] else ""
        )
        ans.add(
            Fact(
                f"Check-in: row{'s' if len(c['rows']) > 1 else ''} {', '.join(c['rows'])}{desks}{hours}.",
                src.id,
            ),
            src,
        )
    if f.get("security_filter"):
        ans.add(Fact(f"Expected security filter: {f['security_filter']}.", src.id), src)
    if f.get("schengen") == "schengen":
        ans.add(
            Fact("This is a Schengen flight: no passport control on the way to the gate.", src.id),
            src,
        )
    elif f.get("schengen") in ("non_eu", "eu_non_schengen"):
        ans.add(
            Fact(
                "This is a non-Schengen flight: you pass passport control before the gate. Plan extra time.",
                src.id,
            ),
            src,
        )
    if f.get("visa"):
        ans.add(
            Fact(
                "The airport marks this destination as possibly requiring a visa. Check the entry rules with your airline.",
                src.id,
                "uncertainty",
            ),
            src,
        )


def _flight_facts(ans: Answer, flight_no: str, asks_boarding: bool, freshness: dict) -> str | None:
    src = flight_source(freshness)
    stale = ans.data_mode == "stale"
    if stale:
        ans.add(
            Fact(
                "These flight records may be out of date. Check the airport screens for live information.",
                src.id,
                "uncertainty",
            ),
            src,
        )
    f = cache.get(flight_no)
    if not f:
        msg = (
            f"Flight {flight_no} was not found in the available Schiphol data. Check the number on your "
            "boarding pass or the departure screens."
        )
        if cache.last_error:
            msg = (
                f"We could not reach the Schiphol flight data right now, so we cannot confirm flight {flight_no}. "
                "Please check the departure screens."
            )
        ans.add(Fact(msg, src.id, "uncertainty"), src)
        return None
    code, unknown = primary_status(f["statuses"], f["direction"])
    departure = f["direction"] == "D"
    names = DEPARTURE_STATUSES if departure else ARRIVAL_STATUSES
    route = ", ".join(f["route"])
    ans.headline = f"Flight {f['flight']}" + (f" ({route})" if route else "")
    main_flight = f.get("main_flight")
    if (
        main_flight and main_flight != f["flight"]
    ):  # the API returns codeshares as separate records
        ans.add(
            Fact(
                f"{f['flight']} is a codeshare number. The flight is operated as {main_flight}.",
                src.id,
            ),
            src,
        )

    schedule_label = "departure" if departure else "arrival"
    where = ", ".join(x for x in (f"terminal {f['terminal']}" if f.get("terminal") else "",) if x)
    schedule = (
        f"Scheduled {schedule_label}: {hhmm(f['scheduled'])}"
        + (f", {where}" if where else "")
        + "."
    )
    if code:
        ans.headline += f": {names[code]}"
        ans.add(Fact(f"Status {code}: {names[code]}. {schedule}", src.id), src)
        if not stale and code == "TOM" and not departure:
            ans.add(Fact("Schiphol expects arrival on a later date than scheduled.", src.id), src)
        elif not stale and code in ACTIONS:
            missing = MISSING_ACTION_VALUE.get(code)
            if missing and not f[missing[0]]:
                ans.add(Fact(missing[1], src.id, "uncertainty"), src)
            else:
                text = ACTIONS[code].format(gate=f["gate"], belts=", ".join(f["belts"]))
                ans.add(Fact(text, src.id, "action"), src)
    elif f["scheduled"]:
        ans.add(Fact(schedule, src.id), src)
    if unknown:
        ans.add(
            Fact(
                f"The airport reports a status we cannot interpret ({', '.join(unknown)}). "
                "Please check the departure screens or ask at an information desk.",
                src.id,
                "uncertainty",
            ),
            src,
        )
    elif code is None:
        ans.add(Fact("Schiphol has not provided a flight status.", src.id, "uncertainty"), src)

    if code == "CNX":
        return "cancelled"
    if not departure:
        if f["actual"] and code != "DIV":
            ans.add(Fact(f"Actual landing: {hhmm(f['actual'], f['scheduled'])}.", src.id), src)
        elif f["estimated"] and code not in {"DIV", "LND", "FIB", "ARR"}:
            ans.add(
                Fact(f"Expected landing: {hhmm(f['estimated'], f['scheduled'])}.", src.id), src
            )
        if asks_boarding:
            ans.add(
                Fact(
                    "This record is for an arriving flight. Check the flight number of your departure.",
                    src.id,
                    "uncertainty",
                ),
                src,
            )
        return None

    delayed = code == "TOM" or "DEL" in f["statuses"]
    if code not in BOARDING_ENDED:
        if delayed:
            if code not in {"TOM", "DEL"}:
                ans.add(Fact("Schiphol also reports a departure delay (DEL).", src.id), src)
            if f["estimated"]:
                dm = delay_minutes(f)
                late = f", which is {fmt_minutes(dm)} late" if dm and dm > 10 else ""
                ans.add(
                    Fact(
                        f"Expected departure: {hhmm(f['estimated'], f['scheduled'])}{late}.",
                        src.id,
                    ),
                    src,
                )
            else:
                ans.add(
                    Fact(
                        "Schiphol has not provided a revised departure time.",
                        src.id,
                        "uncertainty",
                    ),
                    src,
                )
        if stale or code not in GATE_ACTIONS:
            if f["gate"]:
                ans.add(Fact(f"Departure gate: {f['gate']}.", src.id), src)
            else:
                ans.add(
                    Fact("Schiphol has not provided a gate number.", src.id, "uncertainty"), src
                )
        if f["boarding_time"] and code != "GCL":
            ans.add(
                Fact(
                    f"Expected boarding start: {hhmm(f['boarding_time'], f['scheduled'])}.", src.id
                ),
                src,
            )
        elif asks_boarding and code not in {"BRD", "GCL"}:
            ans.add(
                Fact(
                    "Schiphol has not provided a boarding start time. Check the departure screens.",
                    src.id,
                    "uncertainty",
                ),
                src,
            )
        if f.get("gate_closing") and code not in {"GTD"}:
            ans.add(
                Fact(f"Expected gate closing: {hhmm(f['gate_closing'], f['scheduled'])}.", src.id),
                src,
            )
    _departure_details(ans, f, src, code)
    return "delayed" if delayed else None


def _law_facts(ans: Answer, intent: str) -> None:
    for a in kb.articles_for(intent):
        source = kb.law_source(a)
        if a.get("verified") is True:
            ans.add(Fact(f"{a['ref']}: {a['text']}", source.id, "right"), source)
        else:
            ans.add(
                Fact(
                    f"{a['ref']}: consult the official source for this provision.",
                    source.id,
                    "uncertainty",
                ),
                source,
            )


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
        ans.add(
            Fact(
                f"{s['name']}: we do not have verified location and opening hours yet. "
                "Check the official airport website or ask at an information desk.",
                src.id,
                "uncertainty",
            ),
            src,
        )


def _guidance_fact(ans: Answer, entry_id: str, condition: str = "") -> None:
    text, source = kb.guidance(entry_id)
    if condition:
        text = f"{condition}, {text[0].lower()}{text[1:]}"
    ans.add(Fact(text, source.id, "action"), source)


def compose(parsed: dict, spot_id: str | None = None) -> Answer:
    topics, flight = parsed["topics"], parsed.get("flight")
    freshness = cache.freshness(flight)  # freshness of THIS flight's data
    ans = Answer(headline="", data_mode=freshness["mode"])
    airport = Source(
        id="airport", title=kb.zones()["airport"]["name"], url=kb.zones()["airport"]["url"]
    )

    if "manipulation" in topics:
        ans.headline = "I can only give information"
        ans.add(
            Fact(
                "I cannot send money, make bookings or act on your behalf. For refunds or compensation, "
                "contact your airline directly.",
                airport.id,
                "info",
            ),
            airport,
        )
        return ans

    if entry_id := parsed.get("kb_entry"):
        text, source = kb.guidance(entry_id)
        ans.add(Fact(text, source.id), source)

    disruption = _flight_facts(ans, flight, "boarding" in topics, freshness) if flight else None
    if "reduced_mobility" in topics:
        _service_fact(ans, "assistance")
    cancelled = disruption == "cancelled" or "cancelled" in topics
    if cancelled or "rebooking" in topics:
        _guidance_fact(ans, "disruptions-schiphol-rebooking-check-001")
        _guidance_fact(ans, "disruptions-schiphol-rebooking-desk-001")
        _guidance_fact(ans, "disruptions-schiphol-service-desks-001")
    if cancelled:
        if not flight:
            ans.add(
                Fact(
                    "Enter your flight number to check the status reported by Schiphol.",
                    airport.id,
                    "uncertainty",
                ),
                airport,
            )
        _law_facts(ans, "cancelled")
    elif disruption == "delayed" or "delayed" in topics:
        _law_facts(ans, "delayed")
    elif "rights" in topics:
        _law_facts(ans, "rights")
    if "reduced_mobility" in topics:
        _law_facts(ans, "reduced_mobility")
    if "pharmacy" in topics:
        _service_fact(ans, "pharmacy")
    if "missing_checked_baggage" in topics:
        ans.headline = ans.headline or "Missing checked baggage"
        _guidance_fact(ans, "lost_found-schiphol-checked-baggage-airline-001")
    elif "lost_found" in topics:
        ans.headline = ans.headline or "Lost property at Schiphol"
        _guidance_fact(
            ans, "lost_found-schiphol-still-at-airport-001", "If you are still at Schiphol"
        )
        _guidance_fact(ans, "lost_found-schiphol-kelderplein-001")
        _guidance_fact(
            ans, "lost_found-schiphol-left-airport-001", "If you have already left the airport"
        )
        _guidance_fact(ans, "lost_found-schiphol-checked-baggage-airline-001")

    if not ans.facts:
        ans.headline = "How can I help?"
        if "boarding" in topics and not flight:
            ans.add(
                Fact(
                    "Enter the flight number from your boarding pass so I can look up boarding information.",
                    airport.id,
                    "uncertainty",
                ),
                airport,
            )
        else:
            ans.add(
                Fact(
                    "Ask me about your flight (e.g. 'KL1234'), cancellations, delays, your passenger rights, "
                    "assistance for reduced mobility or airport services.",
                    airport.id,
                ),
                airport,
            )
    if not ans.headline:
        ans.headline = "Here is what we know"
    where = kb.spot(spot_id)
    if where:
        if where.get("verified") is True:
            ans.add(Fact(f"You are at: {where['name']}.", airport.id), airport)
        else:
            ans.add(
                Fact(
                    f"The selected airport spot is labeled {where['name']}. Check airport signs for your location.",
                    airport.id,
                    "uncertainty",
                ),
                airport,
            )
    return ans
