from __future__ import annotations

import os
import sys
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

from backend.app.dto.auth import RegisterRequest
from backend.app.dto.student import StudentProfileCreate


def _register(full_name: str):
    return RegisterRequest(
        username="testuser",
        full_name=full_name,
        email="test@example.com",
        password="password123",
    )


def test_full_name_with_digits_rejected():
    with pytest.raises(ValidationError) as exc:
        _register("John123")
    assert "alphabets only" in str(exc.value)


def test_full_name_with_symbols_rejected():
    with pytest.raises(ValidationError) as exc:
        _register("John@Doe")
    assert "alphabets only" in str(exc.value)


def test_full_name_alphabets_accepted():
    req = _register("Mary-Jane O'Connor")
    assert req.full_name == "Mary-Jane O'Connor"


def test_country_and_nationality_with_digits_rejected():
    with pytest.raises(ValidationError):
        StudentProfileCreate(country="Pak1stan")
    with pytest.raises(ValidationError):
        StudentProfileCreate(nationality="Pakistan1")


def test_country_and_nationality_alphabets_accepted():
    profile = StudentProfileCreate(country="Pakistan", nationality="Pakistani")
    assert profile.country == "Pakistan"
    assert profile.nationality == "Pakistani"


def test_graduation_year_out_of_range_rejected():
    with pytest.raises(ValidationError):
        StudentProfileCreate(graduation_year=1800)
    with pytest.raises(ValidationError):
        StudentProfileCreate(graduation_year=2200)


def test_graduation_year_valid_accepted():
    profile = StudentProfileCreate(graduation_year=2027)
    assert profile.graduation_year == 2027


def test_graduation_year_non_numeric_rejected():
    with pytest.raises(ValidationError):
        StudentProfileCreate(graduation_year="20AB")
