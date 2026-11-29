"""Profile page helpers that need no database."""

from __future__ import annotations

import os
import sys
from decimal import Decimal
from unittest.mock import MagicMock

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://careercoach:careercoach@127.0.0.1:5432/careercoach_test",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key")

try:
    import asyncpg  # noqa: F401
except ModuleNotFoundError:
    sys.modules["asyncpg"] = MagicMock()

from backend.app.models.student import JobType
from backend.app.page_profile import SECTIONS, _PAGE_SQL, _row_data


def test_row_data_keeps_decimal_text_and_maps_job_type():
    data = _row_data('{"gpa": 3.40, "job_type": "FULL_TIME"}')
    assert str(data["gpa"]) == "3.40" and isinstance(data["gpa"], Decimal)
    assert data["job_type"] is JobType.FULL_TIME


def test_page_query_covers_every_section_in_a_single_statement():
    sql = str(_PAGE_SQL)
    for section in SECTIONS:
        assert f"'{section['key']}'" in sql
    assert "'profile'" in sql and "'latest'" in sql
