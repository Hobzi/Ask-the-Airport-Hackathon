"""Schiphol Public Flight API v4 client with a per-flight cache.

How it works:
- The client id and secret are exchanged for a 30-minute OAuth token. The
  token is cached and renewed 60 s before it expires, or once after a 401.
- A passenger asks about a flight, so cache.ensure(number) runs: fresh data
  in the cache is used as is, otherwise one request
  `GET /flights?flightName=...` fills the cache.
- How long data stays fresh depends on how close the flight is
  (see ttl_seconds()).
- Without credentials the app serves data/flights_snapshot.json, which is
  synthetic and labelled as such in the UI.
"""

import asyncio
import json
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from app import config

# CISS public flight statuses (developer.schiphol.nl, Flight Statuses).
# The API spec does not define them as an enum.
DEPARTURE_STATUSES = {
    "SCH": "Flight scheduled",
    "DEL": "Delayed",
    "WIL": "Wait in lounge",
    "GTO": "Gate open",
    "BRD": "Boarding",
    "GCL": "Gate closing",
    "GTD": "Gate closed",
    "DEP": "Departed",
    "CNX": "Cancelled",
    "GCH": "Gate change",
    "TOM": "Tomorrow",
}
ARRIVAL_STATUSES = {
    "SCH": "Flight scheduled",
    "AIR": "Airborne",
    "EXP": "Expected landing",
    "FIR": "Flight in Dutch airspace",
    "LND": "Landed",
    "FIB": "First bag soon on belt",
    "ARR": "Arrived",
    "DIV": "Diverted",
    "CNX": "Cancelled",
    "TOM": "Tomorrow",
}
# Most important for the passenger first.
DEPARTURE_PRIORITY = ["CNX", "TOM", "GTD", "GCL", "BRD", "GTO", "GCH", "DEL", "WIL", "DEP", "SCH"]
ARRIVAL_PRIORITY = ["CNX", "DIV", "TOM", "ARR", "FIB", "LND", "EXP", "FIR", "AIR", "SCH"]
FINAL_STATUSES = frozenset({"CNX", "DEP", "ARR", "DIV"})  # Nothing will change any more.
SCHENGEN_AREAS = {"S": "schengen", "E": "eu_non_schengen", "N": "non_eu"}

SOURCE_TITLE = "Schiphol Public Flight API"
SOURCE_URL = "https://developer.schiphol.nl/"

NOT_FOUND_TTL = 120  # Seconds before asking the API again about an unknown number.
FINAL_TTL = 6 * 3600
UNKNOWN_TIME_TTL = 120
MIN_FLIGHT_NAME = 5  # The API rejects shorter flightName values with HTTP 400.
TOKEN_RENEW_MARGIN = 60
MAX_ATTEMPTS = 4
MAX_RETRY_AFTER = 10


@dataclass(frozen=True)
class CheckIn:
    """Check-in desks allocated to a flight.

    Attributes:
        rows: Check-in rows, e.g. ("2", "3").
        desk_from: Lowest desk number, if known.
        desk_to: Highest desk number, if known.
        opens: When check-in opens, if known.
        closes: When check-in closes, if known.
    """

    rows: tuple[str, ...]
    desk_from: int | None = None
    desk_to: int | None = None
    opens: datetime | None = None
    closes: datetime | None = None


