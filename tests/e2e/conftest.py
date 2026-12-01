"""Shared fixtures for the Playwright end-to-end suite.

The suite drives a *running* instance of the app over HTTP, exactly as a
browser user would. It deliberately does not import the Flask app: the point
of these tests is to exercise templates, redirects, session cookies and
client-side JavaScript, none of which a test-client request can observe.

Start the target server first (see docs/E2E_PLAYWRIGHT_TESTS.md):

    python scripts/run_local_demo.py --port 5003

Override the target with E2E_BASE_URL when running against another instance.
"""

import os
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = ROOT / "docs" / "playwright_e2e_screenshots"

BASE_URL = os.getenv("E2E_BASE_URL", "http://127.0.0.1:5003").rstrip("/")

# Seeded by scripts/run_local_demo.py. Never a real credential.
DEMO_PASSWORD = os.getenv("WORKFLOW_DEMO_PASSWORD", "Workflow-Test-Only-2026!")


@pytest.fixture(scope="session")
def base_url():
    """The running app's origin, verified reachable before any test runs."""
    try:
        with urlopen(f"{BASE_URL}/login", timeout=10) as response:
            if response.status != 200:
                pytest.fail(
                    f"{BASE_URL}/login returned HTTP {response.status}. "
                    "Start the demo server before running this suite."
                )
    except URLError as exc:
        pytest.fail(
            f"No app reachable at {BASE_URL} ({exc}).\n"
            "Start it with: python scripts/run_local_demo.py --port 5003"
        )
    return BASE_URL


@pytest.fixture(scope="session", autouse=True)
def screenshot_dir():
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    return SCREENSHOT_DIR


@pytest.fixture
def page_errors(page):
    """Collect uncaught JS exceptions so a visually fine page can still fail."""
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    return errors


def sign_in(page, base_url, email, password=DEMO_PASSWORD, system="mba"):
    """Sign in through the real form and return the resulting URL path.

    The login form is CSRF-protected via a hidden `_csrf_token` field and
    carries a `system` selector that chooses between the MBA and Ethics
    workspaces, so both must be driven for a login to succeed.
    """
    page.goto(f"{base_url}/login", wait_until="domcontentloaded")
    page.select_option("select[name='system']", system)
    page.fill("input[name='email']", email)
    page.fill("input[name='password']", password)
    page.click("button[type='submit'].login-btn")
    page.wait_for_load_state("networkidle")
    return page.url.replace(base_url, "")
