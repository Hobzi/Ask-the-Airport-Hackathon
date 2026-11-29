"""Builds the passenger answer from facts only.

No LLM here: the same data always gives the same answer. Every line
comes from a source: the Schiphol flight data, a law article, an
airport service or a knowledge base entry.
"""

import enum
import re
from datetime import datetime

from app import config, kb
from app.intent import GATE_ROUTE, LOCATION
from app.models import ACTION, RIGHT, UNCERTAINTY, Answer, Intent, MapLink, Source
from app.schiphol import (
    ARRIVAL_STATUSES,
    DEPARTURE_STATUSES,
    FINAL_STATUSES,
    SOURCE_TITLE,
    SOURCE_URL,
    Flight,
    cache,
    primary_status,
)

ACTIONS = {
    "TOM": "Schiphol expects departure on a later date than scheduled. "
    "Ask your airline about overnight arrangements.",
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
# Statuses whose action needs a value Schiphol may not publish yet.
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
GATE_ACTIONS = frozenset({"GCL", "BRD", "GTO", "GCH"})
BOARDING_ENDED = frozenset({"GTD", "DEP"})
LANDED = frozenset({"DIV", "LND", "FIB", "ARR"})
MIN_REPORTED_DELAY = 10  # Minutes; smaller differences are not called late.
LANDSIDE = "landside"
INTERCONTINENTAL = "intercontinental"
_LOW_D_GATES = range(1, 58)
_HIGH_D_GATES = range(59, 88)
_MAPPED_M_GATES = range(1, 8)
_PASSPORT_SOURCE = Source(
    id="lounge-passport-control",
    title="Schiphol: passport checks between lounges",
    url="https://www.schiphol.nl/en/blog/why-isnt-my-passport-always-checked-at-schiphol/",
)
# Words that stay capitalised when a condition is put before an answer.
_PROPER_NOUNS = frozenset({"Schiphol", "Amsterdam", "KLM", "NS", "EU"})


class Disruption(enum.Enum):
    """A disruption found in the flight data."""

    CANCELLED = "cancelled"
    DELAYED = "delayed"


# ---------- formatting ----------


def hhmm(when: datetime | None, ref: datetime | None = None) -> str:
    """Formats a time as "14:05", plus the date if not ref's day."""
    if when is None:
        return "unknown"
    text = when.strftime("%H:%M")
    if ref is not None and when.date() != ref.date():
        text += when.strftime(" (%d %b)")
    return text


def fmt_minutes(minutes: int) -> str:
    """Formats a duration as "2 h 40 min" or "35 min"."""
    hours, rest = divmod(minutes, 60)
    return f"{hours} h {rest} min" if hours else f"{rest} min"


def join_condition(condition: str, text: str) -> str:
    """Puts a condition before an answer: "If X, come to the desk".

    The answer's first letter is lowered unless the first word is an
    acronym or a proper noun such as "Schiphol".
    """
    first_word = text.split(maxsplit=1)[0]
    if first_word.isupper() or first_word in _PROPER_NOUNS:
        return f"{condition}, {text}"
    return f"{condition}, {text[0].lower()}{text[1:]}"


def flight_source(freshness: dict) -> Source:
    """Returns the Schiphol flight data source with its fetch time."""
    title = SOURCE_TITLE + (" (synthetic snapshot)" if freshness["mode"] == "snapshot" else "")
    return Source(id="schiphol", title=title, url=SOURCE_URL, fetched_at=freshness["fetched_at"])


# ---------- flight ----------


def _not_found(ans: Answer, flight_no: str, src: Source, freshness: dict) -> None:
    if freshness["last_error"]:
        text = (
            f"We could not reach the Schiphol flight data right now, so we cannot confirm "
            f"flight {flight_no}. Please check the departure screens."
        )
    elif freshness["mode"] == "live" and freshness["fetched_at"] is None:
        text = (
            f"We cannot confirm flight {flight_no} from the available Schiphol data. "
            "Check the number on your boarding pass or the departure screens."
        )
    else:
        text = (
            f"Flight {flight_no} was not found in the available Schiphol data. Check the "
            "number on your boarding pass or the departure screens."
        )
    ans.add(text, src, UNCERTAINTY)


def _status_action(ans: Answer, flight: Flight, src: Source, code: str) -> None:
    """Adds what to do now for the main status."""
    if code == "TOM" and not flight.is_departure:
        ans.add("Schiphol expects arrival on a later date than scheduled.", src)
        return
    if code not in ACTIONS:
        return
    missing = MISSING_ACTION_VALUE.get(code)
    if missing and not getattr(flight, missing[0]):
        ans.add(missing[1], src, UNCERTAINTY)
    else:
        text = ACTIONS[code].format(gate=flight.gate, belts=", ".join(flight.belts))
        ans.add(text, src, ACTION)


def _status_facts(
    ans: Answer, flight: Flight, src: Source, code: str | None, unknown: list[str], stale: bool
) -> None:
    """Adds the headline, status, schedule and what to do now."""
    names = DEPARTURE_STATUSES if flight.is_departure else ARRIVAL_STATUSES
    route = ", ".join(flight.route)
    ans.headline = f"Flight {flight.flight}" + (f" ({route})" if route else "")
    if flight.main_flight != flight.flight:  # The API returns codeshares as separate records.
        ans.add(
            f"{flight.flight} is a codeshare number. "
            f"The flight is operated as {flight.main_flight}.",
            src,
        )
    label = "departure" if flight.is_departure else "arrival"
    terminal = f", terminal {flight.terminal}" if flight.terminal else ""
    schedule = f"Scheduled {label}: {hhmm(flight.scheduled)}{terminal}."
    if code:
        ans.headline += f": {names[code]}"
        ans.add(f"Status {code}: {names[code]}. {schedule}", src)
        if not stale:
            _status_action(ans, flight, src, code)
    elif flight.scheduled:
        ans.add(schedule, src)
    if unknown:
        ans.add(
            f"The airport reports a status we cannot interpret ({', '.join(unknown)}). "
            "Please check the departure screens or ask at an information desk.",
            src,
            UNCERTAINTY,
        )
    elif code is None:
        ans.add("Schiphol has not provided a flight status.", src, UNCERTAINTY)


def _arrival_facts(
    ans: Answer, flight: Flight, src: Source, code: str | None, asks_boarding: bool
) -> None:
    if flight.actual and code != "DIV":
        ans.add(f"Actual landing: {hhmm(flight.actual, flight.scheduled)}.", src)
    elif flight.estimated and code not in LANDED:
        ans.add(f"Expected landing: {hhmm(flight.estimated, flight.scheduled)}.", src)
    if asks_boarding:
        ans.add(
            "This record is for an arriving flight. Check the flight number of your departure.",
            src,
            UNCERTAINTY,
        )


def _delay_facts(ans: Answer, flight: Flight, src: Source, code: str | None) -> None:
    if code not in {"TOM", "DEL"}:
        ans.add("Schiphol also reports a departure delay (DEL).", src)
    if flight.estimated is None:
        ans.add("Schiphol has not provided a revised departure time.", src, UNCERTAINTY)
        return
    minutes = flight.delay_minutes
    late = (
        f", which is {fmt_minutes(minutes)} late"
        if minutes and minutes > MIN_REPORTED_DELAY
        else ""
    )
    ans.add(f"Expected departure: {hhmm(flight.estimated, flight.scheduled)}{late}.", src)


def _departure_times(
    ans: Answer, flight: Flight, src: Source, code: str | None, stale: bool, asks_boarding: bool
) -> bool:
    """Adds delay, gate and boarding times; returns True if delayed."""
    delayed = code == "TOM" or "DEL" in flight.statuses
    if code in BOARDING_ENDED:
        return delayed
    if delayed:
        _delay_facts(ans, flight, src, code)
    if stale or code not in GATE_ACTIONS:
        if flight.gate:
            ans.add(f"Departure gate: {flight.gate}.", src)
        else:
            ans.add("Schiphol has not provided a gate number.", src, UNCERTAINTY)
    if flight.boarding_time and code != "GCL":
        ans.add(f"Expected boarding start: {hhmm(flight.boarding_time, flight.scheduled)}.", src)
    elif asks_boarding and code not in {"BRD", "GCL"}:
        ans.add(
            "Schiphol has not provided a boarding start time. Check the departure screens.",
            src,
            UNCERTAINTY,
        )
    if flight.gate_closing:
        ans.add(f"Expected gate closing: {hhmm(flight.gate_closing, flight.scheduled)}.", src)
    return delayed


def _departure_details(
    ans: Answer,
    flight: Flight,
    src: Source,
    code: str | None,
    airside: bool,
) -> None:
    """Adds check-in, security and passport control before the gate."""
    if code in FINAL_STATUSES:
        return
    if checkin := flight.checkin:
        rows = f"row{'s' if len(checkin.rows) > 1 else ''} {', '.join(checkin.rows)}"
        desks = (
            f", desks {checkin.desk_from}-{checkin.desk_to}"
            if checkin.desk_from is not None
            else ""
        )
        hours = (
            f", open {hhmm(checkin.opens)}-{hhmm(checkin.closes)}"
            if checkin.opens and checkin.closes
            else ""
        )
        ans.add(f"Check-in: {rows}{desks}{hours}.", src)
    if flight.security_filter:
        ans.add(f"Expected security filter: {flight.security_filter}.", src)
    if flight.schengen == "schengen":
        detail = "." if airside else ": no passport control on the way to the gate."
        ans.add(f"This is a Schengen flight{detail}", src)
    elif flight.schengen in {"non_eu", "eu_non_schengen"}:
        detail = (
            "." if airside else ": you pass passport control before the gate. Plan extra time."
        )
        ans.add(f"This is a non-Schengen flight{detail}", src)
    if flight.visa:
        ans.add(
            "The airport marks this destination as possibly requiring a visa. "
            "Check the entry rules with your airline.",
            src,
            UNCERTAINTY,
        )


def _flight_facts(
    ans: Answer,
    flight_no: str,
    asks_boarding: bool,
    freshness: dict,
    airside: bool,
) -> tuple[Disruption | None, str | None]:
    """Adds flight facts and returns any disruption and active gate."""
    src = flight_source(freshness)
    stale = ans.data_mode == "stale"
    if stale:
        ans.add(
            "These flight records may be out of date. Check the airport screens for live "
            "information.",
            src,
            UNCERTAINTY,
        )
    flight = cache.get(flight_no)
    if flight is None:
        _not_found(ans, flight_no, src, freshness)
        return None, None
    code, unknown = primary_status(list(flight.statuses), flight.direction)
    _status_facts(ans, flight, src, code, unknown, stale)
    if code == "CNX":
        return Disruption.CANCELLED, None
    if not flight.is_departure:
        _arrival_facts(ans, flight, src, code, asks_boarding)
        return None, None
    delayed = _departure_times(ans, flight, src, code, stale, asks_boarding)
    _departure_details(ans, flight, src, code, airside)
    gate = None
    if not stale and not (FINAL_STATUSES | BOARDING_ENDED | {"WIL", "TOM"}).intersection(
        flight.statuses
    ):
        gate = flight.gate
    return (Disruption.DELAYED if delayed else None), gate


# ---------- rights, services, knowledge base ----------


def _law_facts(ans: Answer, intent_name: str) -> None:
    for article in kb.articles_for(intent_name):
        source = kb.law_source(article)
        if article.get("verified") is True:
            ans.add(f"{article['ref']}: {article['text']}", source, RIGHT)
        else:
            text = f"{article['ref']}: consult the official source for this provision."
            ans.add(text, source, UNCERTAINTY)


def _service_facts(ans: Answer, service_id: str) -> None:
    service = kb.service(service_id)
    if not service:
        return
    src = Source(id=f"svc-{service_id}", title=f"Schiphol: {service['name']}", url=service["url"])
    if service.get("verified") is not True:
        ans.add(
            f"{service['name']}: we do not have verified location and opening hours yet. "
            "Check the official airport website or ask at an information desk.",
            src,
            UNCERTAINTY,
        )
        return
    ans.add(f"{service['name']}: {service['where']}.", src)
    if service.get("hours"):
        ans.add(f"Opening hours: {service['hours']}.", src)
    _map_link(ans, f"svc:{service_id}")


def _map_link(ans: Answer, key: str) -> None:
    """Links the place an entry or service names on the airport map."""
    if link := kb.map_place(key):
        ans.add_map_link(link)


def _guidance_facts(ans: Answer, topic: str) -> None:
    """Adds the knowledge base entries configured for a topic."""
    plan = kb.guidance_plan(topic)
    if plan is None:
        return
    ans.headline = ans.headline or plan.get("headline", "")
    for item in plan["entries"]:
        text, source = kb.guidance(item["entry"])
        if condition := item.get("condition"):
            text = join_condition(condition, text)
        ans.add(text, source, ACTION)
        _map_link(ans, item["entry"])


def _disruption_facts(
    ans: Answer, intent: Intent, disruption: Disruption | None, airport: Source
) -> None:
    """Adds help first (assistance, rebooking), then the rights."""
    topics = intent.topics
    if "reduced_mobility" in topics:
        _service_facts(ans, "assistance")
    cancelled = disruption is Disruption.CANCELLED or "cancelled" in topics
    if cancelled or "rebooking" in topics:
        _guidance_facts(ans, "rebooking")
    if cancelled:
        if not intent.flight:
            ans.add(
                "Enter your flight number to check the status reported by Schiphol.",
                airport,
                UNCERTAINTY,
            )
        _law_facts(ans, "cancelled")
    elif disruption is Disruption.DELAYED or "delayed" in topics:
        _law_facts(ans, "delayed")
    elif "rights" in topics:
        _law_facts(ans, "rights")
    if "reduced_mobility" in topics:
        _law_facts(ans, "reduced_mobility")


def _airport_facts(ans: Answer, topics: list[str]) -> None:
    """Adds airport services and lost-property guidance."""
    if "pharmacy" in topics:
        _service_facts(ans, "pharmacy")
    if "missing_checked_baggage" in topics:
        _guidance_facts(ans, "missing_checked_baggage")
    elif "lost_found" in topics:
        _guidance_facts(ans, "lost_found")


def _fallback(ans: Answer, intent: Intent, airport: Source) -> None:
    """Asks for a flight number, or says we have no verified answer."""
    if GATE_ROUTE in intent.topics and not intent.flight:
        ans.headline = "Which flight are you taking?"
        ans.add("Enter your flight number so I can look up your gate.", airport, ACTION)
    elif "boarding" in intent.topics and not intent.flight:
        ans.headline = "How can I help?"
        ans.add(
            "Enter the flight number from your boarding pass so I can look up boarding "
            "information.",
            airport,
            UNCERTAINTY,
        )
    else:
        ans.headline = "I don’t have verified information to answer that"
        ans.add(
            "Check the official Schiphol website or ask at an airport information desk.",
            airport,
            UNCERTAINTY,
        )


def _gate_place(gate: str) -> MapLink | None:
    """Returns the pier entrance, keeping the two D areas separate."""
    match = re.fullmatch(r"([BCDEFGHM])([1-9][0-9]?)", gate)
    if not match:
        return None
    pier = match[1]
    number = int(match[2])
    if pier == "M" and number not in _MAPPED_M_GATES:
        return None
    if pier == "D":
        if number in _LOW_D_GATES:
            pier = "D1-57"
        elif number in _HIGH_D_GATES:
            pier = "D59-87"
        else:
            return None
    return kb.destination(f"gate-{pier}")


def _zone_barrier(spot: dict, place: MapLink, name: str) -> tuple[str, Source] | None:
    """Returns access advice when a passenger cannot walk directly."""
    if spot["zone"] == place.zone:
        return None
    source = Source(id=place.url, title="Schiphol airport map", url=place.url)
    if place.zone == LANDSIDE:
        return (
            f"{name} is before security. Ask airport staff before leaving the secure area.",
            source,
        )
    if place.zone == INTERCONTINENTAL and not place.key.startswith("gate-"):
        _, access = kb.guidance("facilities-schiphol-baby-lounge-access-001")
        checks = (
            "Security and passport control come"
            if spot["zone"] == LANDSIDE
            else "Passport control comes"
        )
        return (
            f"{checks} first. {name} is in the area reserved for intercontinental travellers. "
            "Ask staff about services on this side.",
            access,
        )
    if spot["zone"] == LANDSIDE:
        checks = "security and passport control" if place.zone == INTERCONTINENTAL else "security"
        return f"Before heading to {name}, you must clear {checks}.", source
    if place.zone == "lounge-4":
        border = "Passport control comes first. " if spot["zone"] == INTERCONTINENTAL else ""
        return (
            f"{name} is served by Lounge 4. {border}Ask staff about access from here "
            "before leaving the secure area. We have not verified a walking route.",
            source,
        )
    return f"Passport control comes first. {name} is on the other side.", _PASSPORT_SOURCE


def _route_facts(
    ans: Answer,
    spot_id: str,
    spot: dict,
    place: MapLink,
    gate: str | None = None,
) -> None:
    """Puts access advice or a sourced walking route first."""
    name = f"Gate {gate}" if gate else place.name
    if barrier := _zone_barrier(spot, place, name):
        ans.add(*barrier, ACTION, first=True)
        ans.route_step_count = 1
        return
    steps = kb.verified_steps(spot_id, place.key)
    if steps:
        for text, source in reversed(steps):
            ans.add(text.format(gate=gate), source, ACTION, first=True)
        ans.route_step_count = len(steps)
        return

    map_source = Source(id=place.url, title="Schiphol airport map", url=place.url)
    ans.add(
        f"We have not verified the walking route from here to {name}.", map_source, UNCERTAINTY
    )
    if place.level is None or place.level == spot["level"]:
        floor = "stay on this level"
    else:
        direction = "up" if place.level > spot["level"] else "down"
        floor = f"go {direction} to level {place.level} ({kb.level_name(place.level)})"
    signs = f"follow the {place.sign} signs" if place.sign else "use the Schiphol map below"
    ans.add(f"To reach {name}: {floor} and {signs}.", map_source, ACTION, first=True)
    ans.route_step_count = 1


def _spot_facts(ans: Answer, spot_id: str | None, spot_age: int | None, gate: str | None) -> None:
    """Adds directions only while the QR spot is fresh."""
    where = kb.spot(spot_id)
    if not spot_id or not where:
        return
    here = Source(
        id="schiphol-map-spot", title="Schiphol airport map", url=kb.map_url(where["map"])
    )
    if spot_age is not None and spot_age > config.SPOT_FRESH_MINUTES:
        ans.add(
            f"You scanned the QR code at {where['name']} {spot_age} minutes ago. "
            "Scan the nearest QR code for directions from where you are now.",
            here,
            UNCERTAINTY,
        )
        return
    level = where["level"]
    ans.add(
        f"Your last QR scan was at {where['name']}, level {level} ({kb.level_name(level)}).", here
    )
    place = ans.map_links[0] if ans.map_links else None
    if gate:
        if pier := _gate_place(gate):
            ans.add_map_link(pier)
            _route_facts(ans, spot_id, where, pier, gate)
        else:
            ans.add(
                f"We cannot confirm the route to gate {gate}. Check the departure screens.",
                here,
                UNCERTAINTY,
                first=True,
            )
    if place:
        public_pharmacy = where["zone"] == LANDSIDE and "svc-pharmacy" in ans.sources
        if place.key == "first-aid" and public_pharmacy:
            place = kb.destination("pharmacy-landside") or place
            ans.map_links[0] = place
        _route_facts(ans, spot_id, where, place)


# ---------- entry point ----------


def compose(intent: Intent, spot_id: str | None = None, spot_age: int | None = None) -> Answer:
    """Builds the answer to a recognised question.

    Args:
        intent: What the passenger asks about.
        spot_id: The QR spot the passenger scanned, if any.
        spot_age: Minutes since that scan, if the browser knows.

    Returns:
        The answer. It is never empty: when nothing is known, it
        says what the chat can help with.
    """
    freshness = cache.freshness(intent.flight)  # Freshness of this flight's data.
    ans = Answer(data_mode=freshness["mode"])
    airport_info = kb.zones()["airport"]
    airport = Source(id="airport", title=airport_info["name"], url=airport_info["url"])

    if "manipulation" in intent.topics:
        ans.headline = "I can only give information"
        ans.add(
            "I cannot send money, make bookings or act on your behalf. For refunds or "
            "compensation, contact your airline directly.",
            airport,
        )
        return ans

    if LOCATION in intent.topics:
        _spot_facts(ans, spot_id, spot_age, gate=None)
        if ans.facts:
            ans.headline = "Airport location from your QR code"
        else:
            ans.headline = "No known QR location"
            ans.add(
                "Scan the nearest airport QR code to see your location on the map.",
                airport,
                UNCERTAINTY,
            )
        return ans

    for entry_id in intent.kb_entries:
        text, source = kb.guidance(entry_id)
        ans.add(text, source)
        _map_link(ans, entry_id)
    spot = kb.fresh_spot(spot_id, spot_age)
    airside = bool(spot and spot["zone"] != LANDSIDE)
    disruption, gate = (
        _flight_facts(ans, intent.flight, "boarding" in intent.topics, freshness, airside)
        if intent.flight
        else (None, None)
    )
    _disruption_facts(ans, intent, disruption, airport)
    _airport_facts(ans, intent.topics)
    if not ans.facts:
        _fallback(ans, intent, airport)
    ans.headline = ans.headline or "Here is what we know"
    _spot_facts(ans, spot_id, spot_age, gate)
    return ans
