"""API tests: real routes and services, in-memory database, faked graph and model."""
import json

import httpx
import pytest

from app.api.deps import get_db
from app.main import app
from app.services import message_service


@pytest.fixture
async def client(db):
    app.dependency_overrides[get_db] = lambda: db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
async def user_id(client):
    response = await client.post("/auth/register", json={"name": "T", "email": "t@example.com", "password": "secret123"})
    return response.json()["id"]


@pytest.fixture
async def chat_id(client, user_id):
    return (await client.post("/chat/create", json={"user_id": user_id})).json()["id"]


def parse_events(body):
    events = []
    for block in body.strip().split("\n\n"):
        name, data = block.split("\n", 1)
        events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


async def test_wrong_password_is_rejected(client, user_id):
    response = await client.post("/auth/login", json={"email": "t@example.com", "password": "wrong"})
    assert response.status_code == 401


async def test_chat_cannot_be_created_for_an_unknown_user(client):
    response = await client.post("/chat/create", json={"user_id": "nobody"})
    assert response.status_code == 404


async def test_another_user_cannot_open_the_chat(client, chat_id):
    response = await client.get(f"/chat/{chat_id}", params={"user_id": "intruder"})
    assert response.status_code == 401


async def test_stream_sends_tokens_then_saves_the_reply(client, user_id, chat_id, monkeypatch, fake_llm):
    async def fake_workflow(state):
        yield "token", {"text": "Hel"}
        yield "token", {"text": "lo"}
        yield "result", {"answer": "Hello", "confidence": 90, "final_verdict": "PASS"}

    monkeypatch.setattr(message_service, "stream_rag_workflow", fake_workflow)
    monkeypatch.setattr(message_service, "get_llm_service", lambda: fake_llm)

    response = await client.post(f"/chat/{chat_id}/message/stream", json={"user_id": user_id, "content": "hi"})

    events = parse_events(response.text)
    assert [name for name, _ in events] == ["token", "token", "done"]
    assert events[-1][1]["answer"] == "Hello"
    saved = (await client.get(f"/chat/{chat_id}", params={"user_id": user_id})).json()
    assert [m["content"] for m in saved["messages"]] == ["hi", "Hello"]


async def test_stream_reports_a_failure_as_an_error_event(client, user_id, chat_id, monkeypatch):
    async def broken_workflow(state):
        raise RuntimeError("boom")
        yield

    monkeypatch.setattr(message_service, "stream_rag_workflow", broken_workflow)
    response = await client.post(f"/chat/{chat_id}/message/stream", json={"user_id": user_id, "content": "hi"})
    assert parse_events(response.text) == [("error", {"detail": "Internal server error"})]
