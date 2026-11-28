"""Schiphol client tests without network.

HTTP is faked with httpx.MockTransport; flight data comes from a real,
trimmed v4 response in tests/fixtures/.
"""

import asyncio
import copy
import dataclasses
import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from app import answer, schiphol
from app.models import Intent
from app.schiphol import FlightCache, normalize, ttl_seconds

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "schiphol_flights.json").read_text(encoding="utf-8")
)["flights"]


def fixture_flight(name):
    return next(record for record in FIXTURE if record["flightName"] == name)


class FakeSchiphol:
    """Fake token endpoint and /flights, answering `script` first."""

    def __init__(self, flights=None, script=None, token_status=200):
        self.flights = flights if flights is not None else FIXTURE
        self.script = list(script or [])
        self.token_calls = 0
        self.token_status = token_status
        self.flight_calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth/token"):
            self.token_calls += 1
            token = {"access_token": f"tok{self.token_calls}", "token_type": "Bearer"}
            return httpx.Response(self.token_status, json={**token, "expires_in": 1800})
        self.flight_calls += 1
        if self.script:
            reply = self.script.pop(0)
            if isinstance(reply, httpx.TimeoutException):
                raise reply
            if isinstance(reply, httpx.Response):
                return reply
            return httpx.Response(reply, text="scripted")
        name = request.url.params.get("flightName")
        flights = [record for record in self.flights if record["flightName"] == name]
        return httpx.Response(200, json={"flights": flights})


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    delays = []

    async def instant(seconds: float) -> None:
        delays.append(seconds)

    monkeypatch.setattr(schiphol.asyncio, "sleep", instant)
    return delays


def ensure_all(fake: FakeSchiphol, *numbers: str) -> FlightCache:
    async def go():
        flight_cache = FlightCache()
        flight_cache.start(httpx.AsyncClient(transport=httpx.MockTransport(fake.handler)))
        for number in numbers:
            await flight_cache.ensure(number)
        await flight_cache.close()
        return flight_cache

    return asyncio.run(go())


# ---------- parsing the real response ----------


def test_normalize_real_response():
    flight = normalize(fixture_flight("HV6491"))
    assert flight.schengen == "non_eu" and flight.visa is False
    assert flight.codeshares == ("KL2520",)
    assert flight.security_filter == "VF3"
    assert flight.checkin.rows and flight.checkin.desk_from is not None
    assert flight.scheduled.tzinfo is not None


@pytest.mark.parametrize("route", [{}, {"eu": None}, {"eu": "unknown"}])
def test_missing_or_unknown_route_area_stays_unknown(route: dict) -> None:
    assert normalize({"route": route}).schengen is None


def test_codeshare_record_points_to_operating_flight():
    assert normalize(fixture_flight("KL2520")).main_flight == "HV6491"


# ---------- cache expiry ----------


def test_ttl_depends_on_time_to_departure():
    now = datetime.now(UTC)
    base = dataclasses.replace(normalize(FIXTURE[0]), statuses=("SCH",), estimated=None)
    assert ttl_seconds(dataclasses.replace(base, scheduled=now + timedelta(hours=5)), now) == 600
    assert ttl_seconds(dataclasses.replace(base, scheduled=now + timedelta(hours=2)), now) == 120
    assert ttl_seconds(dataclasses.replace(base, scheduled=now + timedelta(minutes=30)), now) == 30
    assert ttl_seconds(dataclasses.replace(base, statuses=("DEP",)), now) == schiphol.FINAL_TTL
    assert ttl_seconds(None, now) == schiphol.NOT_FOUND_TTL


# ---------- fetching ----------


def test_second_question_uses_cache_not_api():
    fake = FakeSchiphol()
    flight_cache = ensure_all(fake, "HV6491", "hv 6491")
    assert fake.flight_calls == 1 and fake.token_calls == 1
    assert flight_cache.get("HV6491").flight == "HV6491"


