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


def test_primary_token_resolves_to_a_single_value(page, base_url):
    """app.css declares :root twice; the later block wins.

    Pinning the effective value here means the duplicate cannot be edited in
    isolation without a test failing, which is exactly the trap Stage 1
    removes by collapsing the two blocks into one.
    """
    page.goto(f"{base_url}/login", wait_until="networkidle")
    primary = _root_tokens(page)["--primary"]
    assert _to_rgb(primary) == (247, 148, 29), (
        f"--primary resolved to {primary}. If this was deliberate, update the "
        "expectation; if not, the two :root blocks in app.css have diverged."
    )


def test_primary_button_is_driven_by_the_primary_token(page, base_url):
    """The linkage that makes a token swap propagate instead of doing nothing."""
    page.goto(f"{base_url}/login", wait_until="networkidle")
    token = _root_tokens(page)["--primary"]
    background = page.evaluate(
        "() => getComputedStyle(document.querySelector('button.primary-button.login-btn')).backgroundColor"
    )
    assert _to_rgb(background) == _to_rgb(token), (
        f"sign-in button is {background} but --primary is {token}; "
        "the button is painted with a literal and will ignore a token change."
    )


def test_primary_button_radius_is_driven_by_a_radius_token(page, base_url):
    page.goto(f"{base_url}/login", wait_until="networkidle")
    tokens = _root_tokens(page)
    radius = page.evaluate(
        "() => getComputedStyle(document.querySelector('button.primary-button.login-btn')).borderRadius"
    )
    assert radius.split()[0] in {tokens["--radius-sm"], tokens["--radius-md"]}, (
        f"sign-in button radius {radius} matches no radius token "
        f"(sm={tokens['--radius-sm']}, md={tokens['--radius-md']})"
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
