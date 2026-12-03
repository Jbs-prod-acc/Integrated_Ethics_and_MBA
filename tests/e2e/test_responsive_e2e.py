"""Phone-width behaviour.

Checked at 390px (iPhone 14 class), the narrowest width the project targets.
Horizontal scroll at this width is the usual symptom of a fixed-width table or
a wide form grid, and it makes a page unusable on a phone.
"""

import pytest

from .conftest import SCREENSHOT_DIR, sign_in


PHONE = {"width": 390, "height": 844}

# A small tolerance absorbs sub-pixel rounding in layout measurement.
SCROLL_TOLERANCE_PX = 2

SURFACES = [
    ("workflow.student@demo.test", "mba", "student"),
    ("workflow.supervisor@demo.test", "mba", "scholar"),
    ("workflow.admin@demo.test", "mba", "admin"),
    ("student.ethics@demo.test", "ethics", "ethics_student"),
]


def _horizontal_overflow(page):
    return page.evaluate(
        "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )


def test_login_page_fits_a_phone(page, base_url):
    page.set_viewport_size(PHONE)
    page.goto(f"{base_url}/login", wait_until="networkidle")
    page.screenshot(path=str(SCREENSHOT_DIR / "phone_login.png"), full_page=True)
    assert _horizontal_overflow(page) <= SCROLL_TOLERANCE_PX


def test_login_submit_meets_the_touch_target_minimum(page, base_url):
    """Primary actions need >=44px of tappable height.

    The button itself is drawn at Material 3's 40dp container height; the hit
    area is a 48dp overlay on top of it. What matters for tapping is the
    overlay, so that is what this measures -- the button's own box is
    deliberately smaller than the target.
    """
    page.set_viewport_size(PHONE)
    page.goto(f"{base_url}/login", wait_until="networkidle")
    target = page.evaluate(
        """() => {
            const el = document.querySelector("button[type='submit'].login-btn");
            if (!el) return null;
            const box = el.getBoundingClientRect().height;
            const overlay = parseFloat(getComputedStyle(el, '::after').height) || 0;
            return { box, overlay, effective: Math.max(box, overlay) };
        }"""
    )
    assert target is not None
    assert target["effective"] >= 44, (
        f"sign-in hit area is only {target['effective']}px "
        f"(button {target['box']}px, overlay {target['overlay']}px)"
    )


@pytest.mark.parametrize("account,system,name", SURFACES)
def test_dashboard_fits_a_phone(page, base_url, account, system, name):
    page.set_viewport_size(PHONE)
    sign_in(page, base_url, account, system=system)
    page.screenshot(path=str(SCREENSHOT_DIR / f"phone_{name}_dashboard.png"), full_page=True)

    overflow = _horizontal_overflow(page)
    assert overflow <= SCROLL_TOLERANCE_PX, (
        f"{name} dashboard overflows by {overflow}px at {PHONE['width']}px wide"
    )
