from types import SimpleNamespace

from backend.app.page_applications import percent
from backend.app.pages import templates


def test_percent_handles_empty_and_rounding():
    assert percent(0, 0) == 0
    assert percent(1, 3) == 33
    assert percent(2, 3) == 67


def test_detail_template_renders_numbered_checklist():
    uni = SimpleNamespace(name="Test University", logo_url=None, country="US", state=None)
    items = [
        SimpleNamespace(id="a", label="Passport", is_completed=True),
        SimpleNamespace(id="b", label="CV", is_completed=False),
    ]
    app = SimpleNamespace(id="x", status="in_progress", university=uni, program=None, scholarship=None,
                          checklist_items=items, completed_count=1, total_count=2)
    html = templates.env.get_template("application_detail.html").render(
        app=app, progress_percent=50, asset_v=1, user=SimpleNamespace(full_name="A", username="a", email="e"),
        user_initials="A", nav_items=[], active="applications")
    assert "1 of 2 requirements done" in html
    assert html.count('data-item-id="a"') == 1 and html.count("next-step-num is-done") == 1
