"""Chat history API auth gate — no live database."""

from __future__ import annotations

import asyncio
import os
import sys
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

from backend.app.main import app


def _unauthenticated(method: str, path: str):
    async def _call():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path)

    return asyncio.run(_call())


def test_conversation_routes_unauthenticated_return_401():
    item_path = f"/chat/conversations/{uuid4()}"
    assert _unauthenticated("GET", "/chat/conversations").status_code == 401
    assert _unauthenticated("GET", item_path).status_code == 401
    assert _unauthenticated("DELETE", item_path).status_code == 401
