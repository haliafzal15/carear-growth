"""Router and Settings integration tests for Gemini — no live database or live Gemini needed."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import httpx

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://careercoach:careercoach@127.0.0.1:5432/careercoach_test",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key")

try:
    import asyncpg  # noqa: F401
except ModuleNotFoundError:
    sys.modules["asyncpg"] = MagicMock()

from backend.app.core.security import get_current_user
from backend.app.db import get_db
from backend.app.main import app
from backend.app.routers import chat as chat_router
from backend.app.routers import university as university_router
from backend.config import Settings
from backend.shared.ai_handler import GeminiAuthError, GeminiError, GeminiHandler


class _FakeResult:
    def __init__(self, scalar=None, scalars_list=None, all_rows=None, one_row=None):
        self._scalar = scalar
        self._scalars = scalars_list if scalars_list is not None else []
        self._all = all_rows if all_rows is not None else []
        self._one = one_row

    def scalar_one_or_none(self):
        return self._scalar

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._scalars))

    def all(self):
        return list(self._all)

    def one(self):
        return self._one


class _FakeAsyncSession:
    def __init__(self, results):
        self._results = list(results)
        self.added = []
        self.committed = False

    async def execute(self, _stmt):
        return self._results.pop(0) if self._results else _FakeResult()

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        for obj in self.added:
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()

    async def commit(self):
        self.committed = True


def _with_overrides(user, db_session, coro_fn):
    async def _override_user():
        return user

    async def _override_db():
        yield db_session

    app.dependency_overrides[get_current_user] = _override_user
    app.dependency_overrides[get_db] = _override_db
    try:
        return asyncio.run(coro_fn())
    finally:
        app.dependency_overrides.clear()


def test_settings_and_handler_read_gemini_env_vars(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@127.0.0.1:5432/db")
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    monkeypatch.setenv("GEMINI_AI_STUDIO_KEY", "gemini-unit-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.6-flash")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "gemini-3-flash-preview,gemini-3.5-flash-lite")
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", "45")

    cfg = Settings(_env_file=None)
    monkeypatch.setattr("backend.config.settings", cfg)

    handler = GeminiHandler()
    assert handler.api_key == "gemini-unit-test-key"
    assert handler.model == "gemini-3.6-flash"
    assert handler.fallback_models == ["gemini-3-flash-preview", "gemini-3.5-flash-lite"]
    assert handler.timeout == 45.0


def test_post_chat_uses_gemini_handler_and_saves_reply(monkeypatch):
    user = SimpleNamespace(id=uuid4(), is_active=True)
    db = _FakeAsyncSession([_FakeResult(scalars_list=[])])

    async def fake_generate_json(self, system, user_msg, history=None, max_tokens=6144, max_attempts=2, plain_text_ok=False):
        assert plain_text_ok is True
        return {"on_topic": True, "reply": "Explore software engineering.", "table": None}

    monkeypatch.setattr(chat_router.GeminiHandler, "generate_json", fake_generate_json)

    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/chat", json={"message": "Tell me about software engineering"})

    response = _with_overrides(user, db, _call)
    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "Explore software engineering."
    assert body["conversation_id"] is not None
    assert db.committed is True


def test_post_chat_returns_503_on_gemini_failure_without_leaking_secrets(monkeypatch):
    user = SimpleNamespace(id=uuid4(), is_active=True)
    db = _FakeAsyncSession([_FakeResult(scalars_list=[])])

    async def failing_generate_json(self, *_args, **_kwargs):
        raise GeminiAuthError("Gemini authentication failed")

    monkeypatch.setattr(chat_router.GeminiHandler, "generate_json", failing_generate_json)

    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/chat", json={"message": "Tell me about computer science"})

    response = _with_overrides(user, db, _call)
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "AQ." not in detail


def test_recommended_universities_wires_gemini_and_maps_errors(monkeypatch):
    user = SimpleNamespace(id=uuid4(), is_active=True)
    profile = SimpleNamespace(
        id=uuid4(),
        user_id=user.id,
        preferred_field="Computer Science",
        preferred_degree_level="Masters",
        gpa=3.8,
        gpa_scale=4.0,
        annual_budget_min=10000,
        annual_budget_max=30000,
        preferred_countries=["Germany"],
        nationality="Pakistan",
    )
    now = datetime.now(timezone.utc)
    uni = SimpleNamespace(
        id=uuid4(),
        name="Technical University of Munich",
        logo_url=None,
        website_url="https://tum.de",
        country="Germany",
        state="Bavaria",
        description="Strong engineering university.",
        international_ranking=30,
        scholarships_available=True,
        min_budget=0,
        max_budget=3000,
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )

    db_ok = _FakeAsyncSession([
        _FakeResult(scalar=profile),
        _FakeResult(scalars_list=[]),
        _FakeResult(scalars_list=[uni]),
        _FakeResult(scalars_list=[]),
        _FakeResult(scalars_list=[]),
        _FakeResult(all_rows=[]),
        _FakeResult(all_rows=[]),
    ])

    async def ok_generate_json(self, system, user_prompt, max_tokens=6144, **_kwargs):
        assert max_tokens == 1600
        return {"recommendations": [{"university_id": str(uni.id), "reason": "Great fit"}]}

    monkeypatch.setattr(university_router.GeminiHandler, "generate_json", ok_generate_json)

    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/universities/recommended")

    ok_resp = _with_overrides(user, db_ok, _call)
    assert ok_resp.status_code == 200
    assert ok_resp.json()[0]["name"] == "Technical University of Munich"

    db_err = _FakeAsyncSession([
        _FakeResult(scalar=profile),
        _FakeResult(scalars_list=[]),
        _FakeResult(scalars_list=[uni]),
        _FakeResult(scalars_list=[]),
        _FakeResult(scalars_list=[]),
    ])

    async def fail_generate_json(self, *_args, **_kwargs):
        raise GeminiError("Gemini down")

    monkeypatch.setattr(university_router.GeminiHandler, "generate_json", fail_generate_json)
    err_resp = _with_overrides(user, db_err, _call)
    assert err_resp.status_code == 503
