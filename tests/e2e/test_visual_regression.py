"""Pixel baselines for the surfaces the Material 3 migration will touch.

Deliberately a curated set rather than every page: these are the surfaces
that carry the shared chrome (sidebar, navbar, cards, forms, tables), so a
token-level change shows up here first.
"""

import pytest

from .conftest import sign_in
from .visual import assert_matches_baseline


DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}

# (name, account, system, viewport)
SURFACES = [
    ("login_desktop", None, None, DESKTOP),
    ("login_phone", None, None, PHONE),
    ("student_desktop", "workflow.student@demo.test", "mba", DESKTOP),
    ("student_phone", "workflow.student@demo.test", "mba", PHONE),
    ("scholar_desktop", "workflow.supervisor@demo.test", "mba", DESKTOP),
    ("admin_desktop", "workflow.admin@demo.test", "mba", DESKTOP),
    ("ethics_student_desktop", "student.ethics@demo.test", "ethics", DESKTOP),
    ("ethics_student_phone", "student.ethics@demo.test", "ethics", PHONE),
    # Bootstrap-heavy: this is where the m3-bootstrap-bridge is visible, so it
    # is the surface that catches a regression in the bridge.
    ("ethics_chair_desktop", "workflow.mainadmin@demo.test", "ethics", DESKTOP),
]


@pytest.mark.parametrize("name,account,system,viewport", SURFACES)
def test_surface_matches_baseline(page, base_url, name, account, system, viewport):
    page.set_viewport_size(viewport)
    if account is None:
        page.goto(f"{base_url}/login", wait_until="networkidle")
    else:
        sign_in(page, base_url, account, system=system)
        page.wait_for_load_state("networkidle")
    assert_matches_baseline(page, name)
