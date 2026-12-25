import secrets
from typing import Optional

from fastapi import HTTPException, Request, WebSocket, status

from backend.config import settings

# Random per-session token generated on every backend startup
SESSION_TOKEN: str = secrets.token_urlsafe(32)


def is_origin_allowed(origin: Optional[str]) -> bool:
    """Allow local non-browser clients (no Origin), file://, and configured origins only."""
    if not origin or origin in ("null", "file://"):
        return True
    return origin in settings.allowed_origins


def verify_http_request(request: Request) -> None:
    """Validate Origin header and X-Jarvis-Token header for HTTP endpoints."""
    origin = request.headers.get("origin")
    if not is_origin_allowed(origin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin not allowed",
        )

    token = request.headers.get("x-jarvis-token") or request.query_params.get("token")
    if not token or not secrets.compare_digest(token, SESSION_TOKEN):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing session token",
        )


def verify_websocket(ws: WebSocket) -> bool:
    """Validate Origin header and token query param for WebSocket connections."""
    origin = ws.headers.get("origin")
    if not is_origin_allowed(origin):
        return False

    token = ws.query_params.get("token") or ws.headers.get("x-jarvis-token")
    if not token or not secrets.compare_digest(token, SESSION_TOKEN):
        return False
    return True
