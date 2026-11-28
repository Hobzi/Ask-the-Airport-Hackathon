import asyncio
import json

import httpx
import pytest

from app import config, llm


@pytest.fixture
def perun_transport(monkeypatch):
    monkeypatch.setattr(config, "LLM_ENABLED", True)
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://perun.example/v1")
    monkeypatch.setattr(config, "LLM_MODEL", "test-model")
    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    async_client = httpx.AsyncClient

    def attach(handler):
        def make_client(*, timeout):
            return async_client(timeout=timeout, transport=httpx.MockTransport(handler))

        monkeypatch.setattr(llm.httpx, "AsyncClient", make_client)

    return attach


def test_disabled_perun_skips_both_calls_with_settings_present(
    monkeypatch, perun_transport, client, ask
):
    monkeypatch.setattr(config, "LLM_ENABLED", False)

    def unexpected_request(_request):
        pytest.fail("Disabled Perun sent an HTTP request")

    perun_transport(unexpected_request)
    assert client.get("/api/status").json()["llm"] is False
    assert ask("Où trouver une officine ?", lang="fr")["parsed"]["topics"] == ["unknown"]
    assert ask("Is there a pharmacy?", lang="fr") == ask("Is there a pharmacy?")
    assert asyncio.run(llm.chat_json("system instruction", "question")) is None


def test_enabled_perun_classifies_and_translates_without_changing_sources(
    perun_transport, client, ask
):
    question = "Où trouver une officine ?"
    requests = []

    def respond(request):
        assert str(request.url) == "https://perun.example/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        assert body["model"] == "test-model"
        message = body["messages"][-1]["content"]
        requests.append(message)
        if message == question:
            reply = {"topics": ["pharmacy"]}
        else:
            translation = json.loads(message)
            assert translation["target_language"] == "fr"
            reply = {"lines": [f"Traduction {line}" for line in translation["lines"]]}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(reply)}}]})

    perun_transport(respond)
    assert client.get("/api/status").json()["llm"] is True
    original = ask("Is there a pharmacy?")
    reply = ask(question, lang="fr")
    assert len(requests) == 2 and requests[0] == question
    assert reply["parsed"]["topics"] == ["pharmacy"]
    assert reply["translated"] is True and reply["headline"].startswith("Traduction ")
    assert reply["sources"] == original["sources"]


@pytest.mark.parametrize("failure", ["timeout", "unavailable"])
def test_perun_failure_keeps_the_local_answer(perun_transport, ask, failure):
    def fail(request):
        if failure == "timeout":
            raise httpx.ReadTimeout("simulated Perun timeout", request=request)
        return httpx.Response(503)

    perun_transport(fail)
    question = "Is there a pharmacy?"
    assert ask(question, lang="fr") == ask(question)
