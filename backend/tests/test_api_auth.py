"""The API must refuse unauthenticated calls (CAMDASH-1)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from camera_dash.main import app

# Routes that read state or start pipelines / send notifications.
PROTECTED = [
    ("GET", "/api/cameras"),
    ("GET", "/api/pipelines"),
    ("POST", "/api/notifications/send"),
    ("GET", "/api/plugins"),
]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_unauthenticated_api_calls_are_refused(monkeypatch, method, path):
    monkeypatch.delenv("CAMERA_DASH_API_TOKEN", raising=False)
    monkeypatch.delenv("CAMERA_DASH_AUTH_DISABLED", raising=False)
    # No lifespan (no `with`): we only care whether auth runs before the handler.
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.request(method, path, json={} if method == "POST" else None)
    assert resp.status_code in (401, 403), (
        f"{method} {path} answered {resp.status_code} without credentials"
    )


def test_health_stays_open():
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/health").status_code == 200
