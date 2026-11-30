# MBA Ethics Flask App

Integrated Flask application for the MBA Capstone workflow and the Ethics workflow.

## Try the complete local demo

```powershell
.\.venv\Scripts\python.exe scripts/run_local_demo.py
```

Open `http://127.0.0.1:5003/login`. Student stage accounts, staff logins, the shared test password, and the survey walkthrough are documented in [the demo testing guide](docs/DEMO_TESTING_GUIDE.md).

This launcher prepares an isolated local demo automatically, preserves your testing progress on later launches, and disables outgoing email. Use `--reset-demo` to restore the seeded stages. It does not change your deployment `.env`.

## Features

- MBA routes under `/mba`
- Ethics routes under `/ethics`
- Shared authentication and POPIA confirmation
- Microsoft Entra ID sign-in support through Authlib
- PostgreSQL persistence through SQLAlchemy/Alembic
- Database-backed storage for uploaded and generated documents
- Email notifications for workflow invitations, approvals, and follow-ups

## Local Setup

Create a local environment file from the example:

```powershell
Copy-Item .env.example .env
```

Install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Set `DATABASE_URL` in `.env` for the MBA app and `ETHICS_DATABASE_URL` for the mounted ethics app. For local development, SQLite paths work fine. Do not commit `.env`.

Initialize a fresh database from the current models, apply the idempotent
support DDL, and record all current migration heads:

```powershell
flask --app run.py init-db
flask --app run.py sync-db
flask --app run.py db stamp heads
```

For an existing database that already has an Alembic version, review the
pending revisions before running `flask --app run.py db upgrade heads`. Do not
run `db upgrade` first against an empty database: the historical migration
chain contains incremental revisions that assume model tables already exist.

Create starter admin accounts:

```powershell
flask --app run.py create-admins
```

The command prints generated temporary passwords for newly created accounts. Store them securely and change them before real use.

Create MBA staff users as needed:

```powershell
flask --app run.py create-mba-staff --email supervisor@example.com --password "<temporary-password>" --role scholar --scholar-role supervisor --first-name "Jane" --last-name "Supervisor"
flask --app run.py create-mba-staff --email examiner@example.com --password "<temporary-password>" --role examiner --first-name "John" --last-name "Examiner"
```

Run the app:

```powershell
flask --app run.py run
```

Open `http://localhost:5000`.

## Deployment

Install dependencies from `requirements.txt`, then start the production server with:

```bash
gunicorn run:app
```

Generated web-form downloads are rendered to PDF with headless Chrome/Chromium when available, so the PDF matches the submitted HTML form. Install Chrome or Chromium on the server for PDF downloads. If the browser is not on the PATH, set `MBA_PDF_BROWSER_PATH` to the executable path, for example `/usr/bin/chromium`. When no browser renderer is available, generated HTML forms fall back to Word `.docx` downloads.

## Environment Variables

Required for production:

```text
SECRET_KEY=
DATABASE_URL=
ETHICS_DATABASE_URL=
PUBLIC_BASE_URL=
```

Optional PDF rendering:

```text
MBA_PDF_BROWSER_PATH=
```

Optional Microsoft login:

```text
MICROSOFT_CLIENT_ID=
MICROSOFT_CLIENT_SECRET=
MICROSOFT_TENANT_ID=common
MICROSOFT_REDIRECT_URI=
```

Optional SMTP delivery:

```text
MAIL_SERVER=
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USE_SSL=false
MAIL_TIMEOUT=20
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_DEFAULT_SENDER=
MAIL_LOGO_URL=
```

Render Free web services cannot send outbound traffic on SMTP ports `25`, `465`, or `587`.
For Gmail SMTP on Render, use a paid Render instance type, or switch production email to an email provider that supports an HTTPS API or a non-blocked SMTP submission port.
Set `PUBLIC_BASE_URL` to your deployed app URL, for example `https://mba-ethics.onrender.com`, so notification emails can load the UJ logo from `/static/img/uj_logo.png`. You can override only the email logo with `MAIL_LOGO_URL`.

## Document Storage

New MBA and Ethics uploads are stored in PostgreSQL as binary data. The app keeps filesystem fallback support for legacy local files.

After upgrading an existing local database, run:

```powershell
flask --app run.py backfill-document-bytes
```

## Demo Data

The optional demo seed uses generated passwords by default:

```powershell
flask --app run.py seed-demo
```

Set `MBA_DEMO_SEED_PASSWORD` locally before running the command if you need a stable demo password. Do not commit demo passwords.

### Cross-workflow acceptance fixture

Use the deterministic fixture when testing the complete MBA-to-Ethics path. It is idempotent: rerunning it updates the same users, stages, survey, certificate, and final HDC pack instead of creating duplicates.

```powershell
$env:DATABASE_URL = "sqlite:///C:/absolute/path/to/workflow-demo.db"
$env:ETHICS_DATABASE_URL = $env:DATABASE_URL
flask --app run.py init-db
flask --app run.py sync-db
flask --app run.py db stamp heads
flask --app run.py seed-workflow-demo
```

For an existing migrated demo/test database, run `flask --app run.py db upgrade heads` before seeding. Non-SQLite targets are refused unless `ALLOW_WORKFLOW_DEMO_SEED=true` is explicitly set.

Override the shared local-only password with `WORKFLOW_DEMO_PASSWORD`. The default is `Workflow-Test-Only-2026!`. These accounts use the reserved `.test` domain and must never be copied into production:

| Email | MBA access | Ethics access | Purpose |
|---|---|---|---|
| `workflow.student@demo.test` | Student | Student | Starting point; can switch into Ethics and answer surveys |
| `workflow.supervisor@demo.test` | Supervisor | Supervisor | Reviews and signs both workflow submissions |
| `workflow.examiner1@demo.test` | Examiner | None | Primary assessor 1 |
| `workflow.examiner2@demo.test` | Examiner | None | Primary assessor 2 |
| `workflow.scholarboth@demo.test` | Supervisor and examiner | None | Combined scholar capability |
| `workflow.hdc@demo.test` | HDC | REC | Final MBA and Ethics committee review |
| `workflow.admin@demo.test` | Admin | Admin | Operational workflow administration |
| `workflow.mainadmin@demo.test` | Main Admin | Super Admin | User access, survey, and system administration |
| `workflow.maintenance@demo.test` | Maintenance Monitor | None | Read-only security traffic and error monitoring |
| `workflow.reviewer@demo.test` | None | Reviewer | Ethics review checklist and recommendation |

Run the automated checks against an isolated database:

```powershell
python -m unittest discover -s tests -v
python scripts/run_workflow_selenium_e2e.py --base-url http://127.0.0.1:5001
```

Selenium evidence is written to `docs/workflow_e2e_screenshots/`. See `docs/FULL_SYSTEM_WORKFLOW_MANUAL.md` for the role-by-role operating manual and acceptance findings.

## Pre-Push Checklist

- Keep `.env` and upload folders untracked.
- Run `git diff --check`.
- Run `python -m compileall app migrations`.
- Run `flask --app run.py routes`.
- Run a secret scan before pushing and rotate any value that was ever committed locally.
