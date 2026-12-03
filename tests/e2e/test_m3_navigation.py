"""Material 3 navigation by window size class.

Material 3 changes the navigation component with the window class rather than
squeezing one component across every width. These check that the right
component is present at each width, and that the compact one -- a modal
drawer, because this app has more destinations than a navigation bar's five --
behaves like a dialog.

The reason this exists: the previous single sidebar turned into a horizontal
scroller on a phone, and four of seven destinations sat off-screen at x=375
and x=561 with nothing to indicate they were there. Every test below that
measures reachability is guarding against that returning.
"""

import pytest

from .conftest import sign_in

COMPACT = {"width": 390, "height": 844}
MEDIUM = {"width": 700, "height": 900}
EXPANDED = {"width": 1000, "height": 900}
LARGE = {"width": 1440, "height": 900}

# Both apps carry the layer now. They reach it differently -- the MBA app
# through its shared base template, Ethics through 38 standalone templates that
# each had the markup injected -- so both are measured.
APPS = [
    ("mba", "workflow.student@demo.test", "mba"),
    ("ethics", "workflow.mainadmin@demo.test", "ethics"),
]


@pytest.fixture(params=APPS, ids=[a[0] for a in APPS])
def signed_in(request, page, base_url):
    _, account, system = request.param
    sign_in(page, base_url, account, system=system)
    return page


def _items_on_screen(page):
    """Destinations whose box sits inside the viewport."""
    return page.evaluate(
        """() => {
            const w = window.innerWidth;
            return [...document.querySelectorAll(
                    'a.ethics-sidebar__item, [data-m3-nav] a.sidebar-link')]
                .map(el => el.getBoundingClientRect())
                .filter(b => b.width > 0 && b.height > 0)
                .filter(b => b.left >= -1 && b.right <= w + 1)
                .length;
        }"""
    )


def _total_items(page):
    return page.evaluate(
        "() => document.querySelectorAll("
        "'a.ethics-sidebar__item, [data-m3-nav] a.sidebar-link').length"
    )


def test_compact_hides_the_drawer_behind_a_menu_button(signed_in):
    page = signed_in
    page.set_viewport_size(COMPACT)
    page.wait_for_timeout(200)
    assert page.locator("[data-m3-nav-toggle]").is_visible(), (
        "no menu button at compact width, so the drawer cannot be opened"
    )
    toggle = page.locator("[data-m3-nav-toggle]")
    assert toggle.get_attribute("aria-expanded") == "false"
    assert page.locator("[data-m3-nav]").get_attribute("aria-modal") == "true", (
        "the compact drawer should present as a modal dialog"
    )


def test_every_destination_is_reachable_once_the_drawer_opens(signed_in):
    """The defect this replaces: 4 of 7 destinations off-screen, no affordance."""
    page = signed_in
    page.set_viewport_size(COMPACT)
    page.wait_for_timeout(200)
    page.locator("[data-m3-nav-toggle]").click()
    page.wait_for_timeout(400)
    total = _total_items(page)
    assert total > 0
    assert _items_on_screen(page) == total, (
        f"only {_items_on_screen(page)} of {total} destinations are on screen"
    )


def test_escape_closes_the_drawer_and_returns_focus(signed_in):
    page = signed_in
    page.set_viewport_size(COMPACT)
    page.wait_for_timeout(200)
    page.locator("[data-m3-nav-toggle]").click()
    page.wait_for_timeout(350)
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    assert page.locator("[data-m3-nav-toggle]").get_attribute("aria-expanded") == "false"
    focused = page.evaluate(
        "() => document.activeElement && document.activeElement.hasAttribute('data-m3-nav-toggle')"
    )
    assert focused, "focus did not return to the menu button"


def test_content_behind_the_open_drawer_is_inert(signed_in):
    page = signed_in
    page.set_viewport_size(COMPACT)
    page.wait_for_timeout(200)
    page.locator("[data-m3-nav-toggle]").click()
    page.wait_for_timeout(350)
    # The two apps name the main region differently, so this resolves it the
    # same way the script does rather than assuming one id.
    inert = page.evaluate(
        """() => {
            const main =
                document.getElementById('main-content') ||
                document.querySelector('main.admin-main') ||
                document.querySelector('main');
            return main ? main.inert : null;
        }"""
    )
    assert inert is not None, "no main region found to check"
    assert inert, "main content is still reachable behind the modal drawer"


