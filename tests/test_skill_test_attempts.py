"""Skill test attempt API auth gate and DTO validation — no live database."""

from __future__ import annotations

import asyncio
import os
import sys
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://careercoach:careercoach@127.0.0.1:5432/careercoach_test",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key")

try:
    import asyncpg  # noqa: F401
except ModuleNotFoundError:
    sys.modules["asyncpg"] = MagicMock()

from backend.app.dto.student import SkillTestAttemptCreate
from backend.app.main import app

_ATTEMPTS = "/students/profile/skill-test-attempts"
_VALID_BODY = {
    "correct_count": 9,
    "total_questions": 15,
    "percentage": 60,
    "weak_areas": ["Quantitative"],
}


def _unauthenticated(method: str, path: str, json: dict | None = None):
    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, json=json)

    return asyncio.run(_call())


def test_skill_test_attempts_unauthenticated_returns_401():
    listed = _unauthenticated("GET", _ATTEMPTS)
    created = _unauthenticated("POST", _ATTEMPTS, json=_VALID_BODY)
    assert listed.status_code == 401
    assert created.status_code == 401


def test_skill_test_attempts_item_routes_unauthenticated_return_401():
    item_path = f"{_ATTEMPTS}/{uuid4()}"
    fetched = _unauthenticated("GET", item_path)
    patched = _unauthenticated("PATCH", item_path, json={"percentage": 80})
    deleted = _unauthenticated("DELETE", item_path)
    assert fetched.status_code == 401
    assert patched.status_code == 405
    assert deleted.status_code == 405


def test_skill_test_attempt_create_dto_rejects_out_of_range_scores():
    with pytest.raises(ValidationError):
        SkillTestAttemptCreate.model_validate(
            {
                "correct_count": 16,
                "total_questions": 15,
                "percentage": 60,
            }
        )
    with pytest.raises(ValidationError):
        SkillTestAttemptCreate.model_validate(
            {
                "correct_count": 9,
                "total_questions": 15,
                "percentage": 1000,
            }
        )


def test_skill_test_attempt_create_dto_requires_counts_and_percentage():
    with pytest.raises(ValidationError) as missing:
        SkillTestAttemptCreate.model_validate({})
    names = {err["loc"][0] for err in missing.value.errors()}
    assert names == {"correct_count", "total_questions", "percentage"}

    with pytest.raises(ValidationError):
        SkillTestAttemptCreate.model_validate(
            {
                "correct_count": "many",
                "total_questions": 15,
                "percentage": 60,
            }
        )


def test_skill_test_attempt_create_dto_defaults_weak_areas():
    payload = SkillTestAttemptCreate(
        correct_count=9,
        total_questions=15,
        percentage=60,
    )
    assert payload.weak_areas == []
    assert payload.percentage == Decimal("60")
