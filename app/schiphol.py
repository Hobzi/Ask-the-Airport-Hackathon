"""Schiphol Public Flight API v4: OAuth token, per-flight cache with smart expiry, safe retries.

How it works:
- Credentials (client id + secret) are exchanged for a 30-minute bearer token; the token is cached
  and renewed 60 s before it expires, or once after a 401.
- A passenger asks about a flight -> cache.ensure(number): fresh data in the cache is used as is,
  otherwise ONE request `GET /flights?flightName=...` fills the cache.
- How long data stays fresh depends on how close the flight is (see ttl_seconds()).
- Without credentials we serve data/flights_snapshot.json (synthetic, labelled in the UI).
"""

import asyncio
import json
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from app import config

# CISS public flight statuses (developer.schiphol.nl -> Flight Statuses). Not an enum in the API spec.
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
FINAL_STATUSES = {"CNX", "DEP", "ARR", "DIV"}  # nothing will change any more

SOURCE_TITLE = "Schiphol Public Flight API"
SOURCE_URL = "https://developer.schiphol.nl/"
NOT_FOUND_TTL = 120  # seconds before we ask the API again about an unknown flight number


def ordered_statuses(codes: list[str], direction: str) -> tuple[list[str], list[str]]:
    """Known codes sorted by importance, plus unknown codes (the API does not define an enum)."""
    known = DEPARTURE_STATUSES if direction == "D" else ARRIVAL_STATUSES
    order = DEPARTURE_PRIORITY if direction == "D" else ARRIVAL_PRIORITY
    return [c for c in order if c in codes], [c for c in codes if c not in known]


def primary_status(codes: list[str], direction: str) -> tuple[str | None, list[str]]:
    ordered, unknown = ordered_statuses(codes, direction)
    return (ordered[0] if ordered else None), unknown


def normalize_flight_no(raw: str) -> str:
    return re.sub(r"\s+", "", raw or "").upper()


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _checkin(f: dict) -> dict | None:
    """Summarize checkinAllocations: rows, desk range and opening hours."""
    allocs = (f.get("checkinAllocations") or {}).get("checkinAllocations") or []
    rows, desks, starts, ends = [], [], [], []
    for a in allocs:
        for row in (a.get("rows") or {}).get("rows") or []:
            rows.append(str(row.get("position")))
            desks += [
                d.get("position")
                for d in (row.get("desks") or {}).get("desks") or []
                if d.get("position") is not None
            ]
        starts.append(parse_time(a.get("startTime")))
        ends.append(parse_time(a.get("endTime")))
    if not rows:
        return None
    starts, ends = [s for s in starts if s], [e for e in ends if e]
    return {
        "rows": list(dict.fromkeys(rows)),
        "desk_from": min(desks) if desks else None,
        "desk_to": max(desks) if desks else None,
        "opens": min(starts) if starts else None,
        "closes": max(ends) if ends else None,
    }


def normalize(f: dict) -> dict:
    state = f.get("publicFlightState") or {}
    route = f.get("route") or {}
    direction = f.get("flightDirection", "D")
    dep = direction == "D"
    return {
        "flight": normalize_flight_no(f.get("flightName", "")),
        "main_flight": normalize_flight_no(f.get("mainFlight") or f.get("flightName", "")),
        "codeshares": [
            normalize_flight_no(c) for c in ((f.get("codeshares") or {}).get("codeshares") or [])
        ],
        "direction": direction,
        "statuses": state.get("flightStates") or [],
        "scheduled": parse_time(f.get("scheduleDateTime")),
        "estimated": parse_time(
            f.get("publicEstimatedOffBlockTime") if dep else f.get("estimatedLandingTime")
        ),
        "actual": parse_time(f.get("actualOffBlockTime") if dep else f.get("actualLandingTime")),
        "gate": f.get("gate"),
        "pier": f.get("pier"),
        "terminal": f.get("terminal"),
        "route": route.get("destinations") or [],
        "schengen": {"S": "schengen", "E": "eu_non_schengen", "N": "non_eu"}.get(route.get("eu")),
        "visa": route.get("visa"),
        "boarding_time": parse_time(f.get("expectedTimeBoarding")),
        "gate_open": parse_time(f.get("expectedTimeGateOpen")),
        "gate_closing": parse_time(f.get("expectedTimeGateClosing")),
        "checkin": _checkin(f),
        "security_filter": f.get("expectedSecurityFilter"),
        "belts": (f.get("baggageClaim") or {}).get("belts") or [],
        "last_updated": parse_time(f.get("lastUpdatedAt")),
    }


def ttl_seconds(f: dict | None, now: datetime) -> int:
    """How long cached data for this flight stays fresh."""
    if f is None:
        return NOT_FOUND_TTL
    if FINAL_STATUSES & set(f["statuses"]):
        return 6 * 3600
    t = f["estimated"] or f["scheduled"]
    if t is None:
        return 120
    hours = (t - now).total_seconds() / 3600
    if hours > 3:
        return 600
    if hours > 1:
        return 120
    return 30


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


MIN_FLIGHT_NAME = 5  # the API rejects shorter flightName values with HTTP 400 ("KL123" is the shortest real form)