@pytest.mark.parametrize("viewport,label", [(MEDIUM, "medium"), (EXPANDED, "expanded")])
def test_rail_shows_every_destination_without_a_toggle(signed_in, viewport, label):
    page = signed_in
    page.set_viewport_size(viewport)
    page.wait_for_timeout(250)
    assert not page.locator("[data-m3-nav-toggle]").is_visible(), (
        f"{label}: the rail is permanent, so there should be no menu button"
    )
    total = _total_items(page)
    assert _items_on_screen(page) == total, (
        f"{label}: only {_items_on_screen(page)} of {total} destinations on screen"
    )
    width = page.evaluate(
        "() => document.querySelector('[data-m3-nav]').getBoundingClientRect().width"
    )
    assert 72 <= width <= 88, f"{label}: rail is {width}px, Material 3 specifies 80dp"


def test_large_window_keeps_the_standard_drawer(signed_in):
    page = signed_in
    page.set_viewport_size(LARGE)
    page.wait_for_timeout(250)
    assert not page.locator("[data-m3-nav-toggle]").is_visible()
    width = page.evaluate(
        "() => document.querySelector('[data-m3-nav]').getBoundingClientRect().width"
    )
    assert width >= 200, f"standard drawer is only {width}px"
    total = _total_items(page)
    assert _items_on_screen(page) == total


# ---------------------------------------------------------------- top app bar
#
# 55 Ethics templates have no sidebar. Their <header class="navbar"> is a top
# app bar carrying a title and, in 44 of them, a single Logout action. There
# are no destinations, so a drawer or rail would be the wrong component --
# there would be nothing to put in it. What they lacked was Material 3's
# navigation icon, which is why those form pages were dead ends.

APPBAR_ACCOUNT = ("student.ethics@demo.test", "ethics")


@pytest.fixture
def appbar_page(page, base_url):
    sign_in(page, base_url, APPBAR_ACCOUNT[0], system=APPBAR_ACCOUNT[1])
    page.wait_for_timeout(250)
    return page


def test_top_app_bar_matches_the_spec(appbar_page):
    page = appbar_page
    bar = page.locator(".navbar").first
    assert bar.count() > 0, "no top app bar on this page"
    height = page.evaluate(
        "() => document.querySelector('.navbar').getBoundingClientRect().height"
    )
    # 64dp, with room for the bar's own border and sub-pixel rounding.
    assert 60 <= height <= 72, f"top app bar is {height}px, Material 3 specifies 64dp"

    title = page.evaluate(
        """() => {
            const t = document.querySelector('.nav-title');
            if (!t) return null;
            const s = getComputedStyle(t);
            return { size: s.fontSize, line: s.lineHeight };
        }"""
    )
    if title:
        assert title["size"] == "22px", f"headline is {title['size']}, title-large is 22px"
        assert title["line"] == "28px", f"headline line-height is {title['line']}, expected 28px"


def test_top_app_bar_has_a_navigation_icon(appbar_page):
    """These pages had no way back in the chrome -- only Logout."""
    page = appbar_page
    back = page.locator("[data-m3-appbar-back]")
    assert back.count() > 0, "no navigation icon in the top app bar"
    target = page.evaluate(
        """() => {
            const el = document.querySelector('[data-m3-appbar-back]');
            if (el.hidden) return null;
            const box = el.getBoundingClientRect().height;
            const overlay = parseFloat(getComputedStyle(el, '::after').height) || 0;
            return Math.max(box, overlay);
        }"""
    )
    # Hidden is a valid state: the control is withheld when there is nowhere
    # to go back to, because a button that does nothing is worse than none.
    if target is not None:
        assert target >= 48, f"navigation icon hit area is {target}px, under 48dp"
