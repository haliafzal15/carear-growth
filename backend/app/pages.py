"""Server-rendered app pages (Jinja2). Data is fetched here so the HTML arrives complete;
only interactive/AI features (chat, quiz, recommendations, saving) run client-side."""
from __future__ import annotations

import time
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from .core.security import get_optional_user
from .models.user import User

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Changes on every deploy/restart, so browsers refetch CSS/JS instead of using stale copies.
ASSET_V = int(time.time())

NAV_ITEMS = [
    {"key": "profile", "label": "Profile", "href": "/app/profile"},
    {"key": "skills", "label": "Skill verification", "href": "/app/skill-verification"},
    {"key": "clarity", "label": "Career Clarity", "href": "/app/career-clarity"},
    {"key": "universities", "label": "Universities", "href": "/app/universities"},
    {"key": "scholarships", "label": "Scholarships", "href": "/app/scholarships"},
    {"key": "applications", "label": "Applications", "href": "/app/applications"},
]

LOGIN_URL = "/html/login2.html"


class LoginRequired(Exception):
    def __init__(self, next_path: str):
        self.next_path = next_path


async def login_required_handler(request: Request, exc: LoginRequired):
    return RedirectResponse(f"{LOGIN_URL}?next={quote(exc.next_path)}", status_code=303)


async def require_page_user(request: Request, user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        path = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        raise LoginRequired(path)
    return user


def initials(name: str | None) -> str:
    parts = [p for p in (name or "").split() if p]
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


def render(request: Request, template: str, user: User, active: str, **context):
    context.update(
        user=user,
        user_initials=initials(user.full_name or user.username),
        nav_items=NAV_ITEMS,
        active=active,
        asset_v=ASSET_V,
    )
    return templates.TemplateResponse(request, template, context)


def money(value) -> str:
    if value is None:
        return "—"
    return "$" + f"{round(float(value)):,}"


def date_fmt(value) -> str:
    if value is None:
        return ""
    return f"{value.day} {value:%b} {value.year}"


def uni_initials(name: str) -> str:
    caps = [w[0] for w in name.split() if w[:1].isupper()][:2]
    return "".join(caps) or name[:2].upper()


templates.env.filters["money"] = money
templates.env.filters["date_fmt"] = date_fmt
templates.env.filters["uni_initials"] = uni_initials

router = APIRouter(prefix="/app", tags=["pages"])

# Old static URLs keep working (bookmarks, emails, external links).
legacy_router = APIRouter(include_in_schema=False)
_LEGACY = {
    "profile.html": "/app/profile",
    "skill_verification.html": "/app/skill-verification",
    "aichatbox.html": "/app/career-clarity",
    "universities.html": "/app/universities",
    "scholarship.html": "/app/scholarships",
    "applications.html": "/app/applications",
}
_LEGACY_DETAIL = {
    "university-detail.html": "/app/universities/",
    "application-detail.html": "/app/applications/",
}


def _register_legacy() -> None:
    for name, target in _LEGACY.items():
        legacy_router.add_api_route(f"/html/{name}", (lambda t: (lambda: RedirectResponse(t, status_code=301)))(target), methods=["GET"])
    for name, base in _LEGACY_DETAIL.items():
        async def redirect(request: Request, _base=base):
            item_id = request.query_params.get("id")
            return RedirectResponse(_base + item_id if item_id else _base.rstrip("/"), status_code=301)
        legacy_router.add_api_route(f"/html/{name}", redirect, methods=["GET"])


_register_legacy()
