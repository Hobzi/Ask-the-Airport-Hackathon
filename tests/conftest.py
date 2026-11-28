"""Shared fixtures: every test runs offline on the flight snapshot."""

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.schiphol import cache


@pytest.fixture(autouse=True)
def snapshot_flights(monkeypatch):
    """Uses the snapshot even if .env holds real Schiphol keys."""
    monkeypatch.setattr(config, "schiphol_configured", lambda: False)
    monkeypatch.setattr(config, "llm_configured", lambda: False)
    cache.load_snapshot()


@pytest.fixture
def client():
    """A chat app client with the app's startup and shutdown run."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def ask(client):
    """Sends a question to /api/chat and returns the JSON answer."""

    def send(message, **fields):
        response = client.post("/api/chat", json={"message": message, **fields})
        assert response.status_code == 200
        return response.json()

    return send
