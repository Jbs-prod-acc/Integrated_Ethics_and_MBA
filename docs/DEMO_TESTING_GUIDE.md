# MBA and Ethics demo testing

## Open the app

From the project folder in PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts/run_local_demo.py
```

Open **http://127.0.0.1:5003/login**. Select **MBA App** for student and MBA staff accounts. All accounts below use the password:

```text
Workflow-Test-Only-2026!
```

The first launch prepares the dummy accounts automatically. Subsequent launches preserve your changes. The demo uses its own database, keeps CSRF protection enabled, and disables outbound email. The deployment environment file is not changed.

## Student accounts at different stages

| Email | What you can test |
|---|---|
| `student.onboarding@demo.test` | Complete the required profile and add a signature to unlock the workspace. |
| `student.draft@demo.test` | Open a draft capstone project, complete JBS5, and submit it. |
| `student.supervisor@demo.test` | A supervisor has accepted; complete the Supervisor Agreement. |
| `student.ethics@demo.test` | Switch to Ethics and inspect a submitted application awaiting supervisor review. |
| `student.approved@demo.test` | Ethics clearance and JBS5 are approved; open and complete JBS10. |
| `student.assessment@demo.test` | Inspect a manuscript released to the two assessors. |
| `student.corrections@demo.test` | Open Corrections and respond to the released assessor comments. |
| `student.hdc@demo.test` | Inspect a completed assessment pack waiting for final HDC results approval. |
| `student.completed@demo.test` | Inspect a graduated project and approved final outcome. |
| `workflow.student@demo.test` | Browse the original multiple-project overview and the sample survey. |

Each staged student has a separate identity and unique student number. Later stages include sample prerequisite forms and documents, so the next action is meaningful. Documents contain clearly labelled sample text. Ethics applications are available for the pending and approved stages; staged students can also open their assigned surveys through the Ethics workspace.

## Staff accounts

| Email | Login system | What you can test |
|---|---|---|
| `workflow.mainadmin@demo.test` | Ethics | Survey Builder, response review, and CSV export; also has MBA Main Admin access. |
| `workflow.admin@demo.test` | MBA App or Ethics | Administration, assignments, and operational workflow queues. |
| `workflow.supervisor@demo.test` | MBA App or Ethics | Supervisor invitations, agreements, signatures, review, and corrections. |
| `workflow.examiner1@demo.test` | MBA App | First independent assessment. |
| `workflow.examiner2@demo.test` | MBA App | Second independent assessment. |
| `workflow.scholarboth@demo.test` | MBA App | Combined supervisor and examiner capability. |
| `workflow.hdc@demo.test` | MBA App or Ethics | MBA HDC result review; REC access in Ethics. |
| `workflow.reviewer@demo.test` | Ethics | Ethics reviewer workspace. |
| `workflow.maintenance@demo.test` | MBA App | Restricted security monitoring. |

## Test the survey from creation to results

1. Sign in as `workflow.admin@demo.test` or `workflow.mainadmin@demo.test`, selecting **MBA App**. Ethics admins retain access in their own workspace.
2. Open **Survey Builder** in the sidebar.
3. Enter a title and introduction. Choose an audience: all students, certificate recipients, delayed applications, or selected students.
4. Organize questions into sections and subsections. Add text, single/multiple choice, dropdown, Yes/No, agreement scales (5 or 7 points), ratings (5 or 10 points), recommendation (0-10), numeric, date, and email questions. Enter options one per line for choice questions. Mark a question required. Remove and add rows to check that the required setting follows the correct question.
5. Send the survey. The page confirms recipient counts and explicitly reports that email is unavailable in the local demo.
6. Sign in as one of your selected student accounts. Open **My Surveys** directly in MBA, or switch to Ethics for surveys assigned there.
7. Open the survey, check required fields, and submit a response. It should appear as completed, and a repeated submission should preserve the original response.
8. Return as the administrator, open the survey's responses, and download the CSV.
9. Repeat at a narrow/mobile window width to review the matching navigation, buttons, and icons.

The demo survey is assigned to every staged student. A survey cannot be answered by a student outside its snapshotted audience. The results page and CSV are restricted to Ethics administrators.

## Restore the starting demo

Stop the running demo with Ctrl+C, then run:

```powershell
.\.venv\Scripts\python.exe scripts/run_local_demo.py --reset-demo
```

This starts a fresh demo with the original accounts, profiles, stages, documents, and unanswered survey. The previous demo database, including any surveys you created, is retained under `instance/workflow-demo-backup-<timestamp>.db` so your test work is recoverable. Stop the server before resetting.

Set `WORKFLOW_DEMO_PASSWORD` before resetting if you want a different shared password. The `.test` accounts and shared password are only for local acceptance testing.

## Automated checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

With the demo running in a separate terminal:

```powershell
.\.venv\Scripts\python.exe scripts/run_workflow_selenium_e2e.py --base-url http://127.0.0.1:5003
```

The backend suite uses temporary SQLite databases. The browser suite uses the running demo, submits the sample survey, creates a uniquely named test survey, and records screenshots and its actual result in `docs/workflow_e2e_screenshots/selenium_report.json`.

The backend checks include real MBA login and signed Ethics SSO with CSRF enabled, survey creation/submission/results/export, student stage gates, staff navigation, document permissions, and valid Excel downloads. The latest browser run is recorded as blocked because this execution environment cannot connect to the local browser driver or preview. Run the Selenium command from a normal local terminal to verify the rendered desktop/mobile pages; the older screenshots are historical.

These local checks do not verify production SMTP delivery, Microsoft account sign-in, or PostgreSQL load/concurrency behavior.

The native MBA admin builder is `/mba/admin/survey-builder`; student inbox is `/mba/surveys`. Survey creation and results are limited to MBA Admin/Main Admin and Ethics Admin/Super Admin. MBA admins do not need Ethics access to use their own builder. Shared surveys and results are visible to both admin workspaces. No database migration is required for the new question types or section hierarchy.

## Expanded answer types

The Answer type dropdown is generated directly from the server's supported type registry in both MBA and Ethics. It contains 23 working types: short answer, long answer, single choice, multiple choice, dropdown, Yes/No, 5/7-point agreement scales, 5/10-point ratings, recommendation (0-10), number, date, time, email, phone, website, slider (0-100), acknowledgement checkbox, ranking, single-choice grid, checkbox grid, and file upload.

For ranking, enter the choices one per line. For grids, enter column choices and row statements separately. Required grids need an answer in every row, and rankings cannot repeat an option. PDF/Word uploads are limited to 5 MB each and 10 MB total per response, stored with the response, and downloadable only by authorized survey administrators. CSV exports contain filenames rather than embedded file content.

After a server update, stop and restart the Python process, then refresh the page. Template and JavaScript changes require the updated process/assets; no demo reset is needed.
