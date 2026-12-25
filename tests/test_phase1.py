from fastapi.testclient import TestClient

from backend.security import SESSION_TOKEN
from backend.server import app


def test_health_is_public():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}


def test_status_rejects_missing_token():
    with TestClient(app) as client:
        r = client.get("/api/status")
        assert r.status_code == 401


def test_status_rejects_bad_origin():
    with TestClient(app) as client:
        r = client.get(
            "/api/status",
            headers={
                "Origin": "https://evil.example.com",
                "X-Jarvis-Token": SESSION_TOKEN,
            },
        )
        assert r.status_code == 403


def test_status_and_command_with_valid_token():
    headers = {"X-Jarvis-Token": SESSION_TOKEN}
    with TestClient(app) as client:
        r = client.get("/api/status", headers=headers)
        assert r.status_code == 200
        assert "status" in r.json()

        cmd = client.post(
            "/api/command",
            headers=headers,
            json={"command": "jarvis what time is it?", "source": "TEST", "speak": False},
        )
        assert cmd.status_code == 200
        assert "yes sir" in cmd.json()["reply"].lower()
        assert "currently" in cmd.json()["reply"].lower()


def test_websocket_rejects_unauthorized():
    with TestClient(app) as client:
        try:
            with client.websocket_connect("/ws?token=wrong-token") as ws:
                ws.receive_json()
                assert False, "Should have rejected invalid token"
        except Exception:
            pass


def test_websocket_streams_snapshot_and_command():
    with TestClient(app) as client:
        with client.websocket_connect(f"/ws?token={SESSION_TOKEN}") as ws:
            initial = ws.receive_json()
            assert initial["type"] == "snapshot"
            ws.send_json({"command": "jarvis what date is it?", "source": "WS_TEST", "speak": False})
            messages = [ws.receive_json() for _ in range(4)]
            assert any(m["type"] == "entry" and m["data"]["role"] == "jarvis" for m in messages)
