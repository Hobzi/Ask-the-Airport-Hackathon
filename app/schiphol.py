"""Schiphol Public Flight API adapter + in-memory cache.

Passengers never hit the API directly: a background poller refreshes the cache
(limit: 100 requests/min on the public tier). Without credentials we load
data/flights_snapshot.json, which is synthetic and labelled as such.

TODO: verify field names against a live v4 response; normalize() is tolerant on purpose.
"""
import asyncio
import json
import re
from datetime import datetime, timezone

import httpx

from . import config

# CISS public flight statuses (developer.schiphol.nl -> Flight Statuses). Not an enum in the API spec.
DEPARTURE_STATUSES = {
    "SCH": "Flight scheduled", "DEL": "Delayed", "WIL": "Wait in lounge", "GTO": "Gate open",
    "BRD": "Boarding", "GCL": "Gate closing", "GTD": "Gate closed", "DEP": "Departed",
    "CNX": "Cancelled", "GCH": "Gate change", "TOM": "Tomorrow",
}
ARRIVAL_STATUSES = {
    "SCH": "Flight scheduled", "AIR": "Airborne", "EXP": "Expected landing",
    "FIR": "Flight in Dutch airspace", "LND": "Landed", "FIB": "First bag soon on belt",
    "ARR": "Arrived", "DIV": "Diverted", "CNX": "Cancelled", "TOM": "Tomorrow",
}
# Most important for the passenger first.
DEPARTURE_PRIORITY = ["CNX", "TOM", "GTD", "GCL", "BRD", "GTO", "GCH", "DEL", "WIL", "DEP", "SCH"]
ARRIVAL_PRIORITY = ["CNX", "DIV", "TOM", "ARR", "FIB", "LND", "EXP", "FIR", "AIR", "SCH"]

SOURCE_TITLE = "Schiphol Public Flight API"
SOURCE_URL = "https://developer.schiphol.nl/apis/flight-api/v4/flights"


def primary_status(codes: list[str], direction: str) -> tuple[str | None, list[str]]:
    """Return (most important known code, unknown codes)."""
    known = DEPARTURE_STATUSES if direction == "D" else ARRIVAL_STATUSES
    order = DEPARTURE_PRIORITY if direction == "D" else ARRIVAL_PRIORITY
    unknown = [c for c in codes if c not in known]
    for code in order:
        if code in codes:
            return code, unknown
    return None, unknown


def normalize_flight_no(raw: str) -> str:
    return re.sub(r"\s+", "", raw or "").upper()


def normalize(f: dict) -> dict:
    state = f.get("publicFlightState") or {}
    return {
        "flight": normalize_flight_no(f.get("flightName", "")),
        "direction": f.get("flightDirection", "D"),
        "statuses": state.get("flightStates", []) or [],
        "scheduled": f.get("scheduleDateTime"),
        "estimated": f.get("publicEstimatedOffBlockTime") or f.get("estimatedLandingTime"),
        "actual": f.get("actualOffBlockTime") or f.get("actualLandingTime"),
        "gate": f.get("gate"),
        "pier": f.get("pier"),
        "terminal": f.get("terminal"),
        "route": (f.get("route") or {}).get("destinations", []),
        "boarding_time": f.get("expectedTimeBoarding"),
        "belts": (f.get("baggageClaim") or {}).get("belts", []),
        "last_updated": f.get("lastUpdatedAt"),
    }


class FlightCache:
    def __init__(self) -> None:
        self.flights: dict[str, dict] = {}
        self.fetched_at: datetime | None = None
        self.mode = "none"  # live | snapshot | none
        self.last_error: str | None = None

    def load_snapshot(self) -> None:
        data = json.loads((config.DATA / "flights_snapshot.json").read_text(encoding="utf-8"))
        self.flights = {normalize_flight_no(f["flightName"]): normalize(f) for f in data["flights"]}
        self.fetched_at = datetime.fromisoformat(data["captured_at"])
        self.mode = "snapshot"

    def get(self, flight_no: str) -> dict | None:
        return self.flights.get(normalize_flight_no(flight_no))

    def freshness(self) -> dict:
        age = None
        if self.fetched_at:
            age = int((datetime.now(timezone.utc) - self.fetched_at).total_seconds())
        stale = self.mode == "live" and age is not None and age > config.STALE_AFTER_SECONDS
        return {
            "mode": "stale" if stale else self.mode,
            "fetched_at": self.fetched_at.isoformat() if self.fetched_at else None,
            "age_seconds": age,
            "last_error": self.last_error,
        }

    async def refresh(self, client: httpx.AsyncClient) -> None:
        headers = {"Accept": "application/json", "ResourceVersion": "v4"}
        if config.SCHIPHOL_API_TOKEN:
            headers["Authorization"] = f"Bearer {config.SCHIPHOL_API_TOKEN}"
        else:
            headers["app_id"] = config.SCHIPHOL_APP_ID
            headers["app_key"] = config.SCHIPHOL_APP_KEY
        flights: dict[str, dict] = {}
        page = 0
        while page < 30:  # safety cap, keeps us far below the rate limit
            r = await client.get(f"{config.SCHIPHOL_BASE_URL}/flights", headers=headers,
                                 params={"page": page, "includedelays": "false", "sort": "+scheduleTime"})
            if r.status_code == 429:
                await asyncio.sleep(float(r.headers.get("Retry-After", "5")))
                continue
            if r.status_code == 204:
                break
            r.raise_for_status()
            batch = r.json().get("flights", [])
            if not batch:
                break
            for f in batch:
                n = normalize(f)
                flights[n["flight"]] = n
            page += 1
        if flights:
            self.flights = flights
            self.fetched_at = datetime.now(timezone.utc)
            self.mode = "live"
            self.last_error = None

    async def poll_forever(self) -> None:
        backoff = 1
        async with httpx.AsyncClient(timeout=20) as client:
            while True:
                try:
                    await self.refresh(client)
                    backoff = 1
                    await asyncio.sleep(config.SCHIPHOL_POLL_SECONDS)
                except Exception as e:  # keep serving the old cache; freshness badge shows staleness
                    self.last_error = f"{type(e).__name__}: {e}"
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, 32)


cache = FlightCache()
