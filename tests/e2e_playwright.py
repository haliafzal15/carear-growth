"""Live HTTP smoke + Playwright Chromium E2E suite against a local uvicorn + SQLite server.

Run directly from your host terminal (after `playwright install-deps chromium`):
    python3 tests/e2e_playwright.py
"""

from __future__ import annotations

import asyncio
import os
import sys
import threading
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

_REPO_ROOT = Path(__file__).resolve().parents[1]
_VENV_SITE = _REPO_ROOT / ".venv" / "site"
if _VENV_SITE.exists() and str(_VENV_SITE) not in sys.path:
    sys.path.insert(0, str(_VENV_SITE))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
os.environ.setdefault(
    "PLAYWRIGHT_BROWSERS_PATH",
    "/home/muhammad-faizan-nadeem/snap/antigravity-cli/common/.cache/ms-playwright",
)

import httpx
import uvicorn
from playwright.sync_api import sync_playwright
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(_element, _compiler, **_kw):
    return "JSON"


DB_PATH = "/tmp/cc_playwright_e2e.db"
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB_PATH}"
os.environ["SECRET_KEY"] = "playwright-e2e-test-secret-key-32bytes"

try:
    import asyncpg  # noqa: F401
except ModuleNotFoundError:
    sys.modules["asyncpg"] = MagicMock()

from backend.app.db import AsyncSessionLocal, Base, engine
from backend.app.main import app
from backend.app.models.university import Program, Scholarship, University
from backend.app.routers import chat as chat_router
from backend.seed_question_bank import seed_question_bank
from backend.shared.ai_handler import GeminiHandler


async def _mock_generate_json(self, system, user_prompt, history=None, max_tokens=2048, **_kwargs):
    if "skill-knowledge" in system or "Generate exactly" in user_prompt:
        await asyncio.sleep(1.4)
        return {
            "questions": [
                {
                    "skill": "Python",
                    "q": f"E2E Python question {i}",
                    "options": ["Option A", "Option B", "Option C", "Option D"],
                    "correct": 0,
                }
                for i in range(10)
            ]
        }
    return {"on_topic": True, "reply": "Explore Computer Science and Software Engineering.", "table": None}


GeminiHandler.generate_json = _mock_generate_json
chat_router.GeminiHandler.generate_json = _mock_generate_json


async def _init_db() -> str:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as session:
        await seed_question_bank(session)
        uni_expired = University(
            name="Oxford Test University",
            country="United Kingdom",
            description="Test university with expired scholarship.",
            international_ranking=3,
            scholarships_available=True,
            min_budget=Decimal("15000"),
            max_budget=Decimal("35000"),
        )
        session.add(uni_expired)
        await session.flush()
        session.add(
            Program(
                university_id=uni_expired.id,
                title="Computer Science",
                fee=Decimal("25000"),
                min_cgpa=Decimal("3.0"),
            )
        )
        past = date.today() - timedelta(days=15)
        session.add(
            Scholarship(
                university_id=uni_expired.id,
                title="Oxford Expired Merit Award",
                amount=Decimal("5000"),
                end_date=past,
                deadline=past,
            )
        )
        await session.commit()
        return str(uni_expired.id)


def _start_server() -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=8765, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        try:
            r = httpx.get("http://127.0.0.1:8765/health", timeout=1.0)
            if r.status_code == 200:
                return server
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Uvicorn server failed to start")


def run_smoke_tests(base: str, uni_id: str) -> None:
    print("[SMOKE] Running HTTP smoke checks...")
    assert httpx.get(f"{base}/health").status_code == 200
    assert httpx.get(f"{base}/html/login2.html").status_code == 200
    bad_reg = httpx.post(
        f"{base}/auth/register",
        json={"username": "bad", "full_name": "Test User", "email": "hamnashahid@h.com", "password": "Password123!"},
    )
    assert bad_reg.status_code == 422, f"Expected 422, got {bad_reg.status_code}"
    unis = httpx.get(f"{base}/universities").json()
    assert any(u["id"] == uni_id and u["scholarship_deadline_passed"] is True for u in unis)
    detail = httpx.get(f"{base}/universities/{uni_id}").json()
    assert detail["scholarship_deadline_passed"] is True
    assert detail["scholarships"][0]["deadline_passed"] is True
    print("[SMOKE] All smoke checks PASSED.")


