"""Career Clarity page helpers (no database)."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://u:p@127.0.0.1:5432/x")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
try:
    import asyncpg  # noqa: F401
except ModuleNotFoundError:
    sys.modules["asyncpg"] = MagicMock()

from backend.app.page_career_clarity import _reply_text, _when


def test_reply_text_drops_flattened_table():
    table = SimpleNamespace(headers=["University", "Fee"])
    content = "Here you go.\nUniversity\tFee\nMIT\t$1"
    assert _reply_text(content, table) == "Here you go."
    assert _reply_text("plain", None) == "plain"


def test_when_labels():
    now = datetime.now(timezone.utc)
    assert _when(now) == "Today"
    assert _when(now - timedelta(days=1)) == "Yesterday"
    assert _when(now - timedelta(days=10)).split()[0].isalpha()
