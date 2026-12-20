import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


async def fake_stream(_message):
    for t in ("Hello", ", world", "!"):
        yield t


def test_health():
    assert TestClient(app).get("/health").json()["status"] == "ok"


def test_chat_streams_sse_json():
    with patch("app.chat.stream_reply", side_effect=fake_stream):
        r = TestClient(app).post("/chat", json={"message": "hi"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events, deltas = [], []
    for block in r.text.strip().split("\n\n"):
        name, _, data = block.partition("\n")
        events.append(name.removeprefix("event: "))
        payload = json.loads(data.removeprefix("data: "))
        if name == "event: token":
            deltas.append(payload["delta"])
    assert events == ["meta", "token", "token", "token", "done"]
    assert "".join(deltas) == "Hello, world!"


def test_empty_message_rejected():
    assert TestClient(app).post("/chat", json={"message": ""}).status_code == 422
