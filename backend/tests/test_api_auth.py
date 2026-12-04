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


def _client():
    return TestClient(app, raise_server_exceptions=False)


def test_wrong_token_is_refused(monkeypatch):
    monkeypatch.setenv("CAMERA_DASH_API_TOKEN", "s3cret")
    monkeypatch.delenv("CAMERA_DASH_AUTH_DISABLED", raising=False)
    r = _client().get("/api/plugins", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401


def test_valid_token_passes_auth(monkeypatch):
    monkeypatch.setenv("CAMERA_DASH_API_TOKEN", "s3cret")
    monkeypatch.delenv("CAMERA_DASH_AUTH_DISABLED", raising=False)
    for headers in ({"Authorization": "Bearer s3cret"}, {"X-API-Token": "s3cret"}):
        r = _client().get("/api/plugins", headers=headers)
        assert r.status_code not in (401, 403)


def test_explicit_opt_out_disables_auth(monkeypatch):
    monkeypatch.delenv("CAMERA_DASH_API_TOKEN", raising=False)
    monkeypatch.setenv("CAMERA_DASH_AUTH_DISABLED", "1")
    assert _client().get("/api/plugins").status_code not in (401, 403)
