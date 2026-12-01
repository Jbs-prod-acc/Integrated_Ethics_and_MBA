# Material 3 migration plan

Adopting Google's Material 3 (Material You) across the MBA app, with the
Ethics app deferred until it can be consolidated.

**Decisions taken up front** (2026-12-01):

| Decision | Choice | Why |
|---|---|---|
| Scope | MBA first, Ethics later | A token swap propagates through MBA and reaches almost nothing in Ethics. See [Why the two apps differ](#why-the-two-apps-differ). |
| Depth | Token layer + Bootstrap remap | No build pipeline exists, and 1,367 Bootstrap-classed elements can inherit M3 without markup changes. |
| Dark mode | Author both palettes, ship light | Defining dark while we are in the colour system is cheap; QA'ing it is not. |

---

## Why the two apps differ

Measured, not estimated:

| | MBA app | Ethics app |
|---|---|---|
| Templates | 50 | 114 |
| Use `{% extends %}` | 34 | **9** |
| Templates with their own `<style>` | 3 (173 lines) | **76 (11,512 lines)** |
| Load Bootstrap individually | 4 | **102** |
| Hardcoded hex vs `var()` | 570 vs 220 | 32 vs 3 |

MBA has a shared `base.html` and a real token layer, so changing a token
changes the app. Ethics has 105 standalone templates, each with its own
Bootstrap CDN link and its own embedded stylesheet; a token change there
reaches almost nothing. That single difference is why the two apps are
sequenced separately rather than migrated together.

Additional debt found while surveying:

- `form_a.css`, `form_b.css`, `styles.css` and `supervisor.css` each exist in
  **three** copies across `app/static/css/`,
  `app/ethics_production_app/static/css/` and a nested `.../static/css/css/`.
- `app.css` declares `:root` **twice** (lines ~4906 and ~6092) with different
  values. The second wins, so `--primary` is `#F7941D` and the `#ef820d` in
  the first block is dead.
- 45 `!important` declarations, ~1,000 inline `style=""` attributes, and
  fonts spread across Arial, Inter, Segoe UI and Times New Roman.
- No `prefers-color-scheme` support anywhere.

---

## Stage 0 — Safety net ✅ done

A token swap touches every surface at once, so the only practical way to know
what changed is to compare rendered pixels. Delivered:

- **Visual regression** (`tests/e2e/visual.py`,
  `tests/e2e/test_visual_regression.py`) — 8 committed baselines covering
  login, student, scholar, admin and Ethics student at 1440px and 390px.
  Viewport-sized rather than full-page, which keeps them stable and small.
  Volatile regions (the page-tour button, whose label depends on
  `localStorage`) are masked.
- **Token contract** (`tests/e2e/test_design_tokens.py`) — asserts components
  genuinely *consume* tokens, e.g. the sign-in button's computed background
  equals `--primary`. This is what makes a Stage 1 token swap trustworthy, and
  what stops the 570 hardcoded hex values creeping back.
- **M3 readiness** (`tests/e2e/test_m3_readiness.py`) — the gaps between today
  and M3, as `xfail(strict=True)`. They flip to failures the moment a stage
  closes them, so the file shrinks as the migration lands.

**The harness was verified to fire**, not just to pass: temporarily changing
`--primary` to `#1565C0` failed 3 visual baselines and the token contract, and
produced a readable diff image. A safety net that never fires is worse than
none.

### The M3 gaps currently recorded

| Gap | Detail | Closes in |
|---|---|---|
| Touch targets | Sign-in button is 46.2px; M3 requires 48dp | Stage 2 |
| Touch targets | Sidebar nav items are 42px — under WCAG 44 *and* M3 48 | Stage 2 |
| Colour roles | No `--md-sys-color-*` roles exist | Stage 1 |

> The suite's existing accessibility check stays at 44px (WCAG) and passes
> today. It was **not** raised to 48px, because that would have turned the
> suite red at the exact moment we need it green as a reference.

---

## Stage 1 — Author the token layer

One new file, `app/static/css/m3-tokens.css`, consumed by nothing at first —
so it carries no visual risk and can be reviewed on its own.

**Generate the palette; do not eyeball it.** Source colour `#ef820d` (JBS
orange), secondary `#022169` (navy). Tonal palettes must come from the
official HCT algorithm via `material-color-utilities` or Material Theme
Builder. Hand-picked tints will not satisfy M3's contrast guarantees, which
is the whole reason the system exists.

Emit the full role set: `primary` / `on-primary` / `primary-container` /
`on-primary-container` and the same for secondary and tertiary; the
`surface-container-{lowest,low,base,high,highest}` ramp; `outline` and
`outline-variant`; `error` roles; plus the type scale (display / headline /
title / body / label), shape scale (4/8/12/16/28px), elevation levels 0–5,
state-layer opacities (hover 8%, focus 10%, pressed 10%) and motion tokens.

Also collapse the two `:root` blocks in `app.css` into one.

**Two things to settle here, not later:**

- M3 has **no `success` or `warning` role**. The existing `--success` and
  `--warning` must become M3 *custom colours* with their own generated tonal
  palettes, or they will drift outside the system.
- `--primary-strong` has no M3 equivalent either; it maps to a specific tone
  step, not a role.

**Acceptance:** `test_material3_colour_roles_are_published` flips from xfail
to pass. No visual baseline moves.

---

## Stage 2 — MBA migration

Two sub-steps, deliberately separate so each can be reverted alone.

**2a — Alias, don't rewrite.** Point the existing 19 tokens at M3 roles
(`--primary: var(--md-sys-color-primary)`). The 220 existing `var()` call
sites inherit M3 immediately. Highest-leverage change in the plan, and
reversible in one commit.

**2b — Bootstrap remap.** Map `--bs-primary`, `--bs-body-bg`,
`--bs-border-color`, `--bs-border-radius` and friends onto M3 roles. The 1,367
Bootstrap-classed elements then inherit M3 without their markup changing.

Then component by component against the baselines: buttons → cards →
nav/sidebar → forms → tables → dialogs. Replace hardcoded hex as each
component is touched, not in one sweep.

**Clear the 45 `!important` declarations as you go.** M3 renders interaction
as translucent state layers; an `!important` background means hover and focus
silently do nothing. This is the likeliest source of "it looks right but feels
broken". `test_sidebar_item_has_a_hover_state_layer` guards the one that
currently works.

**Raise touch targets to 48dp** and delete the two xfail markers.

**Typography:** M3 specifies Roboto / Roboto Flex. **Check JBS brand
guidelines before baking this in.** If the brand mandates another face, keep
the M3 type *scale* and swap the family — that is still legitimate M3.

**Acceptance:** all M3 readiness xfails gone; visual baselines updated
deliberately, with the diff reviewed per surface.

---

## Stage 3 — Ethics consolidation (deferred)

Not styling — a refactor, and it delivers **no visible change**. It has to be
justified as maintenance debt, not as design work.

- Introduce a real base layout and migrate the 105 standalone templates onto it.
- Hoist 11,512 lines of embedded `<style>` into shared stylesheets and dedupe.
- Delete the triplicated `form_a` / `form_b` / `styles` / `supervisor` copies.
- Remove the per-template Bootstrap CDN links in favour of one in the base.

Sequenced after Stage 2 on purpose: by then the token layer has been proven on
a real app, so the decision to fund this is made with evidence rather than on
faith.

## Stage 4 — Ethics M3 styling

Cheap once Stage 3 lands: the same alias-and-remap approach as Stage 2.

## Stage 5 — Dark mode

The palette already exists from Stage 1. Bootstrap 5.3's
`[data-bs-theme="dark"]` mechanism maps cleanly onto M3's light and dark
schemes, so the wiring is small. The cost is QA across every role and
breakpoint, which is why it is last.

---

## Running the gates

```bash
# Everything
.venv/bin/python -m pytest tests/e2e/ -q

# Just the safety net
.venv/bin/python -m pytest tests/e2e/test_visual_regression.py tests/e2e/test_design_tokens.py -q

# After an intended visual change: review the diffs, then re-baseline
UPDATE_BASELINES=1 .venv/bin/python -m pytest tests/e2e/test_visual_regression.py
```

Baselines are committed in `tests/e2e/baselines/`; run output and diff images
go to the gitignored `docs/playwright_e2e_screenshots/`.

**Known limitation:** baselines are environment-specific. Font rasterisation
differs between machines and OS versions, so baselines generated on one
machine may show small diffs on another. They were generated on macOS with
Playwright's bundled Chromium. If this ever moves to CI, generate baselines
inside the same container the checks run in.
