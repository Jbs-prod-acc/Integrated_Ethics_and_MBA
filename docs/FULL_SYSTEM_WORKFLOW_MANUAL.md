# Integrated MBA and Ethics System Manual

Version: 30 November 2026
Scope: Functional workflow, role responsibilities, notifications, final HDC evidence, surveys, security monitoring, idempotency, and end-to-end acceptance.

## 1. Purpose and operating rule

The MBA student is the starting point. A student with both access flags uses one identity and password, works in the MBA workspace, and selects **Ethics** to enter the mounted Ethics application through a short-lived signed SSO link. MBA-only users cannot sign into Ethics even though both systems share identity storage.

The Survey Builder, student survey inbox, completion form, and response review now share the existing orange application shell and Font Awesome icons. The read-only **Security Maintenance** workspace is available to the maintenance role.

## 2. Test users

Inject the accounts with `flask --app run.py seed-workflow-demo`. The command is safe to rerun. The default local-only password is `Workflow-Test-Only-2026!`; set `WORKFLOW_DEMO_PASSWORD` to override it. Never use the fixture against production.

For a ready-to-use local workspace, use `python scripts/run_local_demo.py`. The [demo testing guide](DEMO_TESTING_GUIDE.md) includes nine separate student accounts from profile setup to graduation, staff logins, and a survey walkthrough. Restarting this launcher preserves progress; `--reset-demo` restores the seeded states.

| User | Role and responsibility |
|---|---|
| `workflow.student@demo.test` | MBA Student + Ethics Student; starts the workflow, submits forms/documents, receives ethics clearance, answers surveys |
| `workflow.supervisor@demo.test` | MBA Supervisor + Ethics Supervisor; accepts supervision, reviews/signs student work, returns corrections when necessary |
| `workflow.examiner1@demo.test` | MBA Examiner; accepts appointment and submits assessment pack |
| `workflow.examiner2@demo.test` | MBA Examiner; independent second assessment |
| `workflow.scholarboth@demo.test` | MBA Scholar with supervisor and examiner capability |
| `workflow.hdc@demo.test` | MBA HDC + Ethics REC; committee decisions and final result approval |
| `workflow.admin@demo.test` | MBA Admin + Ethics Admin; operational queues, assignments, completeness checks, and forwarding |
| `workflow.mainadmin@demo.test` | MBA Main Admin + Ethics Super Admin; access management, survey builder, and system administration |
| `workflow.maintenance@demo.test` | MBA Maintenance Monitor; read-only authentication, HTTP error, and security traffic review |
| `workflow.reviewer@demo.test` | Ethics Reviewer; checklist review, recommendation, and referral to REC where required |

The legacy Ethics `DEAN` enum has no active decision responsibility or unified access role in this application. It is therefore not seeded as a workflow actor; REC/HDC is the active committee authority.

## 3. End-to-end MBA workflow

### Stage 1 — Student setup and JBS5

1. Student signs in, confirms POPIA, and completes the required profile/signature.
2. Student creates the Capstone Project and completes JBS5.
3. Submission changes the project from `created` to `admin_submitted`.
4. MBA Admin receives the work in the Capstone Projects queue.
5. A repeat click does not create a second project document because each project/document type is unique and the UI disables duplicate submits.

Student owns the research title, description, discipline, profile data, declarations, and uploaded evidence. Admin may return JBS5 with a reason. The student then amends and resubmits the same workflow record.

### Stage 2 — Supervisor assignment and JBS5 approval

1. Admin invites one or two eligible supervisors.
2. Each supervisor receives an invitation email and accepts or declines.
3. The accepted supervisor completes the agreement and signs JBS5.
4. Admin forwards signed JBS5 to HDC.
5. Every active HDC user receives a queue notification email.
6. HDC opens JBS5, signs, approves, or returns it with feedback.

The application blocks replacement of an active supervisor/assessor unless the invitation was declined or HDC rejected the nomination. This prevents two parallel actors from silently owning the same slot.

### Stage 3 — Ethics application in parallel

1. The MBA student selects **Ethics** from the MBA sidebar.
2. A signed token carries only the normalized email, source system, destination, and issue time; it expires after five minutes.
3. Ethics confirms that the shared account has Ethics access and is activated.
4. Student selects a supervisor, completes the required learning/demo gate, selects Form A, B, or C, uploads requirements, and submits.
5. Ethics Supervisor reviews and either accepts or returns the form.
6. Ethics Admin checks completeness and assigns reviewers.
7. Reviewer 1 and Reviewer 2 complete independent review fields.
8. Low-risk approval can be completed by the configured admin path; medium/high-risk work proceeds to REC.
9. REC records the decision. An approved application receives a certificate code, issue/end dates, conditions, and certificate.
10. The student and supervisor receive decision/update emails from the existing Ethics transition routes. Survey invitations now also send email notifications.

The issued certificate is uploaded to the MBA project as `ethics_certificate`. An approved exemption may instead use `ethics_exemption_form`.

### Stage 4 — JBS10, intent, and assessor nomination

