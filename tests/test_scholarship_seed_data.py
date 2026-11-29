"""Scholarship seed CSV deadlines + seed_catalog._date — pure Python, no database."""

from __future__ import annotations

import csv
import os
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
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

from backend.seed_catalog import _date

CSV_PATH = Path(__file__).resolve().parent.parent / "backend" / "data" / "seed" / "scholarships.csv"

# The seed deadlines are anchored on this date (the day the data was generated),
# not on date.today(), so the past/future mix stays stable as real time passes.
REFERENCE = date(2026, 10, 6)


def _rows() -> list[dict]:
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_deadlines_are_blank_or_iso_dates():
    rows = _rows()
    assert rows
    for row in rows:
        assert "deadline" in row
        if row["deadline"].strip():
            date.fromisoformat(row["deadline"])  # raises on bad format
    assert any(not r["deadline"].strip() for r in rows)  # rolling deadlines exist


def test_deadline_mix_and_no_university_fully_past():
    by_uni: dict[tuple[str, str], list[date | None]] = defaultdict(list)
    for r in _rows():
        by_uni[(r["university_name"], r["country"])].append(_date(r["deadline"]))
    all_dates = [d for ds in by_uni.values() for d in ds if d]
    assert any(d < REFERENCE for d in all_dates)
    assert any(d >= REFERENCE for d in all_dates)
    for uni, ds in by_uni.items():
        assert not all(d and d < REFERENCE for d in ds), f"{uni} has only past scholarships"


def test_date_helper():
    assert _date("2026-10-06") == date(2026, 10, 6)
    assert _date(" 2026-10-06 ") == date(2026, 10, 6)
    assert _date("") is None
    assert _date(None) is None
    assert _date("garbage") is None
