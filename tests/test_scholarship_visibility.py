"""Expired scholarships are hidden by one shared WHERE clause — no live database."""

from __future__ import annotations

import os
import sys
from datetime import date
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://careercoach:careercoach@127.0.0.1:5432/careercoach_test",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key")

try:
    import asyncpg  # noqa: F401
except ModuleNotFoundError:
    sys.modules["asyncpg"] = MagicMock()

from backend.app.models.university import scholarship_open
from backend.app.pages import date_fmt


def test_scholarship_open_hides_deleted_and_past_deadlines():
    compiled = scholarship_open().compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "scholarships.deleted_at IS NULL" in sql
    assert "coalesce(scholarships.end_date, scholarships.deadline) IS NULL OR coalesce(scholarships.end_date, scholarships.deadline) >=" in sql
    assert list(compiled.params.values()) == [date.today()]


def test_date_fmt():
    assert date_fmt(date(2026, 11, 15)) == "15 Nov 2026"
    assert date_fmt(date(2026, 10, 6)) == "6 Oct 2026"
    assert date_fmt(None) == ""
