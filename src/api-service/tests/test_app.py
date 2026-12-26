"""API contract: v1 endpoints keep their request and response shapes. The agent is stubbed."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    from skinme import app as app_mod

    calls = {}

    def fake_run(message, session_id=None, email=None, image=None, image_mime="image/jpeg", weather=None):
        calls.update(message=message, email=email, image=image, weather=weather)
        return {"response": f"echo: {message}", "session_id": session_id or "new", "tools_used": ["get_user_profile"]}

    monkeypatch.setattr(app_mod.agent, "run", fake_run)
    c = TestClient(app_mod.app)
    c.calls = calls
    return c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_login(client):
    r = client.post("/auth/register", json={"email": "amy@example.com", "password": "secret123", "name": "Amy"})
    assert r.json()["success"] is True
    assert client.get("/auth/check-email/amy@example.com").json()["exists"] is True
    r = client.post("/auth/login", json={"email": "amy@example.com", "password": "secret123"})
    assert r.json()["success"] is True and r.json()["token"]
    assert client.post("/auth/login", json={"email": "amy@example.com", "password": "wrong"}).json()["success"] is False


def test_chat_form_contract_saves_photo_and_log(client):
    r = client.post(
        "/chat",
        data={
            "message": "hi",
            "session_id": "s9",
            "email": "amy@example.com",
            "weather": '{"temperature": 20, "humidity": 40}',
        },
        files={"image": ("face.jpg", b"\xff\xd8fakejpeg", "image/jpeg")},
    )
    body = r.json()
    assert body["response"] == "echo: hi" and body["session_id"] == "s9"
    assert client.calls["image"] == b"\xff\xd8fakejpeg" and client.calls["weather"]["temperature"] == 20
    photos = client.get("/skin-photos/amy@example.com").json()["photos"]
    assert len(photos) == 1 and photos[0]["imageUrl"].endswith(".jpg")
    img = client.get(photos[0]["imageUrl"].replace("http://testserver", ""))
    assert img.status_code == 200 and img.content == b"\xff\xd8fakejpeg"
    assert len(client.get("/chat-history/amy@example.com").json()["conversations"]) == 2


def test_chat_bad_weather_json_is_ignored(client):
    assert client.post("/chat", data={"message": "hi", "weather": "{not json"}).status_code == 200


def test_photo_note(client):
    assert client.post("/skin-photos/sess1/note", data={"date": "2026-12-01", "note": "red"}).json()["success"]


def test_photo_filename_traversal_rejected(client):
    assert client.get("/skin-photos/amy@example.com/image/..%2Fprofile.json").status_code in (400, 404)


def test_calendar(client):
    events = [{"date": "2026-12-25", "title": "Ski trip"}]
    assert client.post("/calendar/save", json={"session_id": "s1", "events": events}).json()["success"]
    assert client.get("/calendar/load/s1").json()["events"] == events
    assert client.post("/calendar/save", json={"events": []}).json()["success"] is False


def test_weather_advice(client):
    r = client.post(
        "/weather/skincare-advice",
        json={"temperature": 32, "humidity": 85, "uv_index": 9, "weather_condition": "Sunny"},
    )
    assert r.status_code == 200 and r.json()["advice"]


def test_analyze_photo_endpoint(client, monkeypatch):
    fake = {"image_quality": {"usable": True, "issues": []}, "dark_circles": {"severity": 1}}
    monkeypatch.setattr(
        "skinme.tools.photos.analyze_photo_bytes", lambda img, mime, focus=None, language="English": fake
    )
    r = client.post(
        "/analyze-photo", data={"email": "amy@example.com"}, files={"image": ("f.png", b"\x89PNG", "image/png")}
    )
    assert r.json()["report"] == fake and r.json()["saved"] is True
