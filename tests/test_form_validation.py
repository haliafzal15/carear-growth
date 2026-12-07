"""QA validation tests across platform forms: numeric-only, alphabets-only, text, and date-range guards."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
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

from backend.app.dto.student import (
    AwardCreate,
    CertificationCreate,
    EducationHistoryCreate,
    ScholarshipHistoryCreate,
    StudentProfileCreate,
    StudentSkillCreate,
    WorkExperienceCreate,
)
from backend.app.models.student import JobType, ProficiencyLevel


@pytest.mark.parametrize("bad_text", ["12345", "!@#$%", "   ", "---", "9999"])
def test_profile_and_child_text_fields_reject_random_numbers_or_symbols(bad_text: str):
    with pytest.raises(ValidationError):
        StudentProfileCreate(current_university=bad_text)
    with pytest.raises(ValidationError):
        StudentProfileCreate(degree_program=bad_text)
    with pytest.raises(ValidationError):
        StudentSkillCreate(skill_name=bad_text, proficiency_level=ProficiencyLevel.BEGINNER)
    with pytest.raises(ValidationError):
        EducationHistoryCreate(
            institution_name=bad_text,
            degree="BS",
            field_of_study="CS",
            start_date=datetime(2022, 9, 1, tzinfo=timezone.utc),
        )
    with pytest.raises(ValidationError):
        AwardCreate(
            award_name=bad_text,
            awarding_organization="Org",
            award_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        )


def test_alphabets_only_fields_reject_numbers_and_symbols():
    for bad in ("Pakistan123", "12345", "USA!", "Pak@stan"):
        with pytest.raises(ValidationError):
            StudentProfileCreate(country=bad)
        with pytest.raises(ValidationError):
            StudentProfileCreate(nationality=bad)


def test_numeric_fields_reject_non_numbers_and_invalid_ranges():
    with pytest.raises(ValidationError):
        StudentProfileCreate(gpa="abc")
    with pytest.raises(ValidationError):
        StudentProfileCreate(gpa_scale="abc")
    with pytest.raises(ValidationError):
        StudentProfileCreate(gpa_scale=Decimal("1.0"))
    with pytest.raises(ValidationError):
        StudentProfileCreate(gpa=Decimal("3.9"), gpa_scale=Decimal("3.5"))
    with pytest.raises(ValidationError):
        StudentProfileCreate(annual_budget_min=Decimal("-100"))
    with pytest.raises(ValidationError):
        StudentProfileCreate(annual_budget_min=Decimal("30000"), annual_budget_max=Decimal("10000"))
    with pytest.raises(ValidationError):
        ScholarshipHistoryCreate(
            scholarship_name="Merit Award",
            amount=Decimal("-500"),
            awarded_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
        )


def test_date_ranges_reject_end_before_start():
    start = datetime(2024, 6, 1, tzinfo=timezone.utc)
    end = datetime(2024, 1, 1, tzinfo=timezone.utc)

    with pytest.raises(ValidationError):
        EducationHistoryCreate(
            institution_name="MIT",
            degree="BS",
            field_of_study="Computer Science",
            start_date=start,
            end_date=end,
        )
    with pytest.raises(ValidationError):
        CertificationCreate(
            certification_name="AWS SAA",
            issuing_organization="AWS",
            issue_date=start,
            expiration_date=end,
        )
    with pytest.raises(ValidationError):
        WorkExperienceCreate(
            company_name="Acme",
            position_title="Intern",
            job_type=JobType.INTERNSHIP,
            start_date=start,
            end_date=end,
        )


def test_valid_skills_including_single_letter_languages_accepted():
    for skill in ("C", "R", "C++", "C#", "Python", "Data Analysis"):
        item = StudentSkillCreate(skill_name=skill, proficiency_level=ProficiencyLevel.INTERMEDIATE)
        assert item.skill_name == skill


def test_frontend_forms_enforce_field_types_and_patterns():
    root = Path(__file__).resolve().parents[1] / "backend"
    profile_html = (root / "templates" / "profile.html").read_text(encoding="utf-8")
    profile_js = (root / "web" / "js" / "profile.js").read_text(encoding="utf-8")
    child_js = (root / "web" / "js" / "child-resource-section.js").read_text(encoding="utf-8")
    skill_js = (root / "web" / "js" / "skill_verification.js").read_text(encoding="utf-8")

    assert 'type="number"' in profile_html and 'id="gpaScale"' in profile_html
    assert "MEANINGFUL_TEXT" in profile_js
    assert "MEANINGFUL_TEXT" in child_js
    assert "SKILL_NAME_RE" in skill_js
    assert "End date cannot be before start date." in child_js