def test_token_is_reused_for_different_flights():
    fake = FakeSchiphol()
    ensure_all(fake, "HV6491", "HV6333")
    assert fake.flight_calls == 2 and fake.token_calls == 1


def test_expired_token_is_refreshed_once_on_401():
    fake = FakeSchiphol(script=[401])
    flight_cache = ensure_all(fake, "HV6491")
    assert flight_cache.get("HV6491") is not None and fake.token_calls == 2


def test_server_error_and_rate_limit_are_retried():
    fake = FakeSchiphol(script=[503, 429])
    flight_cache = ensure_all(fake, "HV6491")
    assert flight_cache.get("HV6491") is not None and fake.flight_calls == 3


def test_auth_error_is_not_retried_and_reported():
    fake = FakeSchiphol(script=[403])
    flight_cache = ensure_all(fake, "HV6491")
    assert flight_cache.get("HV6491") is None and fake.flight_calls == 1
    assert "403" in flight_cache.last_error


@pytest.mark.parametrize("status", [400, 404])
def test_token_failure_leaves_flight_unconfirmed(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    fake = FakeSchiphol(token_status=status)
    cache = ensure_all(fake, "HV6491", "HV6491")
    assert fake.token_calls == 1 and fake.flight_calls == 0
    assert cache.last_error and "AuthError" in cache.last_error
    assert cache.freshness("HV6491")["fetched_at"] is None
    monkeypatch.setattr(answer, "cache", cache)
    result = answer.compose(Intent(topics=["flight_status"], flight="HV6491"))
    assert any("could not reach the Schiphol flight data" in fact.text for fact in result.facts)


def test_concurrent_lookups_share_one_request() -> None:
    fake = FakeSchiphol()

    async def handler(request: httpx.Request) -> httpx.Response:
        ready = asyncio.Event()
        asyncio.get_running_loop().call_soon(ready.set)
        await ready.wait()
        return fake.handler(request)

    async def run() -> None:
        cache = FlightCache()
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            cache.start(client)
            first, second = await asyncio.gather(cache.ensure("HV6491"), cache.ensure("hv 6491"))
            assert first is not None and first is second

    asyncio.run(run())
    assert fake.flight_calls == 1


def test_refresh_failure_serves_old_data_until_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeSchiphol()
    now = 0.0
    monkeypatch.setattr(schiphol.time, "monotonic", lambda: now)

    async def run() -> None:
        nonlocal now
        cache = FlightCache()
        async with httpx.AsyncClient(transport=httpx.MockTransport(fake.handler)) as client:
            cache.start(client)
            original = await cache.ensure("HV6491")
            assert original is not None
            fetched_at = cache.freshness("HV6491")["fetched_at"]
            now += schiphol.FINAL_TTL
            fake.script = [403]
            assert await cache.ensure("HV6491") is original
            now += 29
            assert await cache.ensure("HV6491") is original
            assert fake.flight_calls == 2
            assert cache.freshness("HV6491")["fetched_at"] == fetched_at
            assert cache.freshness("HV6491")["last_error"]
            now += 1
            assert await cache.ensure("HV6491") == original
            assert fake.flight_calls == 3
            assert cache.freshness("HV6491")["last_error"] is None

    asyncio.run(run())


@pytest.mark.parametrize(
    ("failure", "delays"),
    [(503, [0.5, 1, 2]), (429, [1, 1, 1]), (httpx.ReadTimeout("timeout"), [0.5, 1, 2])],
)
def test_exhausted_retries_skip_final_sleep(
    no_sleep: list[float], failure: int | httpx.ReadTimeout, delays: Sequence[float]
) -> None:
    fake = FakeSchiphol(script=[failure] * 4)
    cache = ensure_all(fake, "HV6491")
    assert cache.last_error and fake.flight_calls == 4
    assert no_sleep == delays


def test_retry_after_http_date_uses_one_second(no_sleep: list[float]) -> None:
    reply = httpx.Response(429, headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"})
    fake = FakeSchiphol(script=[reply])
    assert ensure_all(fake, "HV6491").get("HV6491") is not None
    assert fake.flight_calls == 2 and no_sleep == [1]


def test_request_budget_covers_token_and_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeSchiphol(script=[503])

    async def run() -> None:
        loop = asyncio.get_running_loop()
        now = 0.0
        monkeypatch.setattr(loop, "time", lambda: now)

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal now
            reply = fake.handler(request)
            now += 3
            # Yield so the event loop can deliver its pending timeout.
            ready = asyncio.Event()
            loop.call_soon(loop.call_soon, ready.set)
            await ready.wait()
            return reply

        cache = FlightCache()
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            cache.start(client)
            assert await cache.ensure("HV6491") is None
            assert fake.token_calls == 1 and fake.flight_calls == 2
            assert cache.last_error and "time budget" in cache.last_error

    asyncio.run(run())


@pytest.mark.parametrize("missing_status", [400, 404, 204])
def test_cached_missing_flight_after_unrelated_failure(
    monkeypatch: pytest.MonkeyPatch, missing_status: int
) -> None:
    fake = FakeSchiphol(script=[missing_status, 403])
    cache = ensure_all(fake, "ZZ9999", "HV6491", "ZZ9999", "A320")
    monkeypatch.setattr(answer, "cache", cache)
    missing = answer.compose(Intent(topics=["flight_status"], flight="ZZ9999"))
    unchecked = answer.compose(Intent(topics=["flight_status"], flight="A320"))
    assert any("was not found" in fact.text for fact in missing.facts)
    assert any("cannot confirm flight A320" in fact.text for fact in unchecked.facts)
    assert fake.flight_calls == 2


def test_failed_lookup_after_unrelated_success(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeSchiphol(script=[403])
    cache = ensure_all(fake, "HV6491", "HV6333", "HV6491")
    monkeypatch.setattr(answer, "cache", cache)
    failed = answer.compose(Intent(topics=["flight_status"], flight="HV6491"))
    assert any("could not reach" in fact.text for fact in failed.facts)
    assert fake.flight_calls == 2


def test_invalid_flight_name_means_not_found_not_outage():
    fake = FakeSchiphol(script=[400])
    flight_cache = ensure_all(fake, "AB12345")
    assert flight_cache.get("AB12345") is None and fake.flight_calls == 1
    assert flight_cache.last_error is None


def test_too_short_number_is_not_sent_to_the_api():
    fake = FakeSchiphol()
    ensure_all(fake, "E18")
    assert fake.flight_calls == 0


def test_unknown_flight_is_cached_briefly():
    fake = FakeSchiphol()
    ensure_all(fake, "ZZ9999", "ZZ9999")
    assert fake.flight_calls == 1


def test_requesting_before_start_is_an_error():
    with pytest.raises(RuntimeError):
        asyncio.run(FlightCache()._request({"flightName": "KL1234"}))


# ---------- answer with live data ----------


def test_answer_shows_where_to_go_and_until_when(monkeypatch):
    soon = datetime.now(timezone(timedelta(hours=1))) + timedelta(hours=2)
    record = copy.deepcopy(fixture_flight("HV6491"))
    record["publicFlightState"] = {"flightStates": ["SCH"]}
    record["scheduleDateTime"] = soon.isoformat()
    record["expectedTimeBoarding"] = (soon - timedelta(minutes=40)).isoformat()
    monkeypatch.setattr(answer, "cache", ensure_all(FakeSchiphol(flights=[record]), "HV6491"))

    ans = answer.compose(Intent(topics=["flight_status"], flight="HV6491"))
    text = " | ".join(fact.text for fact in ans.facts)
    assert "Check-in: row" in text
    assert "Expected security filter: VF3" in text
    assert "non-Schengen" in text
    assert "boarding" in text
    assert all(fact.source_id in ans.sources for fact in ans.facts)
