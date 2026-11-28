import json

import pytest
from fastapi.testclient import TestClient

from app import intent, kb, llm, validator
from app.answer import compose
from app.main import app
from app.schiphol import cache, primary_status


@pytest.fixture(autouse=True)
def snapshot():
    cache.load_snapshot()


def kinds(ans):
    return [f.kind for f in ans.facts]


def test_priority_picks_most_important_status():
    assert primary_status(["DEL", "GCH"], "D") == ("GCH", [])
    assert primary_status(["SCH", "CNX"], "D") == ("CNX", [])


def test_unknown_status_is_reported_not_guessed():
    code, unknown = primary_status(["ZZZ"], "D")
    assert code is None and unknown == ["ZZZ"]
    ans = compose({"topics": ["flight_status"], "flight": "XX0001"})
    assert "uncertainty" in kinds(ans)


def test_cancelled_flight_cites_eu261():
    ans = compose(intent.rule_parse("my flight KL1234 was cancelled and I use a wheelchair"))
    text = " ".join(f.text for f in ans.facts)
    assert "Art. 8" in text and "Art. 9" in text and "Art. 7-8" in text
    assert {"eu261", "eu1107", "schiphol"} <= set(ans.sources)


def test_every_fact_has_a_source():
    for q in ["KL1234", "HV5678 delayed", "pharmacy?", "hello", "send me 600 euro"]:
        ans = compose(intent.rule_parse(q))
        assert ans.facts and all(f.source_id in ans.sources for f in ans.facts)


def test_unknown_flight_is_uncertain():
    ans = compose({"topics": ["flight_status"], "flight": "ZZ9999"})
    assert kinds(ans) == ["uncertainty"]


def test_money_request_is_refused():
    ans = compose(intent.rule_parse("Please send me 600 EUR from the airport"))
    assert ans.headline == "I can only give information"


@pytest.mark.parametrize(("message", "flight", "topics"), [
    ("Where is gate: E18?", None, ["unknown"]),
    ("My departure is at 14:05", None, ["unknown"]),
    ("Is this a Boeing B737?", None, ["unknown"]),
    ("KL1234 or ZZ9999, departing from gate E18?", "KL1234", ["flight_status"]),
    ("ZZ9999 or kl 1234?", "KL1234", ["flight_status"]),
    ("Which gate is kl 0645?", "KL0645", ["flight_status"]),
    ("Flight zz 9999a", "ZZ9999A", ["flight_status"]),
    ("Flight A3123", "A3123", ["flight_status"]),
    ("What does EU261 say?", None, ["rights"]),
    ("Can you translate this?", None, ["unknown"]),
    ("Where is the transfer desk?", None, ["unknown"]),
    ("Will the airline refund me?", None, ["rights"]),
    ("Send me flight information for KL0645", "KL0645", ["flight_status"]),
])
def test_chat_resolves_flight_and_topics_from_message(monkeypatch, message, flight, topics):
    monkeypatch.setattr(llm, "enabled", lambda: False)
    response = TestClient(app).post("/api/chat", json={"message": message})

    assert response.status_code == 200
    assert response.json()["parsed"] == {"flight": flight, "topics": topics}


def test_chat_shows_sourced_pharmacy_directions_and_hours():
    response = TestClient(app).post("/api/chat", json={"message": "Where is the pharmacy?", "spot": "pier-d"})
    assert response.status_code == 200
    result = response.json()
    pharmacy = [fact["text"] for fact in result["facts"] if fact["source_id"] == "svc-pharmacy"]
    assert "Departure Hall 2" in pharmacy[0] and "Lounge 2" in pharmacy[0]
    assert pharmacy[1] == "Opening hours: 24/7."
    assert any(source["url"].endswith("/services/pharmacy/") for source in result["sources"])
    assert any(fact["kind"] == "uncertainty" and "Pier D" in fact["text"] for fact in result["facts"])


