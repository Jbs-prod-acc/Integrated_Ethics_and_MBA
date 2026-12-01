"""Gaps between the current UI and Material 3, recorded as strict xfails.

These are not bugs in the tests. Each one is a Material 3 requirement the app
does not yet meet, written now so the migration has a definition of done.

`strict=True` matters: once Stage 2 closes a gap the test starts passing,
pytest reports XPASS as a failure, and we delete the marker. That makes the
file shrink as the migration lands instead of quietly going stale.
"""

import pytest

from .conftest import sign_in


PHONE = {"width": 390, "height": 844}

# Material 3 specifies a 48dp minimum touch target. The suite's existing
# accessibility check uses 44px, the WCAG floor, and passes today.
M3_MIN_TOUCH_TARGET = 48


@pytest.mark.xfail(
    strict=True,
    reason="M3 requires 48dp touch targets; sign-in button is 46.2px (Stage 2)",
)
def test_primary_action_meets_m3_touch_target(page, base_url):
    page.set_viewport_size(PHONE)
    page.goto(f"{base_url}/login", wait_until="networkidle")
    box = page.locator("button[type='submit'].login-btn").bounding_box()
    assert box["height"] >= M3_MIN_TOUCH_TARGET


@pytest.mark.xfail(
    strict=True,
    reason="Sidebar nav items are 42px, under both WCAG 44 and M3 48 (Stage 2)",
)
def test_navigation_items_meet_m3_touch_target(page, base_url):
    page.set_viewport_size(PHONE)
    sign_in(page, base_url, "workflow.student@demo.test")
    heights = page.evaluate(
        """() => [...document.querySelectorAll('a.ethics-sidebar__item')]
                 .map(el => el.getBoundingClientRect().height)
                 .filter(h => h > 0)"""
    )
    assert heights, "no sidebar items found to measure"
    assert min(heights) >= M3_MIN_TOUCH_TARGET, (
        f"smallest nav item is {min(heights)}px"
    )


@pytest.mark.xfail(
    strict=True,
    reason="M3 colour roles are introduced in Stage 1; none exist yet",
)
def test_material3_colour_roles_are_published(page, base_url):
    """The Stage 1 acceptance test: the M3 role set must exist on :root."""
    page.goto(f"{base_url}/login", wait_until="networkidle")
    required = [
        "--md-sys-color-primary",
        "--md-sys-color-on-primary",
        "--md-sys-color-primary-container",
        "--md-sys-color-on-primary-container",
        "--md-sys-color-surface",
        "--md-sys-color-on-surface",
        "--md-sys-color-surface-variant",
        "--md-sys-color-outline",
        "--md-sys-color-error",
    ]
    defined = page.evaluate(
        """(names) => {
            const cs = getComputedStyle(document.documentElement);
            return names.filter(n => cs.getPropertyValue(n).trim());
        }""",
        required,
    )
    assert defined == required, f"missing M3 roles: {set(required) - set(defined)}"


def test_sidebar_item_has_a_hover_state_layer(page, base_url):
    """M3 renders interaction as a translucent overlay on hover.

    This already works: `.ethics-sidebar__item` carries `color: ... !important`
    but its hover rule changes `background`, which the !important does not
    touch. Kept as a regression guard, because clearing those !important
    declarations in Stage 2 is exactly the kind of change that could take the
    state layer with it.
    """
    sign_in(page, base_url, "workflow.student@demo.test")
    item = page.locator("a.ethics-sidebar__item").first
    before = item.evaluate("el => getComputedStyle(el).backgroundColor")
    item.hover()
    page.wait_for_timeout(250)
    after = item.evaluate("el => getComputedStyle(el).backgroundColor")
    assert before != after, f"hover produced no state layer (stayed {before})"
