"""The Bootstrap bridge that carries Material 3 into the Ethics app.

The Ethics app has 105 standalone templates and 11,512 lines of CSS embedded
in <style> blocks, so it cannot be restyled by a token swap. What it does
have is 1,589 Bootstrap class uses across 83 templates, and Bootstrap 5.3 is
variable-driven -- so `m3-bootstrap-bridge.css` restyles those without any
markup changing.

Known limit, asserted nowhere because it is a fact about coverage rather
than a behaviour: the bridge only reaches elements that actually carry
Bootstrap classes. Anything styled by a template's own <style> block
overrides it, and stays un-migrated until the Stage 3 consolidation.
"""

import re

import pytest

from .conftest import sign_in


def _rgb(value):
    value = value.strip()
    if value.startswith("#"):
        h = value[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(int(float(n)) for n in re.findall(r"[\d.]+", value)[:3])


def _contrast(a, b):
    def lum(rgb):
        ch = [c / 255 for c in rgb]
        ch = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


@pytest.fixture
def ethics_page(page, base_url):
    sign_in(page, base_url, "workflow.reviewer@demo.test", system="ethics")
    page.wait_for_load_state("networkidle")
    return page


# Each assertion runs against a page that actually contains the element it
# checks; a skipped test here would be false comfort.
BUTTON_SURFACES = {
    "btn-primary": ("student.ethics@demo.test", ".btn-primary"),
    "full-size-btn": ("workflow.mainadmin@demo.test", ".btn:not(.btn-sm)"),
}


def test_bridge_is_served_on_ethics_pages(ethics_page):
    status = ethics_page.evaluate(
        """async () => {
            const link = [...document.querySelectorAll('link[rel=stylesheet]')]
              .find(l => l.href.includes('m3-bootstrap-bridge.css'));
            if (!link) return 'not linked';
            return (await fetch(link.href)).status;
        }"""
    )
    assert status == 200, f"bridge on an Ethics page: {status}"


def test_bootstrap_globals_are_mapped_to_material3(ethics_page):
    """These are the variables tables, forms, cards and links chain to."""
    values = ethics_page.evaluate(
        """() => {
            const cs = getComputedStyle(document.documentElement);
            const names = ['--bs-primary','--bs-body-bg','--bs-body-color',
                           '--bs-border-color','--bs-link-color'];
            const out = {};
            names.forEach(n => out[n] = cs.getPropertyValue(n).trim());
            out.m3Primary = cs.getPropertyValue('--md-sys-color-primary').trim();
            out.m3Surface = cs.getPropertyValue('--md-sys-color-surface').trim();
            return out;
        }"""
    )
    assert _rgb(values["--bs-primary"]) == _rgb(values["m3Primary"]), (
        f"--bs-primary is {values['--bs-primary']}, not the M3 primary "
        f"{values['m3Primary']}"
    )
    assert _rgb(values["--bs-body-bg"]) == _rgb(values["m3Surface"])
    assert values["--bs-border-color"], "--bs-border-color not mapped"


def test_bootstrap_primary_button_uses_the_brand_fill(page, base_url):
    """Bootstrap compiles .btn-primary colours as literals upstream.

    Overriding --bs-primary alone does nothing to it, which is why the bridge
    overrides --bs-btn-* per variant. This asserts that actually took, and
    that Ethics matches the MBA app's brand-fill decision rather than
    drifting to a different primary.
    """
    account, selector = BUTTON_SURFACES["btn-primary"]
    sign_in(page, base_url, account, system="ethics")
    page.wait_for_load_state("networkidle")
    btn = page.evaluate(
        """(sel) => {
            const el = document.querySelector(sel);
            if (!el) return null;
            const s = getComputedStyle(el);
            return {bg: s.backgroundColor, fg: s.color};
        }""",
        selector,
    )
    assert btn is not None, f"no {selector} on {page.url} to verify the bridge against"
    assert _rgb(btn["bg"]) == (239, 130, 13), (
        f"Bootstrap primary button is {btn['bg']}, expected the brand orange"
    )
    ratio = _contrast(_rgb(btn["bg"]), _rgb(btn["fg"]))
    assert ratio >= 4.5, f"Bootstrap primary button is {ratio:.2f}:1"


def test_bootstrap_buttons_meet_the_touch_target(page, base_url):
    """Every Bootstrap button must have 48dp of hit area.

    Material 3 draws a filled button at 40dp and meets the 48dp target with an
    overlay, so the button's own box is expected to be smaller than the
    target. This measures the overlay; an earlier version measured the box and
    so required the button to be drawn at the target size.
    """
    account, selector = BUTTON_SURFACES["full-size-btn"]
    sign_in(page, base_url, account, system="ethics")
    page.wait_for_load_state("networkidle")
    targets = page.evaluate(
        """(sel) => [...document.querySelectorAll(sel)]
                 .map(el => {
                     const box = el.getBoundingClientRect().height;
                     const overlay =
                         parseFloat(getComputedStyle(el, '::after').height) || 0;
                     return { box, effective: Math.max(box, overlay) };
                 })
                 .filter(m => m.box > 0)""",
        selector,
    )
    assert targets, f"no {selector} on {page.url} to measure"
    worst = min(targets, key=lambda m: m["effective"])
    assert worst["effective"] >= 48, (
        f"smallest .btn hit area is {worst['effective']}px "
        f"(button box {worst['box']}px), under M3's 48dp"
    )
