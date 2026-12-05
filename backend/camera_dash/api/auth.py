"""API authentication (CAMDASH-1).

Every ``/api`` route requires the shared secret in ``CAMERA_DASH_API_TOKEN``,
sent as ``Authorization: Bearer <token>`` or ``X-API-Token: <token>``.

Safe by default: with no token configured, protected routes answer 401.
Local development may opt out explicitly with ``CAMERA_DASH_AUTH_DISABLED=1``.
"""

from __future__ import annotations

import hmac
import os

from fastapi import HTTPException, status
from fastapi.requests import HTTPConnection

TOKEN_ENV = "CAMERA_DASH_API_TOKEN"
DISABLED_ENV = "CAMERA_DASH_AUTH_DISABLED"


def _auth_disabled() -> bool:
    return os.environ.get(DISABLED_ENV, "").strip().lower() in ("1", "true", "yes")


def _presented_token(conn: HTTPConnection) -> str:
    header = conn.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() == "bearer" and value.strip():
        return value.strip()
    return conn.headers.get("x-api-token", "").strip()


async def require_auth(conn: HTTPConnection) -> None:
    """Dependency for HTTP and WebSocket routes; raises 401 when not authorised."""
    if _auth_disabled():
        return
    expected = os.environ.get(TOKEN_ENV, "").strip()
    if not expected:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            f"API token not configured: set {TOKEN_ENV} (or {DISABLED_ENV}=1 for local dev)",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not hmac.compare_digest(_presented_token(conn).encode(), expected.encode()):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "missing or invalid API token",
            headers={"WWW-Authenticate": "Bearer"},
        )
