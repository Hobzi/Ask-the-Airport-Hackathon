import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, kb, llm
from app.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "schiphol_configured", lambda: False)
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://perun.example/v1")
    monkeypatch.setattr(config, "LLM_MODEL", "test-model")
    monkeypatch.setattr(llm, "_stats", llm.RequestStats())
    with TestClient(app) as client:
        yield client


@pytest.fixture
def perun_transport(monkeypatch):
    monkeypatch.setattr(config, "LLM_ENABLED", True)
    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    async_client = httpx.AsyncClient

    def attach(respond):
        def make_client(**kwargs):
            return async_client(transport=httpx.MockTransport(respond), **kwargs)

        monkeypatch.setattr(llm.httpx, "AsyncClient", make_client)

    return attach


def test_disabled_perun_keeps_the_local_answer(monkeypatch, client):
    monkeypatch.setattr(config, "LLM_ENABLED", False)
    monkeypatch.setattr(config, "LLM_API_KEY", "")

    def unexpected_client(**kwargs):
        pytest.fail("Disabled Perun attempted an HTTP request")

    monkeypatch.setattr(llm.httpx, "AsyncClient", unexpected_client)
    assert client.get("/api/status").raise_for_status().json()["llm"] is False

    question = {"message": "Is there a pharmacy?"}
    local = client.post("/api/chat", json=question).raise_for_status().json()
    french = client.post("/api/chat", json={**question, "lang": "fr"}).raise_for_status().json()
    assert french == local
    assert french["facts"] and french["sources"]
    assert french["translated"] is False
    assert client.get("/api/status").json()["perun"]["requests"] == 0


@pytest.mark.parametrize(
    ("spot", "age", "expected"),
    [
        ("lounge-2", 5, "E pier"),
        ("lounge-1", 20, "Passport control comes first"),
        ("lounge-2", 21, "Scan the nearest QR code"),
    ],
)
def test_perun_gate_follow_up_uses_only_a_fresh_qr_origin(
    perun_transport, client, spot, age, expected
):
    question = "Which way to catch my plane from here?"

    def respond(request):
        system, _ = json.loads(request.content)["messages"]
        prompt = system["content"]
        if prompt.startswith("Translate the passenger question"):
            reply = {"question": question}
        else:
            if age <= 20:
                assert f"Last QR scan: {kb.spot(spot)['name']}" in prompt
            else:
                assert "Last QR scan:" not in prompt
            reply = {"topics": ["gate_directions"], "steps": ["Take an unverified shortcut"]}
        msg = {"content": json.dumps(reply)}
        return httpx.Response(200, json={"choices": [{"message": msg}]})

    perun_transport(respond)
    body = {"message": question, "spot": spot, "spot_age": age, "flight": "KL0645"}
    result = client.post("/api/chat", json=body).raise_for_status().json()
    assert result["parsed"]["topics"] == ["gate_directions"]
    assert result["flight_from_memory"]
    assert expected in result["facts"][0 if age <= 20 else -1]["text"]
    assert not any("shortcut" in fact["text"] for fact in result["facts"])


@pytest.mark.parametrize("response_status", [200, 503])
def test_enabled_perun_translates_or_keeps_the_local_answer(
    perun_transport, client, response_status
):
    requests = []

    def respond(request):
        requests.append(request)
        if response_status == 503:
            return httpx.Response(503)
        body = json.loads(request.content)
        translation = json.loads(body["messages"][-1]["content"])
        lines = [f"Traduction {line}" for line in translation["lines"]]
        message = {"content": json.dumps({"lines": lines})}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    perun_transport(respond)
    assert client.get("/api/status").raise_for_status().json()["llm"] is True

    question = {"message": "Where is the pharmacy before security?"}
    local = client.post("/api/chat", json=question).raise_for_status().json()
    french = client.post("/api/chat", json={**question, "lang": "fr"}).raise_for_status().json()
    (request,) = requests
    assert str(request.url) == "https://perun.example/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer test-key"
    assert json.loads(request.content)["model"] == "test-model"
    if response_status == 200:
        assert french["translated"] is True
        assert french["headline"] == f"Traduction {local['headline']}"
        assert french["sources"] == local["sources"]
    else:
        assert french == local

    assert client.get("/api/status").json()["perun"] == {
        "requests": 1,
        "total_tokens": None,
        "last_error": "HTTP 503" if response_status == 503 else None,
    }


