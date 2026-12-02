"""Material 3 conformance for the MBA app.

Started life as a list of gaps recorded as `xfail(strict=True)`. Every one has
since been closed by a migration stage and its marker deleted, which is the
mechanism working as intended: a strict expected-failure fails the moment it
starts passing, so nothing here can quietly go stale.

They stay as regression guards. This conformance is easy to lose again -- a
padding tweak drops a touch target below 48dp without looking like a mistake.
"""

from .conftest import sign_in


PHONE = {"width": 390, "height": 844}

# Material 3 specifies a 48dp minimum touch target; WCAG's floor is 44.
M3_MIN_TOUCH_TARGET = 48


def test_primary_action_meets_m3_touch_target(page, base_url):
    page.set_viewport_size(PHONE)
    page.goto(f"{base_url}/login", wait_until="networkidle")
    box = page.locator("button[type='submit'].login-btn").bounding_box()
    assert box["height"] >= M3_MIN_TOUCH_TARGET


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
