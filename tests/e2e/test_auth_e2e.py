"""End-to-end authentication behaviour: the login form, session, and logout."""

import pytest

from .conftest import DEMO_PASSWORD, sign_in


PROTECTED_PATHS = [
    "/mba/student-dashboard",
    "/mba/admin-dashboard",
    "/mba/hdc-dashboard",
    "/mba/examiner-dashboard",
]


def test_login_page_renders_required_controls(page, base_url):
    """The sign-in form must ship a CSRF token, workspace selector and fields."""
    page.goto(f"{base_url}/login", wait_until="domcontentloaded")

    assert page.title() == "Sign In"
    # A missing CSRF token silently breaks every login with a 400.
    token = page.locator("input[name='_csrf_token']").first
    assert token.get_attribute("value"), "login form rendered without a CSRF token"
    assert page.locator("select[name='system']").is_visible()
    assert page.locator("input[name='email']").is_visible()
    assert page.locator("input[name='password']").is_visible()
    assert page.locator("button[type='submit'].login-btn").is_visible()


def test_workspace_selector_offers_both_systems(page, base_url):
    page.goto(f"{base_url}/login", wait_until="domcontentloaded")
    values = page.locator("select[name='system'] option").evaluate_all(
        "options => options.map(o => o.value)"
    )
    assert sorted(values) == ["ethics", "mba"]


def test_root_redirects_to_mba_workspace(page, base_url):
    page.goto(f"{base_url}/", wait_until="networkidle")
    # Unauthenticated, / funnels through /mba/ and lands on the login form.
    assert "/login" in page.url


@pytest.mark.parametrize("path", PROTECTED_PATHS)
def test_protected_pages_reject_anonymous_visitors(page, base_url, path):
    """No dashboard may render without a session."""
    page.goto(f"{base_url}{path}", wait_until="networkidle")
    assert "/login" in page.url, f"{path} rendered without authentication"


def test_wrong_password_is_refused(page, base_url):
    landing = sign_in(page, base_url, "student.draft@demo.test", password="not-the-password")
    assert "/login" in landing, "a bad password produced a session"
    assert "dashboard" not in landing


def test_unknown_account_is_refused(page, base_url):
    landing = sign_in(page, base_url, "nobody.at.all@demo.test")
    assert "/login" in landing


def test_valid_login_then_logout_clears_the_session(page, base_url):
    landing = sign_in(page, base_url, "student.draft@demo.test")
    assert landing == "/mba/student-dashboard"

    page.goto(f"{base_url}/logout", wait_until="networkidle")
    assert "/login" in page.url

    # The session must be genuinely gone, not merely redirected away from.
    page.goto(f"{base_url}/mba/student-dashboard", wait_until="networkidle")
    assert "/login" in page.url, "dashboard still reachable after logout"


def test_dashboard_raises_no_uncaught_javascript(page, base_url, page_errors):
    sign_in(page, base_url, "student.draft@demo.test")
    page.wait_for_load_state("networkidle")
    assert page_errors == [], f"uncaught JS on student dashboard: {page_errors}"
