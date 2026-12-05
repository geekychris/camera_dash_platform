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


def test_websocket_without_token_is_rejected(monkeypatch):
    from starlette.websockets import WebSocketDisconnect

    monkeypatch.delenv("CAMERA_DASH_API_TOKEN", raising=False)
    monkeypatch.delenv("CAMERA_DASH_AUTH_DISABLED", raising=False)
    client = TestClient(app, raise_server_exceptions=False)
    for path in ("/api/radiometric/cam1", "/api/depth/cam1"):
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(path):
                pass


def test_sse_without_token_is_refused(monkeypatch):
    monkeypatch.delenv("CAMERA_DASH_API_TOKEN", raising=False)
    monkeypatch.delenv("CAMERA_DASH_AUTH_DISABLED", raising=False)
    assert _client().get("/api/events/stream").status_code == 401


def test_mcp_client_sends_token(monkeypatch):
    pytest.importorskip("mcp")
    from camera_dash import mcp_server

    monkeypatch.setenv("CAMERA_DASH_API_TOKEN", "s3cret")
    assert mcp_server._client().headers["authorization"] == "Bearer s3cret"


def test_cli_install_requires_token(monkeypatch):
    from click.testing import CliRunner

    from camera_dash.cli import main

    monkeypatch.delenv("CAMERA_DASH_API_TOKEN", raising=False)
    monkeypatch.delenv("CAMERA_DASH_AUTH_DISABLED", raising=False)
    res = CliRunner().invoke(main, ["install-pipeline", "--all"])
    assert res.exit_code != 0
    assert "CAMERA_DASH_API_TOKEN" in res.output


def test_compose_is_non_root_and_maps_only_video_devices():
    import pathlib

    import yaml

    root = pathlib.Path(__file__).resolve().parents[2]
    base = yaml.safe_load((root / "docker-compose.yml").read_text())
    cams = yaml.safe_load((root / "docker-compose.linux-cameras.yml").read_text())
    backend = base["services"]["backend"]
    assert not str(backend["user"]).startswith(("0", "root"))
    devices = backend.get("devices", []) + cams["services"]["backend"]["devices"]
    assert devices
    for d in devices:
        assert d.split(":")[0].startswith("/dev/video"), d
    assert "/dev:/dev" not in [str(v) for v in backend.get("volumes", [])]
