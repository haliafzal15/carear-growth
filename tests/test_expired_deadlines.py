"""Expired university & scholarship deadline handling — DTO, router, and SSR."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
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

from backend.app.core.security import get_optional_user
from backend.app.db import get_db
from backend.app.dto.university import ScholarshipOut
from backend.app.main import app


class _FakeResult:
    def __init__(self, scalar=None, scalars_list=None, all_rows=None):
        self._scalar = scalar
        self._scalars = scalars_list if scalars_list is not None else []
        self._all = all_rows if all_rows is not None else []

    def scalar_one_or_none(self):
        return self._scalar

    def scalars(self):
        return SimpleNamespace(all=lambda: list(self._scalars))

    def all(self):
        return list(self._all)


class _FakeAsyncSession:
    def __init__(self, results):
        self._results = list(results)

    async def execute(self, _stmt):
        return self._results.pop(0) if self._results else _FakeResult()


def _make_uni(uni_id=None, name="Oxford University"):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uni_id or uuid4(),
        name=name,
        logo_url=None,
        website_url="https://ox.ac.uk",
        country="United Kingdom",
        state=None,
        description="Historic university.",
        international_ranking=3,
        scholarships_available=True,
        min_budget=Decimal("10000"),
        max_budget=Decimal("30000"),
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def _make_scholarship(uni_id, title="Past Merit Award", deadline=None, start_date=None):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uuid4(),
        university_id=uni_id,
        program_id=None,
        title=title,
        description="Merit award.",
        amount=Decimal("5000"),
        start_date=start_date,
        end_date=deadline,
        deadline=deadline,
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def test_scholarship_out_marks_past_deadlines_and_rolling():
    past = date.today() - timedelta(days=10)
    future = date.today() + timedelta(days=30)
    now = datetime.now(timezone.utc)

    expired = ScholarshipOut(
        id=uuid4(),
        university_id=uuid4(),
        title="Expired Award",
        end_date=past,
        created_at=now,
        updated_at=now,
    )
    assert expired.deadline_passed is True
    assert expired.timeframe.startswith("Deadline over")

    open_award = ScholarshipOut(
        id=uuid4(),
        university_id=uuid4(),
        title="Open Award",
        end_date=future,
        created_at=now,
        updated_at=now,
    )
    assert open_award.deadline_passed is False
    assert "Valid until" in open_award.timeframe

    rolling = ScholarshipOut(
        id=uuid4(),
        university_id=uuid4(),
        title="Rolling Award",
        created_at=now,
        updated_at=now,
    )
    assert rolling.deadline_passed is False
    assert rolling.timeframe == "Open / Rolling"


def test_list_and_detail_universities_surface_deadline_over_instead_of_404():
    uni = _make_uni()
    past = date.today() - timedelta(days=5)
    expired_sch = _make_scholarship(uni.id, deadline=past)

    list_db = _FakeAsyncSession([
        _FakeResult(all_rows=[(uni, Decimal("20000"), None, None, past, True, False)])
    ])
    detail_db = _FakeAsyncSession([
        _FakeResult(scalar=uni),
        _FakeResult(scalar=Decimal("20000")),
        _FakeResult(scalars_list=[]),
        _FakeResult(scalars_list=[expired_sch]),
    ])

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            app.dependency_overrides[get_db] = lambda: list_db
            try:
                list_resp = await client.get("/universities")
            finally:
                app.dependency_overrides.clear()

            assert list_resp.status_code == 200
            items = list_resp.json()
            assert len(items) == 1
            assert items[0]["scholarship_deadline_passed"] is True
            assert items[0]["scholarships_available"] is False
            assert "Deadline over" in items[0]["scholarship_timeframe"]

            app.dependency_overrides[get_db] = lambda: detail_db
            try:
                detail_resp = await client.get(f"/universities/{uni.id}")
            finally:
                app.dependency_overrides.clear()

            assert detail_resp.status_code == 200
            detail = detail_resp.json()
            assert detail["scholarship_deadline_passed"] is True
            assert detail["scholarships"][0]["deadline_passed"] is True
            assert detail["scholarships"][0]["timeframe"].startswith("Deadline over")

    asyncio.run(_run())


def test_ssr_universities_and_detail_render_deadline_over_badge():
    uni = _make_uni()
    past = date.today() - timedelta(days=5)
    expired_sch = _make_scholarship(uni.id, deadline=past)
    user = SimpleNamespace(id=uuid4(), username="student", full_name="Student User", email="s@example.com")

    ssr_list_db = _FakeAsyncSession([
        _FakeResult(all_rows=[(uni, Decimal("20000"), None, None, past, True, False)]),
        _FakeResult(all_rows=[("United Kingdom",)]),
        _FakeResult(all_rows=[("Computer Science",)]),
    ])
    ssr_detail_db = _FakeAsyncSession([
        _FakeResult(scalar=uni),
        _FakeResult(scalar=Decimal("20000")),
        _FakeResult(scalars_list=[]),
        _FakeResult(scalars_list=[expired_sch]),
    ])

    async def _override_user():
        return user

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            app.dependency_overrides[get_optional_user] = _override_user
            app.dependency_overrides[get_db] = lambda: ssr_list_db
            try:
                page = await client.get("/app/universities")
            finally:
                app.dependency_overrides.clear()

            assert page.status_code == 200
            assert "Deadline over" in page.text

            app.dependency_overrides[get_optional_user] = _override_user
            app.dependency_overrides[get_db] = lambda: ssr_detail_db
            try:
                detail_page = await client.get(f"/app/universities/{uni.id}")
            finally:
                app.dependency_overrides.clear()

            assert detail_page.status_code == 200
            assert "Deadline over" in detail_page.text
            assert 'data-deadline-passed="1"' in detail_page.text
            assert "Jan 2026" not in detail_page.text
            assert "Dec 2027" not in detail_page.text

    asyncio.run(_run())
