"""The design-token contract.

Material 3 works by routing every colour, radius and elevation through a
named token. That only holds if components actually *consume* the tokens
instead of repeating literals, so these tests assert the linkage: a
component's computed style must equal the token's resolved value.

They are what stops the 570 hardcoded hex values in app.css creeping back in
during the migration, and they are why a Stage 1 token swap can be trusted to
propagate.
"""

import re

import pytest

from .conftest import sign_in


# Tokens the MBA shell is expected to expose. Material 3 role names are added
# in Stage 1; this is the current, pre-migration contract.
REQUIRED_TOKENS = [
    "--primary",
    "--primary-strong",
    "--primary-soft",
    "--surface",
    "--surface-alt",
    "--border",
    "--border-strong",
    "--text",
    "--text-muted",
    "--success",
    "--danger",
    "--warning",
    "--radius-sm",
    "--radius-md",
]


def _root_tokens(page):
    return page.evaluate(
        """(names) => {
            const cs = getComputedStyle(document.documentElement);
            const out = {};
            names.forEach(n => out[n] = cs.getPropertyValue(n).trim());
            return out;
        }""",
        REQUIRED_TOKENS,
    )


def _to_rgb(value):
    """Normalise '#rrggbb' or 'rgb(r, g, b)' to an (r, g, b) tuple."""
    value = value.strip()
    if value.startswith("#"):
        h = value[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    nums = re.findall(r"[\d.]+", value)
    return tuple(int(float(n)) for n in nums[:3])


def test_every_required_token_is_defined(page, base_url):
    page.goto(f"{base_url}/login", wait_until="networkidle")
    tokens = _root_tokens(page)
    missing = [name for name, value in tokens.items() if not value]
    assert not missing, f"tokens declared nowhere on :root: {missing}"


def test_primary_token_is_an_alias_onto_material3(page, base_url):
    """Since stage 2a, --primary is the Material 3 `primary` role.

    It is mapped to the foreground role on purpose: --primary is consumed as
    a text colour in six places, and the brand orange cannot carry text
    (2.67:1 on white). Fills go through --primary-fill instead.
    """
    page.goto(f"{base_url}/login", wait_until="networkidle")
    primary = _root_tokens(page)["--primary"]
    m3_primary = page.evaluate(
        "() => getComputedStyle(document.documentElement)"
        ".getPropertyValue('--md-sys-color-primary').trim()"
    )
    assert _to_rgb(primary) == _to_rgb(m3_primary), (
        f"--primary is {primary} but --md-sys-color-primary is {m3_primary}; "
        "the alias has been broken, so palette changes will stop propagating."
    )


def test_primary_button_is_driven_by_the_brand_fill_pair(page, base_url):
    """The linkage that makes a token swap propagate instead of doing nothing.

    The button must use --primary-fill *and* --on-primary-fill together.
    Taking the fill without its paired foreground is how the 2.28:1 defect
    that shipped before the migration came about.
    """
    page.goto(f"{base_url}/login", wait_until="networkidle")
    tokens = page.evaluate(
        """() => {
            const cs = getComputedStyle(document.documentElement);
            const btn = getComputedStyle(document.querySelector('button.primary-button.login-btn'));
            return {
                fill: cs.getPropertyValue('--primary-fill').trim(),
                onFill: cs.getPropertyValue('--on-primary-fill').trim(),
                bg: btn.backgroundColor,
                fg: btn.color,
            };
        }"""
    )
    assert _to_rgb(tokens["bg"]) == _to_rgb(tokens["fill"]), (
        f"sign-in button background is {tokens['bg']} but --primary-fill is "
        f"{tokens['fill']}; it is painted with a literal."
    )
    assert _to_rgb(tokens["fg"]) == _to_rgb(tokens["onFill"]), (
        f"sign-in button text is {tokens['fg']} but --on-primary-fill is "
        f"{tokens['onFill']}; the fill and its foreground have been separated."
    )


def test_primary_button_meets_contrast(page, base_url):
    """The regression guard for the defect the migration fixed.

    Before stage 2 this button was #F7941D under white text: 2.28:1, a WCAG
    failure at any size.
    """
    page.goto(f"{base_url}/login", wait_until="networkidle")
    colours = page.evaluate(
        """() => {
            const s = getComputedStyle(document.querySelector('button.primary-button.login-btn'));
            return {bg: s.backgroundColor, fg: s.color};
        }"""
    )

    def luminance(rgb):
        channels = [c / 255 for c in rgb]
        channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    a, b = luminance(_to_rgb(colours["bg"])), luminance(_to_rgb(colours["fg"]))
    ratio = (max(a, b) + 0.05) / (min(a, b) + 0.05)
    assert ratio >= 4.5, (
        f"sign-in button is {ratio:.2f}:1 ({colours['fg']} on {colours['bg']})"
    )


def test_primary_button_radius_is_driven_by_a_radius_token(page, base_url):
    page.goto(f"{base_url}/login", wait_until="networkidle")
    tokens = _root_tokens(page)
    radius = page.evaluate(
        "() => getComputedStyle(document.querySelector('button.primary-button.login-btn')).borderRadius"
    )
    # Material 3 draws a filled button at corner-full, not at one of the small
    # corner steps. The earlier version of this assertion listed only sm and md,
    # which made the spec shape look like a defect.
    shape = page.evaluate(
        """() => {
            const cs = getComputedStyle(document.documentElement);
            return ["--radius-sm", "--radius-md", "--radius-lg",
                    "--md-sys-shape-corner-full"]
                .map(n => cs.getPropertyValue(n).trim()).filter(Boolean);
        }"""
    )
    allowed = set(shape)
    assert radius.split()[0] in allowed, (
        f"sign-in button radius {radius} matches no shape token (allowed: {sorted(allowed)})"
    )


@pytest.mark.parametrize(
    "account,system",
    [
        ("workflow.student@demo.test", "mba"),
        ("workflow.admin@demo.test", "mba"),
    ],
)
def test_shell_background_is_token_driven(page, base_url, account, system):
    """The app shell must not hardcode its own surface colour."""
    sign_in(page, base_url, account, system=system)
    tokens = _root_tokens(page)
    known = {_to_rgb(tokens[n]) for n in ("--surface", "--surface-alt", "--surface-tint")
             if tokens.get(n)}
    body_bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
    # A gradient resolves to 'rgba(0, 0, 0, 0)' on the element itself, which is
    # legitimate: the paint comes from background-image, not background-color.
    if body_bg not in ("rgba(0, 0, 0, 0)", "transparent"):
        assert _to_rgb(body_bg) in known, (
            f"body background {body_bg} is not any surface token {known}"
        )
