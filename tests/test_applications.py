"""Applications API auth gate and DTO validation — no live database."""

from __future__ import annotations

import asyncio
import os
import sys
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

from backend.app.dto.application import ApplicationCreate, ApplicationUpdate, ChecklistItemCreate, ChecklistItemUpdate
from backend.app.main import app

_APPLICATIONS = "/applications"


def _unauthenticated(method: str, path: str, json: dict | None = None):
    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, json=json)

    return asyncio.run(_call())


def test_applications_unauthenticated_returns_401():
    listed = _unauthenticated("GET", _APPLICATIONS)
    created = _unauthenticated("POST", _APPLICATIONS, json={"university_id": str(uuid4())})
    assert listed.status_code == 401
    assert created.status_code == 401


def test_applications_item_routes_unauthenticated_return_401():
    item_path = f"{_APPLICATIONS}/{uuid4()}"
    fetched = _unauthenticated("GET", item_path)
    patched = _unauthenticated("PATCH", item_path, json={"status": "submitted"})
    deleted = _unauthenticated("DELETE", item_path)
    assert fetched.status_code == 401
    assert patched.status_code == 401
    assert deleted.status_code == 401


def test_checklist_item_routes_unauthenticated_return_401():
    items_path = f"{_APPLICATIONS}/{uuid4()}/checklist-items"
    created = _unauthenticated("POST", items_path, json={"label": "Passport"})
    item_path = f"{items_path}/{uuid4()}"
    patched = _unauthenticated("PATCH", item_path, json={"is_completed": True})
    deleted = _unauthenticated("DELETE", item_path)
    assert created.status_code == 401
    assert patched.status_code == 401
    assert deleted.status_code == 401


def test_application_create_dto_requires_university_id():
    with pytest.raises(ValidationError):
        ApplicationCreate.model_validate({})
    payload = ApplicationCreate.model_validate({"university_id": str(uuid4())})
    assert payload.program_id is None
    assert payload.scholarship_id is None


def test_application_update_dto_rejects_unknown_status():
    with pytest.raises(ValidationError):
        ApplicationUpdate.model_validate({"status": "rejected"})
    assert ApplicationUpdate.model_validate({"status": "submitted"}).status == "submitted"


def test_checklist_item_create_dto_rejects_empty_label():
    with pytest.raises(ValidationError):
        ChecklistItemCreate.model_validate({"label": ""})
    assert ChecklistItemCreate.model_validate({"label": "Passport"}).label == "Passport"


def test_checklist_item_update_dto_allows_partial_updates():
    payload = ChecklistItemUpdate.model_validate({"is_completed": True})
    assert payload.is_completed is True
    assert payload.label is None


def test_default_checklist_starts_with_program_requirements_then_general_items():
    from types import SimpleNamespace

    from backend.app.routers.application import _default_checklist_labels

    program = SimpleNamespace(
        requires_academic_transcript=True,
        requires_passport=False,
        requires_language_certificate=True,
        requires_statement_of_purpose=False,
        requires_recommendation_letter=False,
        requires_cv=True,
    )
    labels = _default_checklist_labels(program, None)
    assert labels[:3] == ["Academic transcript", "Language certificate", "CV"]
    assert "Pay the application fee" in labels
    assert "Passport" not in labels
    assert len(labels) == len(set(labels))


def test_default_checklist_without_program_uses_all_core_documents_and_scholarship_items():
    from backend.app.routers.application import _default_checklist_labels

    labels = _default_checklist_labels(None, object())
    assert {"Academic transcript", "Passport", "CV", "Statement of purpose"} <= set(labels)
    assert "Scholarship application form" in labels