@dataclass(frozen=True)
class Flight:
    """One flight record, normalised from the Schiphol API.

    Attributes:
        flight: Flight number of this record, e.g. "KL1234".
        main_flight: Number of the operating flight (differs for codeshares).
        codeshares: Other numbers the same flight is sold under.
        direction: "D" for departures, "A" for arrivals.
        statuses: CISS status codes, possibly several at once.
        scheduled: Scheduled departure or arrival time.
        estimated: Expected departure or landing time, if published.
        actual: Actual off-block or landing time, if any.
        gate: Gate, if assigned.
        pier: Pier, if assigned.
        terminal: Terminal number, if known.
        route: IATA codes of the destinations (departures) or origins.
        schengen: "schengen", "eu_non_schengen", "non_eu" or None.
        visa: Whether the airport marks the destination as needing a visa.
        boarding_time: Expected start of boarding.
        gate_open: Expected time the gate opens.
        gate_closing: Expected time the gate closes.
        checkin: Check-in desk allocation, if any.
        security_filter: Expected security filter, e.g. "VF3".
        belts: Baggage belts for arrivals.
        last_updated: When Schiphol last updated the record.
    """

    flight: str
    main_flight: str
    codeshares: tuple[str, ...] = ()
    direction: str = "D"
    statuses: tuple[str, ...] = ()
    scheduled: datetime | None = None
    estimated: datetime | None = None
    actual: datetime | None = None
    gate: str | None = None
    pier: str | None = None
    terminal: int | None = None
    route: tuple[str, ...] = ()
    schengen: str | None = None
    visa: bool | None = None
    boarding_time: datetime | None = None
    gate_open: datetime | None = None
    gate_closing: datetime | None = None
    checkin: CheckIn | None = None
    security_filter: str | None = None
    belts: tuple[str, ...] = ()
    last_updated: datetime | None = None

    @property
    def is_departure(self) -> bool:
        """Whether this record is a departure."""
        return self.direction == "D"

    @property
    def delay_minutes(self) -> int | None:
        """Minutes between scheduled and expected time, if both are known."""
        if self.scheduled and self.estimated:
            return int((self.estimated - self.scheduled).total_seconds() // 60)
        return None


def ordered_statuses(codes: list[str], direction: str) -> tuple[list[str], list[str]]:
    """Sorts status codes by importance for the passenger.

    Args:
        codes: Status codes as reported by the API.
        direction: "D" for departures, "A" for arrivals.

    Returns:
        A tuple (known, unknown): known codes ordered by importance, and
        codes the API returned that are not in the published list.
    """
    known = DEPARTURE_STATUSES if direction == "D" else ARRIVAL_STATUSES
    order = DEPARTURE_PRIORITY if direction == "D" else ARRIVAL_PRIORITY
    return [c for c in order if c in codes], [c for c in codes if c not in known]


def primary_status(codes: list[str], direction: str) -> tuple[str | None, list[str]]:
    """Returns the most important known status code and the unknown codes."""
    ordered, unknown = ordered_statuses(codes, direction)
    return (ordered[0] if ordered else None), unknown


def normalize_flight_no(raw: str | None) -> str:
    """Returns a flight number without spaces, in upper case."""
    return re.sub(r"\s+", "", raw or "").upper()


def parse_time(value: str | None) -> datetime | None:
    """Parses an ISO 8601 time from the API; returns None if absent or invalid."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _nested_list(record: dict, key: str) -> list:
    """Returns record[key][key], the API's way of wrapping lists."""
    return (record.get(key) or {}).get(key) or []


def _checkin(record: dict) -> CheckIn | None:
    """Summarises checkinAllocations: rows, desk range and opening hours."""
    rows: list[str] = []
    desks: list[int] = []
    starts: list[datetime] = []
    ends: list[datetime] = []
    for allocation in _nested_list(record, "checkinAllocations"):
        for row in _nested_list(allocation, "rows"):
            rows.append(str(row.get("position")))
            desks += [d["position"] for d in _nested_list(row, "desks") if "position" in d]
        if start := parse_time(allocation.get("startTime")):
            starts.append(start)
        if end := parse_time(allocation.get("endTime")):
            ends.append(end)
    if not rows:
        return None
    return CheckIn(
        rows=tuple(dict.fromkeys(rows)),
        desk_from=min(desks, default=None),
        desk_to=max(desks, default=None),
        opens=min(starts, default=None),
        closes=max(ends, default=None),
    )


def normalize(record: dict) -> Flight:
    """Converts one flight record of the API (or the snapshot) to a Flight."""
    state = record.get("publicFlightState") or {}
    route = record.get("route") or {}
    departure = record.get("flightDirection", "D") == "D"
    number = normalize_flight_no(record.get("flightName"))
    estimated_key = "publicEstimatedOffBlockTime" if departure else "estimatedLandingTime"
    actual_key = "actualOffBlockTime" if departure else "actualLandingTime"
    return Flight(
        flight=number,
        main_flight=normalize_flight_no(record.get("mainFlight")) or number,
        codeshares=tuple(map(normalize_flight_no, _nested_list(record, "codeshares"))),
        direction="D" if departure else "A",
        statuses=tuple(state.get("flightStates") or ()),
        scheduled=parse_time(record.get("scheduleDateTime")),
        estimated=parse_time(record.get(estimated_key)),
        actual=parse_time(record.get(actual_key)),
        gate=record.get("gate"),
        pier=record.get("pier"),
        terminal=record.get("terminal"),
        route=tuple(route.get("destinations") or ()),
        schengen=SCHENGEN_AREAS.get(route.get("eu")),
        visa=route.get("visa"),
        boarding_time=parse_time(record.get("expectedTimeBoarding")),
        gate_open=parse_time(record.get("expectedTimeGateOpen")),
        gate_closing=parse_time(record.get("expectedTimeGateClosing")),
        checkin=_checkin(record),
        security_filter=record.get("expectedSecurityFilter"),
        belts=tuple((record.get("baggageClaim") or {}).get("belts") or ()),
        last_updated=parse_time(record.get("lastUpdatedAt")),
    )


def ttl_seconds(flight: Flight | None, now: datetime) -> int:
    """Returns how long cached data for a flight stays fresh, in seconds.

    The bands are documented in docs/flight-api-branch.md: more than 3 h
    to departure 10 min, 1 to 3 h 2 min, less than 1 h 30 s, final
    statuses 6 h, unknown numbers 2 min.
    """
    if flight is None:
        return NOT_FOUND_TTL
    if FINAL_STATUSES.intersection(flight.statuses):
        return FINAL_TTL
    when = flight.estimated or flight.scheduled
    if when is None:
        return UNKNOWN_TIME_TTL
    hours = (when - now).total_seconds() / 3600
    if hours > 3:  # noqa: PLR2004 - see the bands in the docstring.
        return 600
    if hours > 1:
        return 120
    return 30


class ApiError(Exception):
    """The Schiphol API returned an error or no answer.

    Attributes:
        status: HTTP status code, if the API answered.
    """

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class TokenProvider:
    """OAuth2 client-credentials token, cached and renewed before it expires."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.token: str | None = None
        self.expires_at = 0.0
        self._lock = asyncio.Lock()

    async def get(self) -> str:
        """Returns a valid access token, requesting a new one when needed.

        Raises:
            ApiError: The token endpoint refused the credentials.
        """
        async with self._lock:
            if self.token and time.monotonic() < self.expires_at - TOKEN_RENEW_MARGIN:
                return self.token
            response = await self.client.post(
                config.SCHIPHOL_TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": config.SCHIPHOL_CLIENT_ID,
                    "client_secret": config.SCHIPHOL_CLIENT_SECRET,
                    "audience": config.SCHIPHOL_AUDIENCE,
                },
            )
            if response.status_code != httpx.codes.OK:
                raise ApiError("Token endpoint refused the request", response.status_code)
            body = response.json()
            self.token = body["access_token"]
            self.expires_at = time.monotonic() + float(body.get("expires_in", 1800))
            return self.token

    def invalidate(self) -> None:
        """Forgets the token so the next get() requests a new one."""
        self.token = None


@dataclass
class _Entry:
    """A cached API answer for one flight number."""

    flight: Flight | None  # None: the API does not know this number.
    fetched_at: datetime
    fresh_until: float  # time.monotonic()


class FlightCache:
    """Flight data for the chat: live from the API, or a synthetic snapshot.

    Attributes:
        mode: "live", "snapshot" or "none".
        last_error: Last API or network error, None after a success.
        api_calls: Number of requests sent to /flights (for /api/status).
    """

    def __init__(self) -> None:
        self.mode = "none"
        self.last_error: str | None = None
        self.api_calls = 0
        self._entries: dict[str, _Entry] = {}
        self._snapshot: dict[str, list[Flight]] = {}
        self._snapshot_at: datetime | None = None
        self._client: httpx.AsyncClient | None = None
        self._tokens: TokenProvider | None = None

    # ---------- lifecycle ----------

    def start(self, client: httpx.AsyncClient | None = None) -> None:
        """Switches to live mode. Tests pass a client with a fake transport."""
        self._client = client or httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))
        self._tokens = TokenProvider(self._client)
        self.mode = "live"

    async def close(self) -> None:
        """Closes the HTTP client, if any."""
        if self._client:
            await self._client.aclose()

    def load_snapshot(self) -> None:
        """Switches to snapshot mode with the synthetic demo flights."""
        path = config.DATA / "flights_snapshot.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self._snapshot = {}
        for flight in map(normalize, data["flights"]):
            for number in {flight.flight, *flight.codeshares}:
                self._snapshot.setdefault(number, []).append(flight)
        self._snapshot_at = datetime.fromisoformat(data["captured_at"])
        self.mode = "snapshot"

    # ---------- reading ----------

    def get(self, flight_no: str) -> Flight | None:
        """Returns the cached flight, without calling the API."""
        number = normalize_flight_no(flight_no)
        if self.mode == "snapshot":
            flights = self._snapshot.get(number)
            return _closest(flights, datetime.now(UTC)) if flights else None
        entry = self._entries.get(number)
        return entry.flight if entry else None

    def exists(self, flight_no: str) -> bool:
        """Whether the flight is in the cache or snapshot."""
        return self.get(flight_no) is not None

    def freshness(self, flight_no: str | None = None) -> dict:
        """Describes how fresh the data is, overall or for one flight.

        Returns:
            A dict with "mode", "fetched_at" (ISO or None), "age_seconds"
            and "last_error". "mode" is "stale" for live data older than
            config.STALE_AFTER_SECONDS.
        """
        if self.mode == "snapshot":
            fetched = self._snapshot_at
        else:
            entry = self._entries.get(normalize_flight_no(flight_no)) if flight_no else None
            fetched = entry.fetched_at if entry else None
        age = int((datetime.now(UTC) - fetched).total_seconds()) if fetched else None
        stale = self.mode == "live" and age is not None and age > config.STALE_AFTER_SECONDS
        return {
            "mode": "stale" if stale else self.mode,
            "fetched_at": fetched.isoformat() if fetched else None,
            "age_seconds": age,
            "last_error": self.last_error,
        }

    # ---------- fetching ----------

    async def ensure(self, flight_no: str) -> Flight | None:
        """Makes sure the cache has fresh data for a flight.

        Sends at most one API request. On network trouble the old data is
        kept (the freshness badge shows its age) and last_error is set.

        Returns:
            The flight, or None if the API does not know the number.
        """
        number = normalize_flight_no(flight_no)
        if self.mode != "live":
            return self.get(number)
        entry = self._entries.get(number)
        if entry and time.monotonic() < entry.fresh_until:
            return entry.flight
        if len(number) < MIN_FLIGHT_NAME:
            return None
        try:
            flights = await self._request({"flightName": number})
        except ApiError as error:
            if error.status not in {httpx.codes.BAD_REQUEST, httpx.codes.NOT_FOUND}:
                self.last_error = f"ApiError: {error}"
                return entry.flight if entry else None
            flights = []  # The API says "no such flight": not an outage.
        except (httpx.HTTPError, ValueError, KeyError) as error:
            # Network trouble or a malformed answer: keep serving the old data.
            self.last_error = f"{type(error).__name__}: {error}"
            return entry.flight if entry else None
        self.last_error = None
        now = datetime.now(UTC)
        flight = _closest(flights, now) if flights else None
        cached = _Entry(flight, now, time.monotonic() + ttl_seconds(flight, now))
        numbers = {number} | ({flight.flight, *flight.codeshares} if flight else set())
        for key in numbers:
            self._entries[key] = cached
        return flight

    async def _request(self, params: dict[str, str]) -> list[Flight]:
        """Sends GET /flights with retries.

        Retries 429, 5xx and timeouts with backoff, refreshes the token
        once after a 401, and does not retry other 4xx answers.

        Raises:
            ApiError: The API refused the request or never answered.
            RuntimeError: start() was not called.
        """
        if self._client is None or self._tokens is None:
            raise RuntimeError("FlightCache.start() must be called before requesting flights")
        refreshed = False
        for attempt in range(MAX_ATTEMPTS):
            try:
                token = await self._tokens.get()
                self.api_calls += 1
                response = await self._client.get(
                    config.SCHIPHOL_API_URL + "/flights",
                    params=params,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                )
            except httpx.TimeoutException:
                await asyncio.sleep(0.5 * 2**attempt)
                continue
            status = response.status_code
            if status == httpx.codes.OK:
                return [normalize(record) for record in response.json().get("flights", [])]
            if status == httpx.codes.NO_CONTENT:
                return []
            if status == httpx.codes.UNAUTHORIZED and not refreshed:
                self._tokens.invalidate()
                refreshed = True
                continue
            if status == httpx.codes.TOO_MANY_REQUESTS:
                retry_after = float(response.headers.get("Retry-After", "1"))
                await asyncio.sleep(min(retry_after, MAX_RETRY_AFTER))
                continue
            if status >= httpx.codes.INTERNAL_SERVER_ERROR:
                await asyncio.sleep(0.5 * 2**attempt)
                continue
            raise ApiError(f"Schiphol API answered HTTP {status}", status)
        raise ApiError("Schiphol API did not answer after retries")


def _closest(flights: list[Flight], now: datetime) -> Flight:
    """Picks the record closest to now (a number can fly on several days)."""
    return min(flights, key=lambda flight: abs((flight.scheduled or now) - now))


# The app shares one cache: flight data is the same for every passenger, and
# FastAPI handlers reach it through this module.
cache = FlightCache()
