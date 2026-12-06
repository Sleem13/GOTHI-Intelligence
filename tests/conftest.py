"""HTTP fixtures with real local sessions and disposable synthetic identities."""

from contextlib import contextmanager
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient

from backend.gothi.api import create_app


@pytest.fixture
def client_factory(monkeypatch):
    username = "demo-admin"
    password = token_urlsafe(22)
    monkeypatch.setenv("GOTHI_BOOTSTRAP_ADMIN", username)
    monkeypatch.setenv("GOTHI_BOOTSTRAP_PASSWORD", password)

    @contextmanager
    def connect(path, *, authenticate=True):
        with TestClient(create_app(path)) as client:
            if authenticate:
                auth = client.post("/v1/session/login", json={"username": username, "password": password})
                assert auth.status_code == 200
                client.headers["X-Gothi-CSRF"] = auth.json()["csrf"]
            yield client

    return connect