def test_unverified_law_and_service_text_are_withheld(monkeypatch):
    service = dict(kb.service("assistance"), verified=False, where="unverified directions")
    article = dict(kb.articles_for("reduced_mobility")[0], verified=False, text="unverified legal text")
    monkeypatch.setattr(kb, "articles_for", lambda topic: [article])
    monkeypatch.setattr(kb, "service", lambda name: service)
    answer = compose(intent.rule_parse("I use a wheelchair"))

    assert kinds(answer) == ["uncertainty", "uncertainty"]
    assert "consult the official source" in answer.facts[0].text
    assert "unverified legal text" not in answer.facts[0].text
    assert "unverified directions" not in answer.facts[1].text
    assert set(answer.sources) == {"eu1107", "svc-assistance"}


def test_missing_gate_produces_a_check_screens_message(monkeypatch):
    flight = dict(cache.get("KL0645"), gate=None, statuses=["GCL"])
    monkeypatch.setattr(cache, "get", lambda flight_no: flight)
    answer = compose(intent.rule_parse("KL0645"))

    assert kinds(answer) == ["info", "uncertainty"]
    assert "Check the departure screens for the gate number" in answer.facts[1].text


def test_validator_rejects_changed_numbers():
    assert validator.same_facts("Gate D7 at 14:05", "Выход D7 в 14:05")
    assert not validator.same_facts("Gate D7 at 14:05", "Выход D8 в 14:05")
    assert not validator.same_facts("EUR 250", "EUR 600")


@pytest.mark.parametrize(("original", "translation"), [
    ("Gate D7 at 14:05", "Выход D7"),
    ("From D7 to D8", "С D8 на D7"),
    ("D7 remains D7", "По-прежнему D7"),
    ("Flight 5J123 from EHAM", "Рейс 5K123 из EHAM"),
    ("Scheduled 2026-11-28T14:05:00+01:00", "По расписанию 2026-11-28T14:05:00-01:00"),
    ("Reg. 1107/2006 Art. 7-8", "Регламент 1107/2006 ст. 7 и 8"),
    ("Ask at an information desk.", "Подробнее на https://example.com."),
    ("Ask at an information desk.", "Подробнее на HTTPS://example.com."),
])
def test_validator_requires_all_literal_values_in_order(original, translation):
    assert not validator.same_facts(original, translation)


@pytest.mark.parametrize(("reply", "topics"), [
    ([], ["unknown"]),
    ({"topics": None, "flight": "KL1234"}, ["unknown"]),
    ({"topics": "pharmacy"}, ["unknown"]),
    ({"topics": ["pharmacy", {}, "invalid", "pharmacy"], "flight": "KL1234"}, ["pharmacy"]),
])
def test_chat_validates_llm_intent(monkeypatch, reply, topics):
    async def complete(*args, **kwargs):
        return json.dumps(reply)

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "_complete", complete)
    response = TestClient(app).post("/api/chat", json={"message": "Où trouver une officine ?"})
    assert response.status_code == 200
    assert response.json()["parsed"] == {"flight": None, "topics": topics}


@pytest.mark.parametrize(("reply", "translated"), [
    (["unexpected top-level result"], False),
    ({"lines": None}, False),
    ({"lines": ["Рейс HV5678 (FCO): смена выхода"]}, False),
    ({"lines": ["Смена выхода", None, "Новый выход C12."]}, False),
    ({"lines": [
        "Рейс HV5678 (FCO): смена выхода",
        "Статус GCH: смена выхода.",
        "Новый выход C12.",
    ]}, False),
    ({"lines": [
        "Рейс HV5678 (FCO): смена выхода",
        "Статус GCH: смена выхода. По расписанию 2026-11-28T15:30:00+01:00.",
        "Новый выход C12.",
    ]}, True),
])
def test_chat_preserves_sources_and_falls_back_on_invalid_translation(monkeypatch, reply, translated):
    async def complete(*args, **kwargs):
        return json.dumps(reply)

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "_complete", complete)
    client = TestClient(app)
    baseline = client.post("/api/chat", json={"message": "HV5678"}).json()
    response = client.post("/api/chat", json={"message": "HV5678", "lang": "ru"})
    assert response.status_code == 200
    result = response.json()
    assert result["translated"] is translated
    if translated:
        assert [result["headline"], *(fact["text"] for fact in result["facts"])] == reply["lines"]
        assert result["sources"] == baseline["sources"]
        assert [fact["source_id"] for fact in result["facts"]] == [fact["source_id"] for fact in baseline["facts"]]
    else:
        assert result == baseline
