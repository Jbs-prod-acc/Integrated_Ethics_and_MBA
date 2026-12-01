"""Visual-regression helpers: capture a stable screenshot and diff it.

This is the safety net for the Material 3 migration. A token swap touches
every surface at once, so the only practical way to know what changed is to
compare rendered pixels against a committed baseline.

Baselines live in `tests/e2e/baselines/` and ARE committed; they are the
reference, so they cannot be gitignored like the run output. They are
viewport-sized rather than full-page, which keeps them small and far more
stable than a 5000px-tall dashboard capture.

Regenerate them deliberately, never casually:

    UPDATE_BASELINES=1 python -m pytest tests/e2e/test_visual_regression.py

Review the resulting diff before committing: an updated baseline is a
statement that the new rendering is correct.
"""

import os
from pathlib import Path

import numpy as np
from PIL import Image

from .conftest import SCREENSHOT_DIR


BASELINE_DIR = Path(__file__).resolve().parent / "baselines"
DIFF_DIR = SCREENSHOT_DIR / "visual_diffs"

UPDATING = os.getenv("UPDATE_BASELINES", "").lower() in {"1", "true", "yes"}

# Anti-aliasing and sub-pixel text rendering make a handful of channels wobble
# between otherwise identical renders, so compare with a small tolerance and
# judge on the proportion of pixels that genuinely moved.
CHANNEL_TOLERANCE = 12
MAX_DIFF_RATIO = 0.002  # 0.2% of pixels

# Elements whose content is not deterministic between runs.
VOLATILE_SELECTORS = [
    ".jbs-tour-launch",  # label depends on localStorage ("New here?" or not)
]


def capture(page, name):
    """Screenshot the viewport with volatile regions masked out."""
    # Webfonts settling after first paint are a classic source of flapping.
    page.evaluate("async () => { await document.fonts.ready; }")
    masks = [page.locator(sel) for sel in VOLATILE_SELECTORS]
    return page.screenshot(
        animations="disabled",
        caret="hide",
        mask=masks,
        full_page=False,
    )


def assert_matches_baseline(page, name):
    """Compare the current render against the committed baseline for `name`."""
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    current_bytes = capture(page, name)
    baseline_path = BASELINE_DIR / f"{name}.png"

    if UPDATING or not baseline_path.exists():
        baseline_path.write_bytes(current_bytes)
        if not UPDATING:
            # Writing a missing baseline silently would let a broken page
            # become the reference, so say so loudly.
            raise AssertionError(
                f"No baseline for '{name}'; wrote one from this run.\n"
                f"Inspect {baseline_path} and re-run to confirm it is correct."
            )
        return

    DIFF_DIR.mkdir(parents=True, exist_ok=True)
    current_path = DIFF_DIR / f"{name}.current.png"
    current_path.write_bytes(current_bytes)

    baseline = Image.open(baseline_path).convert("RGB")
    current = Image.open(current_path).convert("RGB")

    if baseline.size != current.size:
        raise AssertionError(
            f"'{name}' changed size: baseline {baseline.size}, now {current.size}. "
            "A layout change this large is never an anti-aliasing artefact."
        )

    a = np.asarray(baseline, dtype=np.int16)
    b = np.asarray(current, dtype=np.int16)
    moved = (np.abs(a - b).max(axis=2) > CHANNEL_TOLERANCE)
    ratio = float(moved.mean())

    if ratio > MAX_DIFF_RATIO:
        # Paint the changed pixels red over a dimmed copy so the diff is
        # readable at a glance rather than a field of noise.
        overlay = (np.asarray(current, dtype=np.int16) * 0.35).astype(np.uint8)
        overlay[moved] = [255, 0, 0]
        diff_path = DIFF_DIR / f"{name}.diff.png"
        Image.fromarray(overlay).save(diff_path)
        raise AssertionError(
            f"'{name}' differs from its baseline: {ratio:.3%} of pixels moved "
            f"(limit {MAX_DIFF_RATIO:.1%}).\n"
            f"  baseline: {baseline_path}\n"
            f"  current:  {current_path}\n"
            f"  diff:     {diff_path}\n"
            "If the change is intended, re-run with UPDATE_BASELINES=1."
        )
