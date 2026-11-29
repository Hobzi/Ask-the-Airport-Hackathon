import dataclasses
import re
from collections.abc import Callable

import pytest

from app import kb
from app.answer import compose
from app.models import Intent
from app.schiphol import cache


def test_route_catalog_covers_every_spot_and_destination() -> None:
    catalog = kb._routes()
    places = kb._map_links()["places"]
    spots = kb.zones()["spots"]
    assert set(catalog["spots"]) == set(spots)
    facilities = {
        "first-aid",
        "pharmacy-landside",
        "lost-found",
        "boots",
        "baggage-storage",
        "meditation",
        "baby-care",
    }
    piers = ("B", "C", "D1-57", "D59-87", "E", "F", "G", "H", "M")
    assert places.keys() == facilities | {"gate-" + pier for pier in piers}
    for spot_id, destinations in catalog["spots"].items():
        assert destinations.keys() == places.keys()
        for key, route in destinations.items():
            assert type(route["verified"]) is bool
            assert 2 <= len(route["steps"]) <= 4
            for step_id in route["steps"]:
                step = catalog["steps"][step_id]
                assert step["text"].strip()
                assert step["source"] in kb.entry_ids() or re.fullmatch(
                    r"https://www\.schiphol\.nl/en/airport-maps/\?location=[a-zA-Z0-9]+",
                    step["source"],
                )
            steps = kb.verified_steps(spot_id, key)
            if route["verified"]:
                assert places[key]["zone"] == spots[spot_id]["zone"]
                assert len(steps) == len(route["steps"])
                assert all(source.url.startswith("https://") for _, source in steps)
            else:
                assert not steps


def test_arrivals_pharmacy_uses_the_public_entrance(ask: Callable[..., dict]) -> None:
    result = ask("Where is the pharmacy?", spot="arrivals-2", spot_age=1)
    steps = result["facts"][: result["route_step_count"]]
    assert "desk 16" in steps[0]["text"]
    assert "level 2" in steps[1]["text"]
    assert "First Aid signs" in steps[2]["text"]
    assert "before security" in result["map_links"][0]["name"]
    assert all(f["source_id"] in {s["id"] for s in result["sources"]} for f in steps)


def test_explicit_airside_pharmacy_keeps_its_barrier(ask: Callable[..., dict]) -> None:
    result = ask("Where is the pharmacy after security?", spot="arrivals-2", spot_age=1)
    assert result["route_step_count"] == 1
    assert "Security and passport control come first" in result["facts"][0]["text"]


def test_e18_route_precedes_boarding_action(ask: Callable[..., dict]) -> None:
    result = ask("KL0645", spot="lounge-2", spot_age=20)
    assert result["route_step_count"] == 2
    first, second = result["facts"][:2]
    assert first["kind"] == second["kind"] == "action"
    assert "E pier by Transfer Desk T5" in first["text"]
    assert "gate E18" in second["text"]
    assert result["map_links"][0]["name"].startswith("E pier")
    assert any("Boarding has started at gate E18" in f["text"] for f in result["facts"][2:])


def test_e18_from_lounge_one_stops_at_passport_control(ask: Callable[..., dict]) -> None:
    result = ask("KL0645", spot="lounge-1", spot_age=1)
    assert result["route_step_count"] == 1
    assert "Passport control comes first. Gate E18" in result["facts"][0]["text"]
    assert all("Transfer Desk T5" not in f["text"] for f in result["facts"])


def test_route_follow_up_uses_latest_spot_and_remembered_flight(ask: Callable[..., dict]) -> None:
    context = {"flight": "KL0645", "spot": "lounge-1", "spot_age": 0, "spot_from_link": True}
    location = ask("Где я?", **context)
    assert "Lounge 1" in location["facts"][0]["text"]
    assert "route_step_count" not in location

    first = ask("Как мне дойти до моего гейта?", **context)
    assert first["flight_from_memory"] and "Passport control" in first["facts"][0]["text"]

    context.update(spot="lounge-2", spot_age=2, spot_from_link=False)
    next_scan = ask("How do I get to my gate from here?", **context)
    assert next_scan["flight_from_memory"] and next_scan["route_step_count"] == 2
    assert "Lounge 2" in next_scan["facts"][0]["text"]
    assert "gate E18" in next_scan["facts"][1]["text"]

    context["spot_age"] = 21
    old_scan = ask("How do I get to my gate from here?", **context)
    assert "route_step_count" not in old_scan
    assert "Scan the nearest QR code" in old_scan["facts"][-1]["text"]


def test_old_flight_scan_keeps_gate_without_directions(ask: Callable[..., dict]) -> None:
    result = ask("KL0645", spot="lounge-2", spot_age=21)
    assert "route_step_count" not in result and "map_links" not in result
    assert any("gate E18" in f["text"] for f in result["facts"])
    assert "Scan the nearest QR code" in result["facts"][-1]["text"]


@pytest.mark.parametrize(
    ("gate", "expected"),
    [
        ("D1", "Passport control comes first"),
        ("D57", "Passport control comes first"),
        ("D58", "cannot confirm"),
        ("D59", "D59-D87 section on level 2"),
        ("D87", "D59-D87 section on level 2"),
        ("D88", "cannot confirm"),
        ("M3", "Ask staff about access"),
        ("M8", "cannot confirm"),
        ("Q7", "cannot confirm"),
    ],
)
def test_gate_ranges_from_lounge_one(
    monkeypatch: pytest.MonkeyPatch,
    gate: str,
    expected: str,
) -> None:
    flight = dataclasses.replace(cache.get("KL0645"), gate=gate)
    monkeypatch.setattr(cache, "get", lambda _: flight)
    answer = compose(Intent(["flight_status"], flight="KL0645"), "lounge-1", 0)
    assert expected in answer.facts[0].text


@pytest.mark.parametrize("status", ["CNX", "DEP", "GTD", "WIL"])
def test_inactive_gate_does_not_send_passenger_to_pier(
    monkeypatch: pytest.MonkeyPatch,
    status: str,
) -> None:
    flight = dataclasses.replace(cache.get("KL0645"), statuses=(status,))
    monkeypatch.setattr(cache, "get", lambda _: flight)
    answer = compose(Intent(["flight_status"], flight="KL0645"), "lounge-2", 0)
    assert not answer.route_step_count and not answer.map_links
