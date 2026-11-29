"""POST /chat/skill-quiz auth gate — no live Gemini, no live database."""

from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import MagicMock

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

from backend.app.main import app
from backend.app.routers.chat import _parse_quiz_questions, _parse_skill_questions


def _quiz_item(section: str, index: int) -> dict:
    return {
        "section": section,
        "q": f"{section} question {index}",
        "options": ["a", "b", "c", "d"],
        "correct": 0,
    }


def test_parse_quiz_questions_caps_to_quota():
    raw = {
        "questions": (
            [_quiz_item("quantitative", i) for i in range(6)]
            + [_quiz_item("general_knowledge", i) for i in range(5)]
            + [_quiz_item("verbal", i) for i in range(4)]
        )
    }
    parsed = _parse_quiz_questions(raw)
    counts = {key: 0 for key in ("quantitative", "general_knowledge", "verbal_english")}
    for item in parsed:
        counts[item.section] += 1
    assert counts["quantitative"] == 2
    assert counts["general_knowledge"] == 2
    assert counts["verbal_english"] == 1
    assert len(parsed) == 5


def test_parse_skill_questions_drops_items_without_four_options():
    good = {"skill": "Python", "q": "What is a list?", "options": ["a", "b", "c", "d"], "correct": 1}
    bad = {"skill": "Python", "q": "Too few options", "options": ["a", "b", "c"], "correct": 0}
    parsed = _parse_skill_questions({"questions": [good, bad]})
    assert [item.q for item in parsed] == ["What is a list?"]
    assert parsed[0].section == "Python"


def test_skill_quiz_unauthenticated_returns_401():
    async def _post():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            bare = await client.post("/chat/skill-quiz")
            with_json = await client.post("/chat/skill-quiz", json={})
            return bare, with_json

    bare, with_json = asyncio.run(_post())
    assert bare.status_code == 401
    assert with_json.status_code == 401