def run_playwright_tests(base: str, uni_id: str) -> None:
    print("[PLAYWRIGHT] Launching headless Chromium...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        # 1. Auth: bad email domain rejected inline
        page.goto(f"{base}/html/login2.html")
        page.click("#tab-signup")
        page.fill("#signup-first-name", "Hamna")
        page.fill("#signup-last-name", "Shahid")
        page.fill("#signup-email", "hamnashahid@h.com")
        page.fill("#signup-pass", "Password123!")
        page.click("#signup-form button[type='submit']")
        assert "real domain" in page.inner_text("#signup-status")
        print("[PLAYWRIGHT] 1. Bad email domain rejected inline: PASS")

        # 2. Auth: valid signup with mixed case + confirmation + redirect
        page.fill("#signup-email", "  Playwright.Tester@Example.COM  ")
        page.click("#signup-form button[type='submit']")
        page.wait_for_url(f"{base}/app/profile", timeout=10000)
        print("[PLAYWRIGHT] 2. Signup confirmation & redirect to /app/profile: PASS")

        # 3. Auth: sign out, inject stale token, test wrong password (no refresh)
        page.click("#signOutBtn")
        page.wait_for_url(f"{base}/html/login2.html", timeout=10000)
        page.evaluate("localStorage.setItem('careercoach_token', 'stale.jwt.token')")
        page.fill("#login-email", "Playwright.Tester@Example.COM")
        page.fill("#login-pass", "WrongPassword!")
        page.click("#login-form button[type='submit']")
        page.wait_for_function("document.getElementById('login-status').textContent.includes('Invalid')", timeout=5000)
        assert "/html/login2.html" in page.url
        print("[PLAYWRIGHT] 3. Wrong password shows error without refreshing screen: PASS")

        # 4. Auth: valid login
        page.fill("#login-pass", "Password123!")
        page.click("#login-form button[type='submit']")
        page.wait_for_url(f"{base}/app/profile", timeout=10000)
        print("[PLAYWRIGHT] 4. Valid login with mixed-case email: PASS")

        # 5. Profile form validation: random numbers rejected, valid profile accepted
        page.fill("#university", "12345")
        page.fill("#degree", "BS Computer Science")
        page.fill("#semester", "6th")
        page.fill("#gpa", "3.6")
        page.fill("#gpaScale", "4.0")
        page.fill("#graduationYear", "2027")
        page.fill("#country", "Pakistan")
        page.fill("#nationality", "Pakistani")
        page.click("#saveAndContinueBtn")
        page.wait_for_function("document.getElementById('formStatus').textContent.includes('valid university')", timeout=5000)

        page.fill("#university", "FAST NUCES")
        page.fill("#country", "Pakistan123")
        page.click("#saveAndContinueBtn")
        page.wait_for_function("document.getElementById('formStatus').textContent.includes('alphabets only')", timeout=5000)

        page.fill("#country", "Pakistan")
        page.click("#saveAndContinueBtn")
        page.wait_for_url(f"{base}/app/skill-verification", timeout=10000)
        print("[PLAYWRIGHT] 5. Profile form validation (rejects random data, saves valid): PASS")

        # 6. Skill validation + test generation progress states + quiz start
        page.click("#skill-add-btn")
        page.fill("#field-skill_name", "12345")
        page.click("#skill-form button[type='submit']")
        page.wait_for_function("document.getElementById('cc-toast') && document.getElementById('cc-toast').textContent.includes('valid text')", timeout=5000)

        page.fill("#field-skill_name", "Python")
        page.click("#skill-form button[type='submit']")
        page.wait_for_selector("[data-name='Python']", timeout=10000)

        page.click("#attempt-test-btn")
        page.click("#guidelines-start-btn")
        page.wait_for_selector("#loading-view:not(.hidden)", timeout=5000)
        loading_text = page.inner_text("#loading-text")
        assert "Collecting data" in loading_text or "AI analyzing" in loading_text
        assert page.is_visible("#loading-placeholders")
        page.wait_for_selector("#quiz-view:not(.hidden)", timeout=15000)
        assert "Question 1 of 15" in page.inner_text("#quiz-question-count")
        print("[PLAYWRIGHT] 6. Skill validation + progress states + 15-question quiz launch: PASS")

        # 7. Chatbox greeting
        page.goto(f"{base}/app/career-clarity")
        page.fill("#chatInput", "hello")
        page.click("#chatForm button[type='submit']")
        page.wait_for_function("document.body.innerText.includes('CareerCoach')", timeout=5000)
        print("[PLAYWRIGHT] 7. Career Clarity chatbox greeting: PASS")

        # 8. Expired university deadlines UI
        page.goto(f"{base}/app/universities")
        assert "Deadline over" in page.inner_text("#uniGrid")
        page.goto(f"{base}/app/universities/{uni_id}")
        page.click("#scholarshipsTabBtn")
        sch_text = page.inner_text("#scholarshipsList")
        assert "Deadline over" in sch_text
        assert "applications closed" in sch_text
        page.click(".scholarship-card")
        page.wait_for_function("document.getElementById('cc-toast') && document.getElementById('cc-toast').textContent.includes('deadline has passed')", timeout=5000)
        print("[PLAYWRIGHT] 8. Expired university deadlines UI & click guard: PASS")

        browser.close()


if __name__ == "__main__":
    uni_id = asyncio.run(_init_db())
    server = _start_server()
    base_url = "http://127.0.0.1:8765"
    try:
        run_smoke_tests(base_url, uni_id)
        run_playwright_tests(base_url, uni_id)
    finally:
        server.should_exit = True
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
