"""Auth & email validation unit, API integration, and frontend UX tests."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace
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

from backend.app.core.security import hash_password
from backend.app.db import get_db
from backend.app.dto.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    validate_and_normalize_email,
)
from backend.app.main import app
from backend.app.models.user import UserType


class _FakeResult:
    def __init__(self, scalar=None):
        self._scalar = scalar

    def scalar_one_or_none(self):
        return self._scalar


class _FakeAsyncSession:
    def __init__(self, results):
        self._results = list(results)
        self.added = []
        self.committed = False

    async def execute(self, _stmt):
        return self._results.pop(0) if self._results else _FakeResult()

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.committed = True

    async def refresh(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()


@pytest.mark.parametrize(
    "bad_email",
    [
        "hamnashahid@h.com",
        "user@a.co",
        "user..name@example.com",
        ".user@example.com",
        "user.@example.com",
        "user@example",
        "user@example.123",
        "user name@example.com",
        "",
    ],
)
def test_validate_and_normalize_email_rejects_malformed_or_short_domains(bad_email: str):
    with pytest.raises(ValueError):
        validate_and_normalize_email(bad_email)

    with pytest.raises(ValidationError):
        RegisterRequest(
            username="tester",
            full_name="Hamna Shahid",
            email=bad_email,
            password="Password123!",
        )

    with pytest.raises(ValidationError):
        LoginRequest(email=bad_email, password="Password123!")

    with pytest.raises(ValidationError):
        ForgotPasswordRequest(email=bad_email)


def test_validate_and_normalize_email_lowercases_and_strips():
    normalized = validate_and_normalize_email("  Hamna.Shahid@Example.COM  ")
    assert normalized == "hamna.shahid@example.com"

    req = LoginRequest(email="  Hamna.Shahid@Example.COM ", password="Password123!")
    assert req.email == "hamna.shahid@example.com"


def test_register_and_login_api_validation_and_wrong_password():
    user = SimpleNamespace(
        id=uuid4(),
        username="hamna",
        full_name="Hamna Shahid",
        email="hamna.shahid@example.com",
        password_hash=hash_password("CorrectPass123!"),
        user_type=UserType.STUDENT,
        is_active=True,
        deleted_at=None,
    )

    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            bad_reg = await client.post(
                "/auth/register",
                json={
                    "username": "hamna",
                    "full_name": "Hamna Shahid",
                    "email": "hamnashahid@h.com",
                    "password": "Password123!",
                },
            )
            assert bad_reg.status_code == 422

            app.dependency_overrides[get_db] = lambda: _FakeAsyncSession([_FakeResult(scalar=user)])
            try:
                wrong_pw = await client.post(
                    "/auth/login",
                    json={"email": "Hamna.Shahid@Example.com", "password": "WrongPassword!"},
                )
                assert wrong_pw.status_code == 401
                assert wrong_pw.json()["detail"] == "Invalid email or password"

                app.dependency_overrides[get_db] = lambda: _FakeAsyncSession([_FakeResult(scalar=user)])
                ok_login = await client.post(
                    "/auth/login",
                    json={"email": "Hamna.Shahid@Example.com", "password": "CorrectPass123!"},
                )
                assert ok_login.status_code == 200
                assert "access_token" in ok_login.json()
            finally:
                app.dependency_overrides.clear()

    asyncio.run(_run())


def test_frontend_auth_scripts_prevent_401_reload_and_show_confirmations():
    root = Path(__file__).resolve().parents[1] / "backend" / "web" / "js"
    api_js = (root / "api.js").read_text(encoding="utf-8")
    login_js = (root / "login2.js").read_text(encoding="utf-8")

    assert "isPublicAuthPath" in api_js
    assert "!isAuthPath" in api_js
    assert "normalizeAndValidateEmail" in login_js
    assert "Logged in! Redirecting" in login_js
    assert "Account created! Redirecting" in login_js
    assert "careercoach_flash" in login_js