class TokenProvider:
    """OAuth2 client credentials. Cached; renewed 60 s before expiry or after a 401."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.token: str | None = None
        self.expires_at = 0.0
        self._lock = asyncio.Lock()

    async def get(self) -> str:
        async with self._lock:
            if self.token and time.monotonic() < self.expires_at - 60:
                return self.token
            r = await self.client.post(
                config.SCHIPHOL_TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": config.SCHIPHOL_CLIENT_ID,
                    "client_secret": config.SCHIPHOL_CLIENT_SECRET,
                    "audience": config.SCHIPHOL_AUDIENCE,
                },
            )
            if r.status_code != 200:
                raise ApiError(f"token endpoint answered HTTP {r.status_code}")
            body = r.json()
            self.token = body["access_token"]
            self.expires_at = time.monotonic() + float(body.get("expires_in", 1800))
            return self.token

    def invalidate(self) -> None:
        self.token = None


@dataclass
class Entry:
    flight: dict | None  # None = the API does not know this number (cached too, briefly)
    fetched_at: datetime
    fresh_until: float  # time.monotonic()


class FlightCache:
    def __init__(self) -> None:
        self.entries: dict[str, Entry] = {}
        self.snapshot: dict[str, list[dict]] = {}
        self.mode = "none"  # live | snapshot | none
        self.last_error: str | None = None
        self.client: httpx.AsyncClient | None = None
        self.tokens: TokenProvider | None = None
        self.api_calls = 0  # for tests and the status endpoint

    # ---------- lifecycle ----------
    def start(self, client: httpx.AsyncClient | None = None) -> None:
        self.client = client or httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0))
        self.tokens = TokenProvider(self.client)
        self.mode = "live"

    async def close(self) -> None:
        if self.client:
            await self.client.aclose()

    def load_snapshot(self) -> None:
        data = json.loads((config.DATA / "flights_snapshot.json").read_text(encoding="utf-8"))
        flights = [normalize(f) for f in data["flights"]]
        fetched = datetime.fromisoformat(data["captured_at"])
        self.snapshot = {}
        for f in flights:
            for no in {f["flight"], *f["codeshares"]}:
                self.snapshot.setdefault(no, []).append(f)
        self.snapshot_at = fetched
        self.mode = "snapshot"

    # ---------- reading ----------
    @staticmethod
    def _closest(items: list[dict], now: datetime) -> dict:
        """A number can fly on several days or in both directions: take the one closest to now."""
        return min(items, key=lambda f: abs((f["scheduled"] or now) - now))

    def get(self, flight_no: str) -> dict | None:
        no = normalize_flight_no(flight_no)
        if self.mode == "snapshot":
            items = self.snapshot.get(no)
            return self._closest(items, datetime.now(UTC)) if items else None
        e = self.entries.get(no)
        return e.flight if e else None

    def exists(self, flight_no: str) -> bool:
        return self.get(flight_no) is not None

    def freshness(self, flight_no: str | None = None) -> dict:
        if self.mode == "snapshot":
            fetched = self.snapshot_at
        else:
            e = self.entries.get(normalize_flight_no(flight_no)) if flight_no else None
            fetched = e.fetched_at if e else None
        age = int((datetime.now(UTC) - fetched).total_seconds()) if fetched else None
        stale = self.mode == "live" and age is not None and age > config.STALE_AFTER_SECONDS
        return {
            "mode": "stale" if stale else self.mode,
            "fetched_at": fetched.isoformat() if fetched else None,
            "age_seconds": age,
            "last_error": self.last_error,
        }

    # ---------- fetching ----------
    async def ensure(self, flight_no: str) -> dict | None:
        """Make sure the cache has fresh data for this flight; at most one API request."""
        no = normalize_flight_no(flight_no)
        if self.mode != "live":
            return self.get(no)
        e = self.entries.get(no)
        if e and time.monotonic() < e.fresh_until:
            return e.flight
        if len(no) < MIN_FLIGHT_NAME:  # cannot be a flight number the API knows; no request needed
            return None
        try:
            items = await self._request({"flightName": no})
        except ApiError as ex:
            if ex.status in (400, 404):  # the API says "no such flight": not an outage
                items = []
            else:
                self.last_error = f"{type(ex).__name__}: {ex}"
                return e.flight if e else None
        except (
            Exception
        ) as ex:  # network trouble: keep the old data; the freshness badge shows its age
            self.last_error = f"{type(ex).__name__}: {ex}"
            return e.flight if e else None
        self.last_error = None
        now = datetime.now(UTC)
        flight = self._closest(items, now) if items else None
        fresh = time.monotonic() + ttl_seconds(flight, now)
        for key in {no} | ({flight["flight"], *flight["codeshares"]} if flight else set()):
            self.entries[key] = Entry(flight, now, fresh)
        return flight

    async def _request(self, params: dict) -> list[dict]:
        """GET /flights with retries: 429/5xx/timeouts with backoff, one token refresh on 401,
        no retry on other 4xx.
        """
        assert self.client and self.tokens
        refreshed = False
        for attempt in range(4):
            try:
                token = await self.tokens.get()
                self.api_calls += 1
                r = await self.client.get(
                    config.SCHIPHOL_API_URL + "/flights",
                    params=params,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                )
            except httpx.TimeoutException:
                await asyncio.sleep(0.5 * 2**attempt)
                continue
            if r.status_code == 200:
                return [normalize(f) for f in r.json().get("flights", [])]
            if r.status_code == 204:
                return []
            if r.status_code == 401 and not refreshed:
                self.tokens.invalidate()
                refreshed = True
                continue
            if r.status_code == 429:
                await asyncio.sleep(min(float(r.headers.get("Retry-After", "1")), 10))
                continue
            if r.status_code >= 500:
                await asyncio.sleep(0.5 * 2**attempt)
                continue
            raise ApiError(f"Schiphol API answered HTTP {r.status_code}", r.status_code)
        raise ApiError("Schiphol API did not answer after retries")


cache = FlightCache()