@pytest.mark.parametrize(
    ("question", "english", "entry_id", "contains"),
    [
        (
            "What does the EU allow for liquids in hand luggage?",
            "What does the EU allow for liquids in hand luggage?",
            "security-liquids-cabin-bag-002",
            "100 ml",
        ),
        (
            "Каковы правила ЕС в отношении жидкостей в ручной клади?",
            "What are the EU rules for liquids in carry-on baggage?",
            "security-liquids-cabin-bag-002",
            "100 ml",
        ),
        (
            "Can ILT compel my airline to hand over compensation?",
            "Can ILT compel my airline to hand over compensation?",
            "passenger_rights-ilt-cannot-force-payment-047",
            "ILT",
        ),
    ],
)
def test_perun_matches_a_kb_miss_to_verified_guidance(
    perun_transport, client, question, english, entry_id, contains
):
    requests = []

    def respond(request):
        payload = json.loads(request.content)
        system, user = payload["messages"]
        requests.append(user["content"])
        if len(requests) == 1:
            assert system["content"].startswith("Translate the passenger question into English")
            assert user["content"] == question
            reply = {"question": english}
        else:
            catalog = json.loads(
                system["content"].split("Catalog (ID to example question):\n", 1)[1]
            )
            assert 1 <= len(catalog) <= kb.GUIDANCE_CANDIDATE_LIMIT
            assert entry_id in catalog
            assert user["content"] == english
            reply = {"kb_entry": entry_id, "answer": "Unverified text must not be used"}
        message = {"content": json.dumps(reply)}
        return httpx.Response(
            200, json={"choices": [{"message": message}], "usage": {"total_tokens": 321}}
        )

    perun_transport(respond)
    assert kb.match_guidance(question) == ()
    assert kb.match_guidance(english) == ()
    exact_question = kb.guidance_questions()[entry_id]
    exact = client.post("/api/chat", json={"message": exact_question}).raise_for_status().json()
    assert client.get("/api/status").json()["perun"]["requests"] == 0

    answer = (
        client.post("/api/chat", json={"message": question, "flight": "KL1234"})
        .raise_for_status()
        .json()
    )
    assert requests == [question, english]
    assert answer == exact
    (fact,) = answer["facts"]
    assert contains in fact["text"]
    assert client.get("/api/status").json()["perun"] == {
        "requests": 2,
        "total_tokens": 642,
        "last_error": None,
    }


@pytest.mark.parametrize(
    "question",
    [
        "Каковы правила ЕС в отношении жидкостей в ручной клади?",
        "Quelles sont les regles de l'Union europeenne pour les liquides en bagage cabine?",
    ],
)
def test_translated_question_can_match_the_kb_without_a_second_request(
    perun_transport, client, question
):
    entry_id = "security-liquids-cabin-bag-002"
    english = kb.guidance_questions()[entry_id]
    assert kb.match_guidance(question) == ()

    def respond(request):
        system, user = json.loads(request.content)["messages"]
        assert system["content"].startswith("Translate the passenger question into English")
        assert user["content"] == question
        message = {"content": json.dumps({"question": english})}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    perun_transport(respond)
    answer = (
        client.post("/api/chat", json={"message": question, "lang": "en"})
        .raise_for_status()
        .json()
    )
    assert answer["parsed"]["kb_entries"] == [entry_id]
    assert answer["facts"][0]["text"] == kb.guidance(entry_id)[0]
    assert client.get("/api/status").json()["perun"]["requests"] == 1


