import json

import pytest
from fastapi.testclient import TestClient

from app import config, llm
from app.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "schiphol_configured", lambda: False)
    monkeypatch.setattr(llm, "enabled", lambda: False)
    with TestClient(app) as client:
        yield client


def test_all_knowledge_base_examples_return_their_stored_answer_and_source(client):
    entries = (config.DATA / "kb" / "entries.jsonl").read_text(encoding="utf-8")
    for line in entries.splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        for question in entry["question_examples"]:
            response = client.post("/api/chat", json={"message": question, "flight": "KL1234"})
            assert response.status_code == 200, question
            answer = response.json()
            assert answer["parsed"]["kb_entries"] == [entry["id"]], question
            assert answer["flight"] is None and not answer["flight_from_memory"], question
            (fact,) = answer["facts"]
            (source,) = answer["sources"]
            assert fact["text"] == entry["answer"], question
            assert fact["source_id"] == source["id"], question
            assert source["url"] == entry["source_url"], question


@pytest.mark.parametrize(
    ("question", "entry_id"),
    [
        ("How do I connect to Schiphol WiFi, please?", "facilities-schiphol-wifi-connect-001"),
        ("Как подключиться к Wi-Fi?", "facilities-schiphol-wifi-connect-001"),
        ("Please, where can I store my luggage?", "baggage-schiphol-storage-location-001"),
        (
            "Could I find the powerbank station at the airport?",
            "facilities-schiphol-powerbank-location-001",
        ),
        (
            "Can I take an empty water bottle through security?",
            "security-schiphol-empty-drinking-bottle-001",
        ),
        ("Where can I buy a train ticket at Schiphol?", "transport-train-ticket-purchase-005"),
        ("Where is P1 parking?", "parking-schiphol-p1-address-001"),
        ("Do I need to book P6 Valet parking?", "parking-schiphol-p6-reservation-001"),
        (
            "How often does the P3 Long Term Sheltered shuttle run?",
            "parking-schiphol-p3-shuttle-001",
        ),
        ("Where can I get a taxi at Schiphol?", "transport-schiphol-taxi-rank-001"),
        ("Where do I pick up my Uber at Schiphol?", "transport-schiphol-taxi-app-pickup-001"),
        (
            "Где автоматы по продаже билетов на транспорт?",
            "transport-schiphol-ticket-machines-001",
        ),
        (
            "Есть ли ночной автобус из Схипхола в Амстердам?",
            "transport-schiphol-amsterdam-bus-001",
        ),
        (
            "How is the 3-hour delay measured under Sturgeon?",
            "passenger_rights-sturgeon-arrival-threshold-001",
        ),
    ],
)
def test_supported_paraphrases_resolve_to_the_same_source(client, question, entry_id):
    result = client.post("/api/chat", json={"message": question}).raise_for_status().json()
    assert result["parsed"]["kb_entries"] == [entry_id]


@pytest.mark.parametrize(
    "question",
    [
        "Can I take a full water bottle through security?",
        "Where is Travelex in Lounge 3 and when is it open?",
        "Where is the powerbank station at Heathrow Airport?",
        "What time does the next train to Utrecht depart?",
        "Where is P2 parking?",
        "Which bus goes from Schiphol to Rotterdam?",
        "Where do I pick up my Uber at Heathrow?",
    ],
)
def test_unsupported_or_materially_different_questions_do_not_get_a_kb_answer(client, question):
    result = client.post("/api/chat", json={"message": question}).raise_for_status().json()
    assert "kb_entries" not in result["parsed"]
