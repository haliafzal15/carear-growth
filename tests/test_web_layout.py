"""Static guards for the app-shell layout in backend/web/html and backend/templates.

The bug these cover: `.app-main` is `height: 100vh; overflow-y: auto` at >=1024px
(css/profile.css). Making it a flex container as well turns `.content-col` into a
stretched flex item locked to the viewport height, so its cards overflow it, the
container's bottom padding is dropped from scrollHeight, and the last card sits
flush against the bottom edge. Centering already comes from `mx-auto`, so the
flex wrapper is both redundant and breaking.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "backend"
HTML_DIRS = [ROOT / "web" / "html", ROOT / "templates"]
APP_MAIN_RE = re.compile(r'<main[^>]*class="([^"]*\bapp-main\b[^"]*)"')

PAGES = sorted((p for d in HTML_DIRS for p in d.glob("*.html")), key=lambda p: (p.parent.name, p.name))
PAGES = [p for p in PAGES if APP_MAIN_RE.search(p.read_text(encoding="utf-8"))]


def _app_main_classes(page: Path) -> str:
    match = APP_MAIN_RE.search(page.read_text(encoding="utf-8"))
    assert match, f"{page.name} has no <main class=...app-main...>"
    return match.group(1)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_app_main_is_not_a_flex_container(page):
    """A scrolling .app-main must stay a block; `mx-auto` does the centering."""
    classes = _app_main_classes(page).split()
    assert "flex" not in classes, (
        f"{page.name}: `flex` on .app-main stretches .content-col to the viewport "
        "height and swallows the bottom padding. Center with `mx-auto` instead."
    )


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_content_column_centres_itself(page):
    """Without the flex parent, the column needs mx-auto to stay centred."""
    html = page.read_text(encoding="utf-8")
    match = re.search(r'class="([^"]*\bcontent-col\b[^"]*)"', html)
    if match is None:
        pytest.skip(f"{page.name} has no .content-col")
    assert "mx-auto" in match.group(1).split(), (
        f"{page.name}: .content-col must carry `mx-auto` now that .app-main is a block."
    )
