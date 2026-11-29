from __future__ import annotations

import os
import sys
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock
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

from backend.app.dto.student import StudentProfileCreate, StudentProfileUpdate
from backend.app.dto.university import ProgramCreate, ScholarshipOut
from backend.app.dto.application import ApplicationOut


def test_gpa_below_two_rejected_in_dto():
    """No university provides a degree below 2.0 CGPA; DTO must reject GPA < 2.0."""
    with pytest.raises(ValidationError) as exc:
        StudentProfileCreate(gpa=Decimal("1.99"))
    assert "CGPA cannot be below 2.0" in str(exc.value)

    with pytest.raises(ValidationError) as exc2:
        StudentProfileUpdate(gpa=Decimal("1.50"))
    assert "CGPA cannot be below 2.0" in str(exc2.value)


def test_gpa_valid_range_accepted_in_dto():
    """GPA >= 2.0 is accepted."""
    prof = StudentProfileCreate(gpa=Decimal("2.0"))
    assert prof.gpa == Decimal("2.0")

    prof4 = StudentProfileCreate(gpa=Decimal("3.85"))
    assert prof4.gpa == Decimal("3.85")


def test_program_min_cgpa_validation():
    """Program min_cgpa cannot be below 2.0."""
    with pytest.raises(ValidationError):
        ProgramCreate(title="CS", min_cgpa=Decimal("1.8"))

    prog = ProgramCreate(title="CS", min_cgpa=Decimal("2.5"))
    assert prog.min_cgpa == Decimal("2.5")


def test_scholarship_out_populates_timeframe():
    """ScholarshipOut auto-populates dummy timeframe e.g. Valid until 2027."""
    s = ScholarshipOut(
        id="11111111-1111-1111-1111-111111111111",
        university_id="22222222-2222-2222-2222-222222222222",
        title="Merit Award",
        start_date=date(2026, 1, 1),
        end_date=date(2027, 12, 31),
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    assert s.timeframe is not None
    assert "2027" in s.timeframe
    assert "Valid from Jan 2026 until Dec 2027 (Valid until 2027)" == s.timeframe
