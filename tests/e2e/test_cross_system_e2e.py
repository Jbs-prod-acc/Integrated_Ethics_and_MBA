"""The MBA <-> Ethics hand-off.

The two systems are separate Flask applications mounted in one process, and a
user crosses between them through a signed single-use SSO token
(/switch/ethics -> /switch/ethics-sso -> /ethics/sso-login). That chain is the
most fragile part of the integration, so it is asserted directly.
"""

from .conftest import SCREENSHOT_DIR, sign_in


def test_ethics_student_signs_in_to_the_ethics_workspace(page, base_url):
    landing = sign_in(page, base_url, "student.ethics@demo.test", system="ethics")
    assert landing == "/ethics/student-dashboard"
    assert "JBS Ethics" in page.title()


def test_ethics_reviewer_reaches_the_review_dashboard(page, base_url):
    landing = sign_in(page, base_url, "workflow.reviewer@demo.test", system="ethics")
    assert landing == "/ethics/review_dashboard"
    assert "Reviewer Dashboard" in page.title()


def test_sso_switch_carries_an_mba_session_into_ethics(page, base_url):
    """A signed-in MBA user must cross to Ethics without signing in again."""
    sign_in(page, base_url, "student.ethics@demo.test", system="mba")

    page.goto(f"{base_url}/switch/ethics", wait_until="networkidle")

    assert "/ethics/" in page.url, f"SSO switch did not reach Ethics: {page.url}"
    assert "/login" not in page.url, "SSO switch bounced the user back to sign-in"
    page.screenshot(path=str(SCREENSHOT_DIR / "sso_handoff_ethics.png"), full_page=True)


def test_ethics_pages_reject_anonymous_visitors(page, base_url):
    page.goto(f"{base_url}/ethics/student-dashboard", wait_until="networkidle")
    assert "/ethics/student-dashboard" not in page.url or "login" in page.url.lower(), (
        "the Ethics dashboard rendered without a session"
    )


def test_ethics_dashboard_raises_no_uncaught_javascript(page, base_url, page_errors):
    sign_in(page, base_url, "student.ethics@demo.test", system="ethics")
    page.wait_for_load_state("networkidle")
    assert page_errors == [], f"uncaught JS on the Ethics dashboard: {page_errors}"
