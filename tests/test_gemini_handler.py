"""GeminiHandler HTTP contract, fallback chain, retry, and fast-fail tests — no live Gemini needed."""

import asyncio
import json

import httpx
import pytest

from backend.shared.ai_handler import gemini_handler
from backend.shared.ai_handler.gemini_handler import (
    GeminiAuthError,
    GeminiBadRequestError,
    GeminiError,
    GeminiHandler,
    GeminiModelUnavailableError,
)


@pytest.fixture(autouse=True)
def no_retry_backoff(monkeypatch):
    async def instant_sleep(_seconds):
        return None

    monkeypatch.setattr(gemini_handler.asyncio, "sleep", instant_sleep)


def test_generate_json_falls_back_to_next_model_on_503_or_429():
    seen_urls: list[str] = []
    seen_bodies: list[dict] = []

    def handler_fn(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        seen_bodies.append(json.loads(request.content))
        assert request.headers["x-goog-api-key"] == "test-gemini-key"
        if "gemini-3.6-flash" in str(request.url):
            return httpx.Response(503, json={"error": {"message": "High demand"}})
        if "gemini-3-flash-preview" in str(request.url):
            return httpx.Response(429, json={"error": {"message": "Quota exceeded"}})
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": '{"ok": true, "model": "fallback"}'}]}}
                ]
            },
        )

    client = GeminiHandler(
        api_key="test-gemini-key",
        model="gemini-3.6-flash",
        fallback_models=["gemini-3-flash-preview", "gemini-3.5-flash-lite"],
        timeout=30.0,
        transport=httpx.MockTransport(handler_fn),
    )

    result = asyncio.run(
        client.generate_json(
            "system prompt",
            "user question",
            history=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}],
            max_tokens=512,
        )
    )

    assert result == {"ok": True, "model": "fallback"}
    assert len(seen_urls) == 3
    assert seen_urls[0].endswith("/gemini-3.6-flash:generateContent")
    assert seen_urls[1].endswith("/gemini-3-flash-preview:generateContent")
    assert seen_urls[2].endswith("/gemini-3.5-flash-lite:generateContent")
    assert seen_bodies[0]["systemInstruction"] == {"parts": [{"text": "system prompt"}]}
    assert seen_bodies[0]["contents"] == [
        {"role": "user", "parts": [{"text": "hi"}]},
        {"role": "model", "parts": [{"text": "hello"}]},
        {"role": "user", "parts": [{"text": "user question"}]},
    ]
    assert seen_bodies[0]["generationConfig"]["responseMimeType"] == "application/json"


def test_generate_json_fails_fast_on_auth_error_without_trying_fallbacks():
    calls = {"count": 0}

    def handler_fn(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(401, json={"error": {"message": "Invalid API key."}})

    client = GeminiHandler(
        api_key="bad-key",
        model="gemini-3.6-flash",
        fallback_models=["gemini-3-flash-preview", "gemini-3.5-flash-lite"],
        timeout=30.0,
        transport=httpx.MockTransport(handler_fn),
    )

    with pytest.raises(GeminiAuthError):
        asyncio.run(client.generate_json("system", "user"))

    assert calls["count"] == 1


def test_generate_json_fails_fast_on_bad_request_400():
    calls = {"count": 0}

    def handler_fn(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(400, json={"error": {"message": "Invalid argument"}})

    client = GeminiHandler(
        api_key="test-key",
        model="gemini-3.6-flash",
        fallback_models=["gemini-3-flash-preview"],
        timeout=30.0,
        transport=httpx.MockTransport(handler_fn),
    )

    with pytest.raises(GeminiBadRequestError):
        asyncio.run(client.generate_json("system", "user"))

    assert calls["count"] == 1


def test_generate_json_raises_when_all_models_unavailable():
    calls = {"count": 0}

    def handler_fn(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(503, json={"error": {"message": "Overloaded"}})

    client = GeminiHandler(
        api_key="test-key",
        model="gemini-3.6-flash",
        fallback_models=["gemini-3-flash-preview"],
        timeout=30.0,
        transport=httpx.MockTransport(handler_fn),
    )

    with pytest.raises(GeminiModelUnavailableError):
        asyncio.run(client.generate_json("system", "user"))

    assert calls["count"] == 2