@pytest.mark.parametrize(
    ("response_status", "last_error"),
    [
        (200, "invalid_question_translation"),
        (503, "HTTP 503"),
    ],
)
def test_failed_question_translation_keeps_the_local_fallback(
    perun_transport, client, response_status, last_error
):
    def respond(request):
        system, _ = json.loads(request.content)["messages"]
        assert system["content"].startswith("Translate the passenger question into English")
        message = {"content": json.dumps({"question": "Can I bring 100 ml of water?"})}
        return httpx.Response(response_status, json={"choices": [{"message": message}]})

    perun_transport(respond)
    question = "Puis-je emporter 200 ml d'eau ?"
    answer = client.post("/api/chat", json={"message": question}).raise_for_status().json()
    assert answer["parsed"] == {"flight": None, "topics": ["unknown"]}
    assert client.get("/api/status").json()["perun"] == {
        "requests": 1,
        "total_tokens": None,
        "last_error": last_error,
    }


def test_perun_retries_without_json_mode_and_ignores_an_unlisted_entry(perun_transport, client):
    requested_formats = []

    def respond(request):
        payload = json.loads(request.content)
        requested_formats.append(payload.get("response_format"))
        system, user = payload["messages"]
        if system["content"].startswith("Translate the passenger question into English"):
            message = {"content": json.dumps({"question": user["content"]})}
            return httpx.Response(200, json={"choices": [{"message": message}]})
        if "response_format" in payload:
            return httpx.Response(
                400, json={"error": {"message": "response_format is unsupported"}}
            )
        message = {"content": '```json\n{"kb_entry":"unlisted-id","topics":["unknown"]}\n```'}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    perun_transport(respond)
    question = "Are there hotels nearby?"
    assert not kb.guidance_candidates(question)
    answer = client.post("/api/chat", json={"message": question}).raise_for_status().json()
    assert requested_formats == [{"type": "json_object"}, {"type": "json_object"}, None]
    assert answer["parsed"] == {"flight": None, "topics": ["unknown"]}
    assert "verified information" in answer["headline"]
    assert client.get("/api/status").json()["perun"] == {
        "requests": 3,
        "total_tokens": None,
        "last_error": None,
    }


@pytest.mark.parametrize("shortlist_status", [200, 503])
def test_full_catalog_fallback_requires_a_response_from_the_shortlist(
    perun_transport, client, shortlist_status
):
    question = "What does the EU allow for liquids in hand luggage?"
    verified_entry = "security-liquids-cabin-bag-002"
    unlisted_entry = "facilities-schiphol-pharmacy-hours-001"
    catalog_sizes = []

    def respond(request):
        system, user = json.loads(request.content)["messages"]
        assert user["content"] == question
        if system["content"].startswith("Translate the passenger question into English"):
            reply = {"question": question}
        else:
            catalog = json.loads(
                system["content"].split("Catalog (ID to example question):\n", 1)[1]
            )
            catalog_sizes.append(len(catalog))
            assert verified_entry in catalog
            if len(catalog_sizes) == 1:
                assert unlisted_entry not in catalog
                if shortlist_status == 503:
                    return httpx.Response(503)
                reply = {"kb_entry": unlisted_entry, "topics": ["unknown"]}
            else:
                assert unlisted_entry in catalog
                reply = {"kb_entry": verified_entry}
        message = {"content": json.dumps(reply)}
        return httpx.Response(200, json={"choices": [{"message": message}]})

    perun_transport(respond)
    result = client.post("/api/chat", json={"message": question}).raise_for_status().json()
    shortlist_size = len(kb.guidance_candidates(question))
    assert 1 <= shortlist_size <= kb.GUIDANCE_CANDIDATE_LIMIT
    if shortlist_status == 503:
        assert catalog_sizes == [shortlist_size]
        assert result["parsed"]["topics"] == ["unknown"]
        assert client.get("/api/status").json()["perun"]["last_error"] == "HTTP 503"
    else:
        assert catalog_sizes == [shortlist_size, len(kb.guidance_questions())]
        assert result["parsed"]["kb_entries"] == [verified_entry]