1. After HDC-approved JBS5, the student submits JBS10 and Intent to Submit.
2. Supervisor signs both forms.
3. The recommendation engine proposes eligible assessors using profile expertise/workload.
4. Admin invites two different assessors; each receives email.
5. Assessors accept/decline and complete appointment, claim, CV, and qualification evidence.
6. Supervisor signs the amended external examiner nomination.
7. HDC records a decision for each assessor and completes required HOD/HDC/Dean signatures.
8. Admin receives the HDC nomination outcome by email.

### Stage 5 — Manuscript and independent assessment

1. Admin requests Moodle manuscript submission only after prerequisites are complete.
2. Admin uploads the Moodle manuscript and releases it to accepted assessors.
3. Each examiner sees only an authorized project and submits a grade, recommendation, and narrative/report document.
4. Conflicting pass/fail results activate the third-assessor workflow.
5. Where revisions are requested, Admin releases the correction request; Student submits corrected manuscript, response to comments, and updated Turnitin evidence; Supervisor approves or returns the correction pack.

### Stage 6 — Final HDC pack and outcome

Admin can submit results to HDC only when both primary assessment packs, module-completion evidence, supervisor-signed summary, and required documents are complete. The final HDC pack requires:

- JBS10;
- assessment summary;
- JBS1 declaration;
- plagiarism declaration;
- stamped JBS2 affidavit;
- global/supporting document;
- combined Turnitin/AI report;
- Ethics Certificate or Ethics Exemption Form;
- assessor result/report documents;
- correction manuscript/response/Turnitin documents when corrections were activated.

HDC can now see and download the ethics evidence. Missing both certificate and exemption blocks submission and approval. HDC signs the assessment summary, approves or declines results, and MBA Admin receives an email. Admin then releases approved results to the supervisor, who receives the final notification. The project may then be marked graduated according to the institution’s completion process.

## 4. Role quick reference

| Role | Can do | Cannot do |
|---|---|---|
| MBA Student | Profile, project, JBS forms, ethics evidence, manuscript/corrections, bookings, Ethics switch | Admin assignment, examiner grading, HDC decisions |
| MBA Supervisor | Accept supervision, agreement, review/sign JBS forms, sign summary, review corrections | Admin/HDC decisions, grade as examiner unless `both` |
| MBA Examiner | Accept/decline, appointment pack, view released manuscript, grade/report | Student/admin/HDC actions |
| MBA Scholar `both` | Supervisor and examiner queues according to assignment | Admin/HDC actions |
| MBA Admin | Users/access, imports, disciplines, assignments, completeness gates, forwarding, reminders | HDC signatures/decisions |
| MBA Main Admin | Admin capabilities plus highest access administration | HDC decisions unless separately assigned |
| MBA HDC | JBS5, nominations, signatures, final result decision and document review | User administration and student editing |
| Maintenance Monitor | Read-only security event filters and counts | Admin, HDC, student, supervisor, or examiner actions |
| Ethics Student | Ethics forms, requirements, resubmission, feedback, certificate, surveys | Assign reviewers or decide applications |
| Ethics Supervisor | Review assigned students and return/accept submissions | REC/admin-only decisions |
| Ethics Reviewer | Independent checklist/recommendation | User administration and certificate issuance |
| Ethics Admin | Completeness, assignment/reassignment, queues, reminders, certificate operations, surveys | Super-admin-only user changes |
| Ethics Super Admin | Ethics administration, users, survey builder, monitoring | MBA/HDC powers unless dual access is assigned |
| REC | Medium/high-risk committee response and final ethics recommendation | General user administration |

## 5. Notifications

| Event | Recipient |
|---|---|
| Supervisor/assessor invitation | Selected supervisor/assessor |
| Student form submitted/signed | Relevant supervisor or MBA admins |
| JBS5 sent to HDC | All active HDC users |
| HDC nomination decision | MBA admins |
| Manuscript release | Accepted assessors |
| Correction requested/rejected/approved | Student, supervisor, then admin as applicable |
| Results sent to HDC | All active HDC users |
| HDC results decision | MBA admins |
| Approved results released | Assigned supervisor |
| Ethics student submission | Ethics supervisor/student according to transition |
| Ethics reviewer assignment/decision | Reviewers, student, supervisor according to transition |
| Ethics certificate issued/sent | Student/applicant |
| Survey sent | Every snapshotted survey recipient |

Email failure never reverses an already-valid workflow transaction. Delivery results are recorded in project comments/logs where the MBA workflow supports it. Production SMTP/API configuration must be verified separately.

## 6. Survey operation

Ethics Admin/Super Admin opens `/ethics/admin/survey-builder`, chooses all students, certificate recipients, delayed applications, or selected students, adds required/optional text, textarea, or 1–5 rating questions, and sends. Recipient rows are snapshotted so later workflow changes cannot alter the original audience.

The builder supports question preview and preserves the correct required setting after question removal. Targeting excludes disabled accounts and accounts without Ethics access. Required answers, supported types, rating ranges, and field lengths are validated on the server. An administrator can review identifiable responses and download CSV results; student responses are not anonymous. When SMTP is unavailable, the UI explains that the survey is available in the app while email notifications are disabled.

