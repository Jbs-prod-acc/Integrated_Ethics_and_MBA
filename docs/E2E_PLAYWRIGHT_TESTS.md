# Playwright end-to-end tests

Browser-driven tests that exercise the integrated MBA + Ethics application the
way a real user meets it: a Chromium browser, the actual login form, real
session cookies, real redirects and real client-side JavaScript.

These complement the existing `tests/*.py` suite rather than replacing it. The
unit/integration tests use the Flask test client, which never renders a
template or runs a line of JavaScript. These tests do both.

- **Location:** `tests/e2e/`
- **Screenshots:** `docs/playwright_e2e_screenshots/`
- **Status at last run (2026-12-01):** 79 passed, 2 xfailed, 0 failed.
  The 2 xfails are recorded Material 3 gaps, not defects — see
  [docs/MATERIAL3_MIGRATION_PLAN.md](MATERIAL3_MIGRATION_PLAN.md).

The suite found four real responsive defects on its first run; all are now
fixed. See [Defects this suite found](#defects-this-suite-found) for what they
were, in case the same patterns reappear.

---

## Running the suite

### 1. Install

Playwright needs both the Python package and a browser binary. The browser is
a separate ~100 MB download that `pip` does not fetch for you.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium
```

### 2. Start the app

The suite drives a *running* server over HTTP; it does not import the Flask
app. Start the local demo workspace in one terminal:

```bash
.venv/bin/python scripts/run_local_demo.py --port 5003
```

This runs against a seeded SQLite database (`instance/workflow-demo.db`) and
blanks the SMTP and Entra ID settings, so it cannot touch production data or
send real email. It seeds 19 demo accounts.

### 3. Run the tests

```bash
.venv/bin/python -m pytest tests/e2e/ -q
```

Useful variations:

```bash
# Watch it happen in a real browser window
.venv/bin/python -m pytest tests/e2e/ --headed --slowmo 400

# One area only
.venv/bin/python -m pytest tests/e2e/test_responsive_e2e.py -v

# Point at a different instance (staging, another port)
E2E_BASE_URL=http://127.0.0.1:8000 .venv/bin/python -m pytest tests/e2e/
```

If the server is not running, every test fails immediately with an explicit
message naming the command to start it, rather than a wall of timeouts.

---

## What the tests cover

### `test_auth_e2e.py` — authentication and session

| Test | Asserts |
|---|---|
| `test_login_page_renders_required_controls` | CSRF token, workspace selector, email, password and submit all present |
| `test_workspace_selector_offers_both_systems` | The selector offers exactly `mba` and `ethics` |
| `test_root_redirects_to_mba_workspace` | `/` funnels an anonymous visitor to `/login` |
| `test_protected_pages_reject_anonymous_visitors` | 4 dashboards each redirect to login without a session |
| `test_wrong_password_is_refused` | A bad password creates no session |
| `test_unknown_account_is_refused` | An unknown address creates no session |
| `test_valid_login_then_logout_clears_the_session` | After logout the dashboard is genuinely unreachable, not just redirected away from |
| `test_dashboard_raises_no_uncaught_javascript` | No uncaught JS exceptions on the student dashboard |

### `test_dashboards_e2e.py` — role-based routing

Every seeded role must land on its own workspace. The expected landing pages
were captured from the running application, so a regression in either the role
check or the redirect chain fails these tests.

| Account | Workspace | Lands on | Title |
|---|---|---|---|
| `workflow.student@demo.test` | mba | `/mba/student-dashboard` | MBA Student Dashboard |
| `student.draft@demo.test` | mba | `/mba/student-dashboard` | MBA Student Dashboard |
| `workflow.supervisor@demo.test` | mba | `/mba/scholar-dashboard` | MBA Scholar Dashboard |
| `workflow.scholarboth@demo.test` | mba | `/mba/scholar-dashboard` | MBA Scholar Dashboard |
| `workflow.hdc@demo.test` | mba | `/mba/hdc-dashboard` | MBA HDC Dashboard |
| `workflow.examiner1@demo.test` | mba | `/mba/examiner-dashboard` | MBA Examiner Dashboard |
| `workflow.examiner2@demo.test` | mba | `/mba/examiner-dashboard` | MBA Examiner Dashboard |
| `workflow.maintenance@demo.test` | mba | `/mba/maintenance/security` | MBA Security Maintenance |
| `workflow.admin@demo.test` | mba | `/mba/admin-dashboard?panel=overview` | MBA Admin Dashboard |
| `workflow.mainadmin@demo.test` | mba | `/mba/admin-dashboard?panel=overview` | MBA Admin Dashboard |
| `student.ethics@demo.test` | ethics | `/ethics/student-dashboard` | Dashboard \| JBS Ethics System |
| `workflow.reviewer@demo.test` | ethics | `/ethics/review_dashboard` | Reviewer Dashboard \| JBS Ethics |

Also covered: the student dashboard renders its core panels, the admin
dashboard opens on its overview panel, and a student is refused the admin
dashboard (role *separation*, not merely role routing).

> **Note on the workspace selector.** An account only authenticates against its
> own system. `workflow.reviewer@demo.test` is Ethics-only and is bounced back
> to `/login` if submitted with `system=mba`. That is correct behaviour, and
> the tests encode it.

### `test_cross_system_e2e.py` — the MBA ↔ Ethics hand-off

MBA and Ethics are two separate Flask applications mounted in one process. A
user crosses between them through a signed single-use SSO token:

```
/switch/ethics  →  /switch/ethics-sso?token=…  →  /ethics/sso-login?token=…  →  dashboard
```

This is the most fragile part of the integration, so it is asserted directly:
a signed-in MBA user must reach an `/ethics/` page without being asked to sign
in again. Anonymous access to Ethics pages is refused, and the Ethics
dashboard must raise no uncaught JavaScript.

### `test_responsive_e2e.py` — phone width

Checked at **390 px** (iPhone 14 class), the narrowest width the project
targets. Asserts no horizontal scroll on the login page and four dashboards,
and that the sign-in button meets the 44 px minimum touch target.

Horizontal scroll at this width is the usual symptom of a fixed-width table or
a wide nav, and it makes a page unusable on a phone.

### `test_visual_regression.py` — pixel baselines

Eight committed baselines (login, student, scholar, admin and Ethics student
at 1440px and 390px) compared per run, so a change to shared CSS cannot
silently alter a surface nobody opened. Baselines live in
`tests/e2e/baselines/` and **are committed** — they are the reference.

Viewport-sized rather than full-page: a 5,000px-tall dashboard capture is both
huge and fragile. The page-tour button is masked, since its label depends on
`localStorage`.

```bash
# After an intended visual change: review the diff, then re-baseline
UPDATE_BASELINES=1 python -m pytest tests/e2e/test_visual_regression.py
```

On failure you get the current render and a diff image — changed pixels in red
over a dimmed page — written to `docs/playwright_e2e_screenshots/visual_diffs/`.

> Baselines are environment-specific. Font rasterisation differs between
> machines, so baselines generated elsewhere may show small diffs. These were
> made on macOS with Playwright's bundled Chromium.

### `test_design_tokens.py` — the design-token contract

Asserts that components genuinely *consume* design tokens rather than
repeating literals: the sign-in button's computed background must equal
`--primary`, its radius must match a radius token, and the shell background
must be a surface token.

This is what makes a Material 3 token swap trustworthy — a component painted
with a hardcoded colour would ignore it — and what stops the 570 hardcoded hex
values in `app.css` creeping back.

It also pins `--primary` to its effective value, because `app.css` declares
`:root` twice with different values and the later block wins.

### `test_m3_tokens.py` — the Material 3 token layer

Guards `app/static/css/m3-tokens.css` (stage 1): that it is actually served,
that the colour roles and the type/shape/elevation/state-layer scales are
published, that the brand orange is still exactly `#ef820d` at
`primary-container`, and that the dark scheme is authored but stays inert.

Most usefully, it asserts **every** foreground/background pairing meets 4.5:1,
one test per pair, so a future palette regeneration cannot quietly ship an
illegible combination.

### `test_m3_readiness.py` — Material 3 gaps

Requirements the app does not yet meet, as `xfail(strict=True)`. Strictness is
the point: when a stage closes a gap the test passes, pytest reports XPASS as
a failure, and the marker gets deleted — so the file shrinks as the migration
lands instead of going stale.

Currently recorded: the sign-in button is 46.2px and sidebar items are 42px
against M3's 48dp requirement. The colour-roles gap was closed by stage 1 and
its marker deleted, which is the pattern working as intended.

---

## Defects this suite found

All four are **fixed**. Recorded here because each is a pattern that tends to
come back, and the tests above are what will catch it.

### 1. Ethics navbar forced the page 1222px wide — was severe

Two hacks worked together: `.nav-content` carried `min-width: 1100px`
(`app/ethics_production_app/static/css/dashboard.css`) and the markup pinned
`style="margin-left: 700px"` on `.nav-right` in `dashboard.html` and
`faq.html`. Together they pushed the welcome text, **FAQ** and **Logout**
off-screen and left the Submission Status table unreachable on a phone.

Fixed by deleting both and letting the existing `justify-content:
space-between` do the job it was always there to do. `.nav-right` now wraps,
and the inline margins are gone from both templates.

> The `min-width` was *why* the inline margin existed. Removing one without
> the other just moves the overflow around — as the first attempt here did.

### 2. Wide tables stretched the page instead of scrolling

`.status-table` had no overflow handling, and a table's minimum width is set
by its cells, so a wide one drags the whole document with it. It now uses
`display: block; overflow-x: auto`, scrolling inside its own section.

### 3. MBA sidebar could not shrink below its longest nav label

The collapsed grid track was `1fr`, which means `minmax(auto, 1fr)` — an
automatic minimum of `min-content`. The widest unwrappable nav label set the
floor, overflowing by 46–72px depending on role.

Changed to `minmax(0, 1fr)` in all three places that declared it
(`app/static/css/ethics-shell.css` and two blocks in `app/static/css/app.css`
— the one at the `980px` breakpoint in `app.css` is the one that actually
wins). The sidebar also gained `overflow-x: clip` so its horizontal nav strip
cannot widen the page.

### 4. Quick-action cards mis-placed their own content

`.quick-action-card` is a two-column grid (`auto minmax(0, 1fr)`) holding
*three* children — icon, title, description. The description wrapped into
column 1 and forced it to 266px, squeezing the title into 26px of a box that
needed 85px.

This was wrong at **every** width, not just on phones; on desktop the title
was being clipped to 56px and nobody had noticed. Fixed by spanning the icon
across both rows and pinning the text to column 2.

### A note on the two stray stylesheets

`app/static/css/dashboard.css` and
`app/ethics_production_app/static/css/css/dashboard.css` (note the doubled
`css/css`) are copies carrying the same `min-width: 1100px`. **Neither is
referenced by any template.** The first was patched so a future wiring-up
cannot reintroduce the bug; both are really dead weight and worth deleting.

## Screenshots

Written to `docs/playwright_e2e_screenshots/` on every run, so the directory
always reflects the latest state.

The directory is **gitignored**. The images are build output — roughly 6 MB
that would otherwise land in a fresh commit every time anyone runs the suite.
Run the tests to regenerate them.

Desktop (1440×1000): `student`, `scholar`, `admin`, `hdc`, `examiner`,
`ethics_student`, `ethics_reviewer` — plus `sso_handoff_ethics.png`.

Phone (390×844): `phone_login`, `phone_student_dashboard`,
`phone_scholar_dashboard`, `phone_admin_dashboard`,
`phone_ethics_student_dashboard`.

A blank screenshot means the page failed to render even though the test may
have passed — worth checking after any layout change.

---

## Extending the suite

Use the `sign_in` helper from `conftest.py` rather than re-driving the form.
It handles the CSRF token and the workspace selector, both of which are easy
to miss:

```python
from .conftest import sign_in

def test_something(page, base_url):
    sign_in(page, base_url, "workflow.admin@demo.test")
    page.goto(f"{base_url}/mba/admin-dashboard?panel=students")
    assert page.locator("h1").first.is_visible()
```

Two things that will bite you when writing new tests:

- The CSRF field is named **`_csrf_token`**, not the Flask-WTF default
  `csrf_token`. Posting the wrong name yields a bare `400`.
- The login form carries a **`system`** selector. Omitting it defaults to
  `mba`, which silently fails for Ethics-only accounts.

Prefer asserting on user-visible things — titles, headings, URLs — over CSS
classes, which change with styling work.

---

## Relationship to the other E2E assets

| Asset | What it is |
|---|---|
| `tests/e2e/` | **This suite.** Playwright, real browser, maintained. |
| `scripts/run_workflow_selenium_e2e.py` | Older Selenium walkthrough; writes `docs/workflow_e2e_screenshots/`. |
| `scripts/capture_sqlite_e2e_screenshots.py` | Two-screenshot Playwright script. **Stale** — hardcoded to port 5001, a Windows Edge path, and credentials that are not in the demo seed. Superseded by this suite. |
| `tests/page_tours_interaction.cjs` | A dependency-free DOM mock, not a browser test. |
