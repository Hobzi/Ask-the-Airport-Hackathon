"""Schiphol client tests without network: HTTP is faked with httpx.MockTransport,
flight data comes from a real (trimmed) v4 response in tests/fixtures/."""

import asyncio
import copy
import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from app import answer, schiphol
from app.schiphol import FlightCache, normalize, ttl_seconds

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "schiphol_flights.json").read_text(encoding="utf-8")
)["flights"]


class FakeSchiphol:
    """Token endpoint + /flights. `script` = status codes to answer first, before behaving normally."""

    def __init__(self, flights=None, script=None):
        self.flights = flights if flights is not None else FIXTURE
        self.script = list(script or [])
        self.token_calls = 0
        self.flight_calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth/token"):
            self.token_calls += 1
            return httpx.Response(
                200,
                json={
                    "access_token": f"tok{self.token_calls}",
                    "token_type": "Bearer",
                    "expires_in": 1800,
                },
            )
        self.flight_calls += 1
        if self.script:
            return httpx.Response(self.script.pop(0), text="scripted")
        name = request.url.params.get("flightName")
        return httpx.Response(
            200, json={"flights": [f for f in self.flights if f["flightName"] == name]}
        )


def live_cache(fake: FakeSchiphol) -> FlightCache:
    c = FlightCache()
    c.start(httpx.AsyncClient(transport=httpx.MockTransport(fake.handler)))
    return c


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    async def instant(_):
        return None

    monkeypatch.setattr(schiphol.asyncio, "sleep", instant)


def ensure_all(fake: FakeSchiphol, *numbers: str) -> FlightCache:
    async def go():
        c = live_cache(fake)
        for n in numbers:
            await c.ensure(n)
        await c.close()
        return c

    return asyncio.run(go())


# ---------- parsing the real response ----------


def test_normalize_real_response():
    f = normalize(next(x for x in FIXTURE if x["flightName"] == "HV6491"))
    assert f["schengen"] == "non_eu" and f["visa"] is False
    assert f["codeshares"] == ["KL2520"]
    assert f["security_filter"] == "VF3"
    assert f["checkin"]["rows"] and f["checkin"]["desk_from"] is not None
    assert f["scheduled"].tzinfo is not None


def test_codeshare_record_points_to_operating_flight():
    f = normalize(next(x for x in FIXTURE if x["flightName"] == "KL2520"))
    assert f["main_flight"] == "HV6491"


# ---------- cache expiry ----------


def test_ttl_depends_on_time_to_departure():
    now = datetime.now(UTC)
    base = normalize(FIXTURE[0]) | {"statuses": ["SCH"], "estimated": None}
    assert ttl_seconds(base | {"scheduled": now + timedelta(hours=5)}, now) == 600
    assert ttl_seconds(base | {"scheduled": now + timedelta(hours=2)}, now) == 120
    assert ttl_seconds(base | {"scheduled": now + timedelta(minutes=30)}, now) == 30
    assert ttl_seconds(base | {"statuses": ["DEP"]}, now) == 6 * 3600
    assert ttl_seconds(None, now) == schiphol.NOT_FOUND_TTL


# ---------- fetching ----------


def test_second_question_uses_cache_not_api():
    fake = FakeSchiphol()
    c = ensure_all(fake, "HV6491", "hv 6491")
    assert fake.flight_calls == 1 and fake.token_calls == 1
    assert c.get("HV6491")["flight"] == "HV6491"


def test_token_is_reused_for_different_flights():
    fake = FakeSchiphol()
    ensure_all(fake, "HV6491", "HV6333")
    assert fake.flight_calls == 2 and fake.token_calls == 1


def test_expired_token_is_refreshed_once_on_401():
    fake = FakeSchiphol(script=[401])
    c = ensure_all(fake, "HV6491")
    assert c.get("HV6491") is not None and fake.token_calls == 2


def test_server_error_and_rate_limit_are_retried():
    fake = FakeSchiphol(script=[503, 429])
    c = ensure_all(fake, "HV6491")
    assert c.get("HV6491") is not None and fake.flight_calls == 3


def test_auth_error_is_not_retried_and_reported():
    fake = FakeSchiphol(script=[403])
    c = ensure_all(fake, "HV6491")
    assert c.get("HV6491") is None and fake.flight_calls == 1
    assert "403" in c.last_error


def test_invalid_flight_name_means_not_found_not_outage():
    fake = FakeSchiphol(script=[400])
    c = ensure_all(fake, "AB12345")
    assert c.get("AB12345") is None and fake.flight_calls == 1
    assert c.last_error is None


def test_too_short_number_is_not_sent_to_the_api():
    fake = FakeSchiphol()
    ensure_all(fake, "E18")
    assert fake.flight_calls == 0


def test_unknown_flight_is_cached_briefly():
    fake = FakeSchiphol()
    ensure_all(fake, "ZZ9999", "ZZ9999")
    assert fake.flight_calls == 1


# ---------- answer with live data ----------


def test_answer_shows_where_to_go_and_until_when(monkeypatch):
    soon = datetime.now(timezone(timedelta(hours=1))) + timedelta(hours=2)
    raw = copy.deepcopy(next(x for x in FIXTURE if x["flightName"] == "HV6491"))
    raw["publicFlightState"] = {"flightStates": ["SCH"]}
    raw["scheduleDateTime"] = soon.isoformat()
    raw["expectedTimeBoarding"] = (soon - timedelta(minutes=40)).isoformat()
    c = ensure_all(FakeSchiphol(flights=[raw]), "HV6491")
    monkeypatch.setattr(answer, "cache", c)

    ans = answer.compose({"topics": ["flight_status"], "flight": "HV6491"})
    text = " | ".join(f.text for f in ans.facts)
    assert "Check-in: row" in text
    assert "Expected security filter: VF3" in text
    assert "non-Schengen" in text
    assert "boarding" in text
    assert all(f.source_id in ans.sources for f in ans.facts)
