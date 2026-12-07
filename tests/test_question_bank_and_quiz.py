"""Static question bank, skill quiz latency/DB wiring, progress UI, and chat optimizations."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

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
from backend.app.models.question_bank import QuestionBank
from backend.app.models.student import ProficiencyLevel
from backend.app.routers import chat as chat_router
from backend.seed_question_bank import seed_question_bank


def _run_with_sqlite_bank(coro_fn):
    async def _runner():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(QuestionBank.__table__.create)
        Session = sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        async with Session() as session:
            result = await coro_fn(session)
        await engine.dispose()
        return result

    return asyncio.run(_runner())


def test_seed_question_bank_is_idempotent_and_retrieves_quotas():
    async def _check(session: AsyncSession):
        first_added = await seed_question_bank(session)
        await session.commit()
        second_added = await seed_question_bank(session)
        assert first_added >= 20
        assert second_added == 0

        aptitude = await chat_router.load_static_aptitude_questions(
            session, {"quantitative": 2, "general_knowledge": 2, "verbal_english": 1}
        )
        assert len(aptitude) == 5
        sections = [q.section for q in aptitude]
        assert sections.count("quantitative") == 2
        assert sections.count("general_knowledge") == 2
        assert sections.count("verbal_english") == 1

        skills = [
            SimpleNamespace(skill_name="python", proficiency_level=ProficiencyLevel.INTERMEDIATE),
            SimpleNamespace(skill_name="SQL", proficiency_level=ProficiencyLevel.ADVANCED),
        ]
        skill_qs = await chat_router.load_static_skill_questions(session, skills, max_count=5)
        assert len(skill_qs) == 5
        assert all(q.section in {"python", "SQL"} for q in skill_qs)

    _run_with_sqlite_bank(_check)


def test_skill_quiz_uses_static_bank_to_reduce_gemini_calls(monkeypatch):
    user = SimpleNamespace(id=uuid4(), is_active=True)
    profile = SimpleNamespace(id=uuid4(), user_id=user.id)
    skills = [
        SimpleNamespace(skill_name="Python", proficiency_level=ProficiencyLevel.INTERMEDIATE),
        SimpleNamespace(skill_name="SQL", proficiency_level=ProficiencyLevel.ADVANCED),
    ]

    gemini_calls = {"count": 0}

    async def fake_generate_json(self, system, user_prompt, history=None, max_tokens=2048, **_kwargs):
        gemini_calls["count"] += 1
        return {
            "questions": [
                {
                    "skill": "Python" if i % 2 == 0 else "SQL",
                    "q": f"AI skill question {i}",
                    "options": ["A", "B", "C", "D"],
                    "correct": 0,
                }
                for i in range(5)
            ]
        }

    monkeypatch.setattr(chat_router.GeminiHandler, "generate_json", fake_generate_json)

    async def _check(session: AsyncSession):
        await seed_question_bank(session)
        await session.commit()

        class _QuizSession:
            def __init__(self, bank_session: AsyncSession):
                self._bank_session = bank_session
                self._calls = 0

            async def execute(self, stmt):
                self._calls += 1
                if self._calls == 1:
                    return SimpleNamespace(scalar_one_or_none=lambda: profile)
                if self._calls == 2:
                    return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: skills))
                return await self._bank_session.execute(stmt)

        async def _override_user():
            return user

        async def _override_db():
            yield _QuizSession(session)

        app.dependency_overrides[get_current_user] = _override_user
        app.dependency_overrides[get_db] = _override_db
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post("/chat/skill-quiz", json={})
        finally:
            app.dependency_overrides.clear()

        assert resp.status_code == 200
        body = resp.json()
        assert len(body["questions"]) == 15
        # Static bank supplied 5 aptitude + 5 skill questions -> only 1 Gemini call needed!
        assert gemini_calls["count"] == 1

    _run_with_sqlite_bank(_check)


def test_chat_greeting_short_circuits_catalog_and_gemini(monkeypatch):
    user = SimpleNamespace(id=uuid4(), is_active=True)

    class _StrictSession:
        def __init__(self):
            self.added = []
            self.committed = False

        async def execute(self, _stmt):
            raise AssertionError("Greeting should not execute catalog queries")

        def add(self, obj):
            self.added.append(obj)

        async def flush(self):
            for obj in self.added:
                if getattr(obj, "id", None) is None:
                    obj.id = uuid4()

        async def commit(self):
            self.committed = True

    async def fail_if_called(*_args, **_kwargs):
        raise AssertionError("Gemini should not be called for a plain greeting")

    monkeypatch.setattr(chat_router.GeminiHandler, "generate_json", fail_if_called)

    async def _run():
        db = _StrictSession()
        app.dependency_overrides[get_current_user] = lambda: user
        app.dependency_overrides[get_db] = lambda: db
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post("/chat", json={"message": "hello"})
        finally:
            app.dependency_overrides.clear()

        assert resp.status_code == 200
        assert resp.json()["reply"] == chat_router.GREETING_REPLY
        assert db.committed is True

    asyncio.run(_run())


def test_skill_verification_progress_and_timeout_states_present():
    root = Path(__file__).resolve().parents[1] / "backend"
    html = (root / "templates" / "skill_verification.html").read_text(encoding="utf-8")
    js = (root / "web" / "js" / "skill_verification.js").read_text(encoding="utf-8")

    for label in ("Collecting data", "AI analyzing", "Test creating", "in progress"):
        assert label in html
        assert label in js

    assert "loading-placeholders" in html
    assert "AbortController" in js
    assert "clearLoadingTimers" in js
    assert "Test generation timed out" in js
