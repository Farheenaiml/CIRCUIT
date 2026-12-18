import asyncio
from dataclasses import replace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.contracts.assistant import ChatRequest
from app.core.errors import register_error_handlers
from app.services import assistant, groq


def test_assistant_includes_active_page_context_and_conversation(
    monkeypatch, allow_loopback_test_client_sockets
):
    captured = {}

    async def fake_complete(messages):
        captured["messages"] = messages
        return "The selected page shows one uploaded dataset."

    monkeypatch.setattr(assistant, "complete", fake_complete)
    request = ChatRequest(
        message="What am I looking at?",
        page_path="/datasets/DS-UPLOADED",
        screen_context="Dataset details: 400 rows",
        history=[{"role": "user", "content": "Hello"}],
    )
    response = asyncio.run(assistant.chat(request))
    assert response.answer == "The selected page shows one uploaded dataset."
    assert captured["messages"][-2]["content"] == "Hello"
    assert "/datasets/DS-UPLOADED" in captured["messages"][-1]["content"]
    assert "Dataset details: 400 rows" in captured["messages"][-1]["content"]
    assert "What am I looking at?" in captured["messages"][-1]["content"]


def test_groq_completion_uses_backend_key_and_model(
    monkeypatch, allow_loopback_test_client_sockets
):
    captured = {}

    class FakeResponse:
        status_code = 200
        is_error = False

        @staticmethod
        def json():
            return {"choices": [{"message": {"content": "  A grounded answer.  "}}]}

    class FakeClient:
        def __init__(self, timeout):
            assert timeout == 60

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, headers, json):
            captured.update(url=url, headers=headers, payload=json)
            return FakeResponse()

    monkeypatch.setattr(groq, "settings", replace(groq.settings, groq_api_key="test-key", groq_model="test-model"))
    monkeypatch.setattr(groq.httpx, "AsyncClient", FakeClient)
    result = asyncio.run(groq.complete([{"role": "user", "content": "Hi"}]))
    assert result == "A grounded answer."
    assert captured["url"].endswith("/chat/completions")
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert captured["payload"]["model"] == "test-model"


def test_chat_endpoint_reports_missing_groq_key_without_fallback(
    monkeypatch, allow_loopback_test_client_sockets
):
    monkeypatch.setattr(groq, "settings", replace(groq.settings, groq_api_key=None))
    application = FastAPI()
    application.include_router(assistant.router, prefix="/api")
    register_error_handlers(application)

    with TestClient(application) as client:
        response = client.post("/api/assistant/chat", json={"message": "Explain this page"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "groq_unavailable"
