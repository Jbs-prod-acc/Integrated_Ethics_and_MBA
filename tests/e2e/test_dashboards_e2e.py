"""Role-based routing: every seeded role must land on its own workspace.

The expected landing pages below were captured from the running application,
not from reading the routing code, so a regression in either the role check or
the redirect chain fails these tests.
"""

import pytest

from .conftest import SCREENSHOT_DIR, sign_in


# (account, system, expected landing path, expected <title>)
ROLE_LANDINGS = [
    ("workflow.student@demo.test", "mba", "/mba/student-dashboard", "MBA Student Dashboard"),
    ("student.draft@demo.test", "mba", "/mba/student-dashboard", "MBA Student Dashboard"),
    ("workflow.supervisor@demo.test", "mba", "/mba/scholar-dashboard", "MBA Scholar Dashboard"),
    ("workflow.scholarboth@demo.test", "mba", "/mba/scholar-dashboard", "MBA Scholar Dashboard"),
    ("workflow.hdc@demo.test", "mba", "/mba/hdc-dashboard", "MBA HDC Dashboard"),
    ("workflow.examiner1@demo.test", "mba", "/mba/examiner-dashboard", "MBA Examiner Dashboard"),
    ("workflow.examiner2@demo.test", "mba", "/mba/examiner-dashboard", "MBA Examiner Dashboard"),
    ("workflow.maintenance@demo.test", "mba", "/mba/maintenance/security", "MBA Security Maintenance"),
]

# Admin lands with a query string, so it is asserted by prefix instead.
ADMIN_ACCOUNTS = ["workflow.admin@demo.test", "workflow.mainadmin@demo.test"]


@pytest.mark.parametrize("account,system,expected_path,expected_title", ROLE_LANDINGS)
def test_role_lands_on_its_own_dashboard(
    page, base_url, account, system, expected_path, expected_title
):
    landing = sign_in(page, base_url, account, system=system)
    assert landing == expected_path, f"{account} landed on {landing}"
    assert page.title() == expected_title


@pytest.mark.parametrize("account", ADMIN_ACCOUNTS)
def test_admin_roles_reach_the_admin_dashboard(page, base_url, account):
    landing = sign_in(page, base_url, account)
    assert landing.startswith("/mba/admin-dashboard"), f"{account} landed on {landing}"
    assert page.title() == "MBA Admin Dashboard"


def test_student_dashboard_shows_its_core_panels(page, base_url):
    """The student dashboard is the most-used screen; its panels must render."""
    sign_in(page, base_url, "workflow.student@demo.test")
    body = page.locator("body").inner_text()
    for heading in ("Student Dashboard", "Capstone Project"):
        assert heading in body, f"missing '{heading}' on the student dashboard"


def test_admin_dashboard_exposes_its_overview_panel(page, base_url):
    sign_in(page, base_url, "workflow.admin@demo.test")
    assert "panel=overview" in page.url
    assert page.locator("h1").first.is_visible()


def test_student_cannot_reach_the_admin_dashboard(page, base_url):
    """Role separation, not just role routing: a student must be turned away."""
    sign_in(page, base_url, "workflow.student@demo.test")
    page.goto(f"{base_url}/mba/admin-dashboard", wait_until="networkidle")
    assert page.title() != "MBA Admin Dashboard", "a student rendered the admin dashboard"


@pytest.mark.parametrize(
    "account,system,name",
    [
        ("workflow.student@demo.test", "mba", "student"),
        ("workflow.supervisor@demo.test", "mba", "scholar"),
        ("workflow.admin@demo.test", "mba", "admin"),
        ("workflow.hdc@demo.test", "mba", "hdc"),
        ("workflow.examiner1@demo.test", "mba", "examiner"),
        ("student.ethics@demo.test", "ethics", "ethics_student"),
        ("workflow.reviewer@demo.test", "ethics", "ethics_reviewer"),
    ],
)
def test_capture_dashboard_screenshot(page, base_url, account, system, name):
    """Record each role's landing page for visual review in docs/."""
    page.set_viewport_size({"width": 1440, "height": 1000})
    sign_in(page, base_url, account, system=system)
    page.screenshot(path=str(SCREENSHOT_DIR / f"{name}_dashboard.png"), full_page=True)
    assert page.locator("body").inner_text().strip(), f"{name} rendered a blank page"
