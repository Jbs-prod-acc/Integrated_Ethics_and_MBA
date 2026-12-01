"""The Material 3 token layer (stage 1).

Asserts the generated layer in `app/static/css/m3-tokens.css` is actually
served and internally sound. Nothing consumes these tokens yet -- stage 2
aliases the existing tokens onto them -- so these tests guard the contract
the migration is about to depend on.

Regenerate the layer with `python scripts/generate_m3_tokens.py`.
"""

import re

import pytest


# Tone pairs Material 3 guarantees are legible together.
CONTRAST_PAIRS = [
    ("primary", "on-primary"),
    ("primary-container", "on-primary-container"),
    ("secondary", "on-secondary"),
    ("secondary-container", "on-secondary-container"),
    ("tertiary", "on-tertiary"),
    ("tertiary-container", "on-tertiary-container"),
    ("error", "on-error"),
    ("error-container", "on-error-container"),
    ("surface", "on-surface"),
    ("surface-variant", "on-surface-variant"),
    ("background", "on-background"),
]

EXTENDED_PAIRS = [
    ("jbs-navy", "on-jbs-navy"),
    ("jbs-navy-container", "on-jbs-navy-container"),
    ("success", "on-success"),
    ("success-container", "on-success-container"),
    ("warning", "on-warning"),
    ("warning-container", "on-warning-container"),
]

WCAG_BODY_TEXT = 4.5


def _resolve(page, names, prefix):
    return page.evaluate(
        """([names, prefix]) => {
            const cs = getComputedStyle(document.documentElement);
            const out = {};
            names.forEach(n => out[n] = cs.getPropertyValue(prefix + n).trim());
            return out;
        }""",
        [names, prefix],
    )


def _luminance(value):
    h = value.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    channels = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_token_layer_is_served(page, base_url):
    """A stylesheet that 404s would leave every token silently empty."""
    page.goto(f"{base_url}/login", wait_until="networkidle")
    status = page.evaluate(
        """async () => {
            const link = [...document.querySelectorAll('link[rel=stylesheet]')]
              .find(l => l.href.includes('m3-tokens.css'));
            if (!link) return 'not linked';
            const r = await fetch(link.href);
            return r.status;
        }"""
    )
    assert status == 200, f"m3-tokens.css: {status}"


def test_core_colour_roles_are_published(page, base_url):
    page.goto(f"{base_url}/login", wait_until="networkidle")
    names = sorted({n for pair in CONTRAST_PAIRS for n in pair})
    tokens = _resolve(page, names, "--md-sys-color-")
    missing = [n for n, v in tokens.items() if not v]
    assert not missing, f"M3 colour roles not published: {missing}"


def test_brand_orange_is_preserved_in_the_palette(page, base_url):
    """The Fidelity variant exists to keep the brand colour exact.

    It lands on primary-container rather than primary: primary must carry
    4.5:1 against on-primary, and #ef820d on white is only 2.67:1.
    """
    page.goto(f"{base_url}/login", wait_until="networkidle")
    container = _resolve(page, ["primary-container"], "--md-sys-color-")["primary-container"]
    assert container.lower() == "#ef820d", (
        f"primary-container is {container}, expected the brand orange #ef820d. "
        "Has the source colour or scheme variant changed?"
    )


@pytest.mark.parametrize("background,foreground", CONTRAST_PAIRS)
def test_core_pairs_meet_wcag_body_text(page, base_url, background, foreground):
    page.goto(f"{base_url}/login", wait_until="networkidle")
    tokens = _resolve(page, [background, foreground], "--md-sys-color-")
    ratio = _contrast(tokens[background], tokens[foreground])
    assert ratio >= WCAG_BODY_TEXT, (
        f"{foreground} on {background} is {ratio:.2f}:1 "
        f"({tokens[foreground]} on {tokens[background]}), below {WCAG_BODY_TEXT}:1"
    )


@pytest.mark.parametrize("background,foreground", EXTENDED_PAIRS)
def test_custom_colours_meet_wcag_body_text(page, base_url, background, foreground):
    """Material 3 has no success or warning role; these are custom colours."""
    page.goto(f"{base_url}/login", wait_until="networkidle")
    tokens = _resolve(page, [background, foreground], "--md-extended-color-")
    ratio = _contrast(tokens[background], tokens[foreground])
    assert ratio >= WCAG_BODY_TEXT, (
        f"{foreground} on {background} is {ratio:.2f}:1, below {WCAG_BODY_TEXT}:1"
    )


def test_type_shape_and_elevation_scales_are_published(page, base_url):
    page.goto(f"{base_url}/login", wait_until="networkidle")
    probes = {
        "--md-sys-typescale-body-medium-size": "14px",
        "--md-sys-typescale-headline-large-size": "32px",
        "--md-sys-typescale-label-large-weight": "500",
        "--md-sys-shape-corner-medium": "12px",
        "--md-sys-shape-corner-full": "9999px",
        "--md-sys-state-hover-state-layer-opacity": "0.08",
    }
    found = page.evaluate(
        """(names) => {
            const cs = getComputedStyle(document.documentElement);
            const out = {};
            names.forEach(n => out[n] = cs.getPropertyValue(n).trim());
            return out;
        }""",
        list(probes),
    )
    for name, expected in probes.items():
        assert found[name] == expected, f"{name} is '{found[name]}', expected '{expected}'"
    elevation = page.evaluate(
        "() => getComputedStyle(document.documentElement).getPropertyValue('--md-sys-elevation-level2').trim()"
    )
    assert elevation and elevation != "none", "elevation level2 not published"


def test_dark_scheme_is_authored_but_not_active(page, base_url):
    """Dark is defined for stage 5 and must stay inert until then.

    The decision was to author both palettes and ship light only, so the dark
    block hangs off [data-bs-theme="dark"] rather than prefers-color-scheme,
    which would switch it on by itself.
    """
    page.goto(f"{base_url}/login", wait_until="networkidle")
    assert page.evaluate("() => document.documentElement.dataset.bsTheme || ''") != "dark"

    light = _resolve(page, ["surface"], "--md-sys-color-")["surface"]
    dark = page.evaluate(
        """() => {
            document.documentElement.setAttribute('data-bs-theme', 'dark');
            const v = getComputedStyle(document.documentElement)
                        .getPropertyValue('--md-sys-color-surface').trim();
            document.documentElement.removeAttribute('data-bs-theme');
            return v;
        }"""
    )
    assert dark, "no dark scheme authored"
    assert dark != light, f"dark surface matches light ({light}); the dark block is not applying"
    assert _luminance(dark) < _luminance(light), (
        f"dark surface {dark} is lighter than light surface {light}"
    )