Students open `/ethics/surveys`. The unique `(survey_id, student_user_id)` response constraint and IntegrityError handling make a simultaneous double-submit idempotent: one response is stored and the other request receives “already completed.”

## 7. Maintenance and security

`workflow.maintenance@demo.test` lands on `/mba/maintenance/security`. This role is not an admin role. It can filter the latest 250 security events by severity, type, email, path, IP, or message. Events exclude passwords and request bodies.

Captured categories currently include successful/failed MBA sign-ins, denied Ethics access, and HTTP 4xx/5xx responses. Authentication throttling remains in memory per process: 12 attempts per IP over five minutes and 6 attempts per email over fifteen minutes. Production deployments with multiple workers should move throttling to shared storage (for example Redis) to make the limit global.

## 8. Race-condition and idempotency assessment

Verified controls:

- survey recipients and responses use database uniqueness constraints;
- duplicate survey response races are caught and converted to an informational result;
- project documents are unique per project/document type;
- workflow fixture upserts by stable email/title/type and passes a repeat-seed count test;
- assessor slots reject duplicate people and active-invitation replacement;
- state gates reject repeated HDC/result submissions once status has advanced;
- client forms suppress double clicks and server/database rules remain the authority;
- passwords are no longer printed while hashing.

Residual risks requiring production planning:

- several MBA state transitions use read-check-write without row locking/version columns; two admins acting in the same millisecond could still overwrite comments or timestamps. PostgreSQL production hardening should add optimistic `version_id` columns or `SELECT ... FOR UPDATE` around high-impact admin/HDC transitions;
- email sending is best-effort and not an outbox transaction. A durable notification outbox with retry/deduplication keys is recommended;
- in-memory rate limits are per worker, not global;
- SQLite is appropriate for local acceptance only; concurrency conclusions must be rechecked on production PostgreSQL;
- legacy Ethics code has large route modules and repeated columns/imports. Further decomposition will reduce regression risk without changing layout.

## 9. Acceptance evidence

The current acceptance checks cover authentication limits, nine distinct student-stage fixtures, survey creation through CSV export, role and document isolation, and the actual student project submission through supervisor signing and HDC JBS5 approval. Additional checks exercise real login cookies, signed SSO and CSRF through the mounted application; 15 Ethics navigation/export routes; SQLite BI rights; and reopening all three Excel exports as valid workbooks. The external PDF renderer is replaced only in the MBA transition test; live SMTP, Microsoft sign-in, and PostgreSQL concurrency are not verified.

The main backend suite contains **43 tests**, with **8 additional document/binary-storage tests** in `app/ethics_production_app/tests/`.

Current browser revalidation is **blocked by the execution environment**: Selenium cannot connect to its local EdgeDriver service, and the browser preview cannot connect to the sandbox-local server. The expanded Selenium suite includes dynamic question editing/preview, targeting, required-field/rating validation, submission, results/CSV, mobile fit, and all nine student sign-ins, but those new browser assertions have not run successfully here.

The following screenshots and the previous browser report are historical evidence from the earlier, narrower acceptance run. They do not depict the newly styled survey pages. The previous report is retained as `selenium_report_previous.json`; `selenium_report.json` records the current blocked state until a successful rerun.

The earlier Selenium suite passed these checks on the isolated local database:

1. MBA student dashboard and Ethics switch;
2. signed SSO into the Ethics student workspace;
3. survey list, form validation, submission, and completed state;
4. Ethics Survey Builder as Super Admin;
5. HDC result pack displaying the Ethics Certificate and Assessment Summary;
6. restricted maintenance security monitor.

Screenshots:

- `docs/workflow_e2e_screenshots/01_mba_student_dashboard.png`
- `docs/workflow_e2e_screenshots/02_student_ethics_workspace.png`
- `docs/workflow_e2e_screenshots/03_student_surveys.png`
- `docs/workflow_e2e_screenshots/04_survey_form.png`
- `docs/workflow_e2e_screenshots/05_survey_completed.png`
- `docs/workflow_e2e_screenshots/06_ethics_survey_builder.png`
- `docs/workflow_e2e_screenshots/07_hdc_final_pack_with_ethics_certificate.png`
- `docs/workflow_e2e_screenshots/08_maintenance_security_monitor.png`

Machine-readable Selenium results are in `docs/workflow_e2e_screenshots/selenium_report.json`.

## 10. Operator checklist

1. Apply migrations to an existing database with `flask --app run.py db upgrade heads`. For a fresh local SQLite database use `init-db`, `sync-db`, then `db stamp heads` as documented in README.
2. Configure `DATABASE_URL`, `ETHICS_DATABASE_URL`, `SECRET_KEY`, public URL, and mail transport.
3. Use `seed-workflow-demo` only in local demo/test databases.
4. Run `python -m unittest discover -s tests -v`.
5. Start the isolated app and run `python scripts/run_workflow_selenium_e2e.py`.
6. Review all eight screenshots and `selenium_report.json`.
7. Confirm outbound mail in the deployment environment with non-production recipient addresses.
8. Remove/disable fixture identities before any database is promoted to production.
