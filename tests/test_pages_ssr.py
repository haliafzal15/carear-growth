"""Server-rendered pages: auth gate and session cookie — no live database."""

from __future__ import annotations

import asyncio
import os
import sys
from unittest.mock import MagicMock

import httpx
import pytest

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://careercoach:careercoach@127.0.0.1:5432/careercoach_test",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key")

try:
    import asyncpg  # noqa: F401
except ModuleNotFoundError:
    sys.modules["asyncpg"] = MagicMock()

from backend.app.main import app


def _request(method: str, path: str, **kwargs):
    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, follow_redirects=False, **kwargs)

    return asyncio.run(_call())


def _page_paths() -> list[str]:
    from backend.app.pages import router

    return sorted({route.path for route in router.routes if "{" not in route.path})


@pytest.mark.parametrize("path", _page_paths())
def test_app_pages_redirect_to_login_without_a_session(path):
    response = _request("GET", path)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/html/login2.html?next=")


def test_logout_clears_the_session_cookie():
    response = _request("POST", "/auth/logout")
    assert response.status_code == 204
    assert "cc_session=" in response.headers["set-cookie"]
    assert "Max-Age=0" in response.headers["set-cookie"]


def test_old_static_urls_redirect_to_the_server_rendered_pages():
    response = _request("GET", "/html/universities.html")
    assert response.status_code == 301
    assert response.headers["location"] == "/app/universities"
