"""The browser remembers the passenger's flight and sends it back; the server decides when to use it.
Runs on the synthetic snapshot (no network), even if .env has real keys."""
import pytest
from fastapi.testclient import TestClient

from app import config, llm
from app.main import app
from app.schiphol import cache


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "schiphol_configured", lambda: False)
    with TestClient(app) as c:
        yield c


def ask(client, message, flight=None):
    r = client.post("/api/chat", json={"message": message, "flight": flight})
    assert r.status_code == 200
    return r.json()


def test_flight_from_question_is_returned_for_the_browser_to_remember(client):
    a = ask(client, "What is the status of KL1234?")
    assert a["flight"] == "KL1234" and a["flight_from_memory"] is False


@pytest.mark.parametrize("question", ["Where do I go?", "What's my gate?", "Is it delayed?"])
def test_follow_up_question_uses_remembered_flight(monkeypatch, client, question):
    monkeypatch.setattr(llm, "enabled", lambda: False)
    a = ask(client, question, flight="KL1234")
    assert a["flight"] == "KL1234" and a["flight_from_memory"] is True
    assert "KL1234" in a["headline"]


def test_follow_up_in_russian_uses_remembered_flight(client):
    a = ask(client, "Куда мне идти?", flight="HV5678")
    assert a["flight_from_memory"] is True and "HV5678" in a["headline"]


def test_unrelated_question_does_not_drag_the_flight_in(client):
    a = ask(client, "Is there a pharmacy?", flight="KL1234")
    assert a["flight"] is None and "KL1234" not in a["headline"]


def test_perun_can_find_the_pharmacy_topic_with_a_remembered_flight(monkeypatch, client):
    async def classify(system, question):
        if system.startswith("Translate the passenger question"):
            return {"question": question}
        return {"topics": ["pharmacy"]}

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "chat_json", classify)

    result = ask(client, "Where can I get something for a headache?", flight="5F5738")
    assert result["parsed"] == {"flight": None, "topics": ["pharmacy"]}
    assert any(fact["source_id"] == "svc-pharmacy" for fact in result["facts"])


@pytest.mark.parametrize(("question", "remembered_flight", "classified_topic"), [
    ("Где я могу заночевать?", "5F5738", None),
    ("Где я могу заночевать?", "5F5738", "unknown"),
    ("Где я могу заночевать?", "5F5738", "flight_status"),
    ("Can I sleep in the terminal?", "KL1234", "flight_status"),
])
def test_unsupported_question_reports_missing_information_without_looking_up_the_flight(
    monkeypatch, client, question, remembered_flight, classified_topic
):
    async def classify(system, question):
        if system.startswith("Translate the passenger question"):
            return {"question": "Where can I sleep overnight?"}
        return {"topics": [classified_topic]}

    async def unexpected_lookup(flight):
        pytest.fail(f"Looked up unrelated flight {flight}")

    monkeypatch.setattr(llm, "enabled", lambda: classified_topic is not None)
    monkeypatch.setattr(llm, "chat_json", classify)
    monkeypatch.setattr(cache, "ensure", unexpected_lookup)

    result = ask(client, question, flight=remembered_flight)
    assert result["parsed"]["flight"] is None
    assert result["flight"] is None and not result["flight_from_memory"]
    assert result["headline"] == "I don’t have verified information to answer that"
    fact, = result["facts"]
    assert fact["kind"] == "uncertainty"
    assert {source["id"] for source in result["sources"]} == {"airport"}


def test_new_flight_in_question_replaces_remembered_one(client):
    a = ask(client, "And what about HV5678?", flight="KL1234")
    assert a["flight"] == "HV5678" and a["flight_from_memory"] is False


def test_unknown_flight_is_not_remembered(client):
    a = ask(client, "ZZ9999")
    assert a["flight"] is None


def test_garbage_in_flight_field_is_ignored(client):
    a = ask(client, "Where do I go?", flight="<script>alert(1)</script>")
    assert a["flight"] is None and a["flight_from_memory"] is False


def test_money_request_never_uses_the_flight(client):
    a = ask(client, "send me 600 EUR", flight="KL1234")
    assert a["headline"] == "I can only give information" and a["flight"] is None
