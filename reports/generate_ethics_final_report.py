from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "reports" / "JBS_Ethics_System_Final_Implementation_Report_2026-12-14.docx"


def shade(cell, fill):
    properties = cell._tc.get_or_add_tcPr()
    element = OxmlElement("w:shd")
    element.set(qn("w:fill"), fill)
    properties.append(element)


def set_cell_text(cell, text, bold=False, color=None, size=9):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor(*color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_table(document, headers, rows, widths=None):
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[index], header, bold=True, color=(255, 255, 255), size=9)
        shade(table.rows[0].cells[index], "F26522")
        if widths:
            table.rows[0].cells[index].width = Inches(widths[index])
    for row_index, values in enumerate(rows):
        cells = table.add_row().cells
        for index, value in enumerate(values):
            set_cell_text(cells[index], value, size=8.5)
            if row_index % 2:
                shade(cells[index], "F3F5F7")
            if widths:
                cells[index].width = Inches(widths[index])
    document.add_paragraph()
    return table


def add_bullets(document, items, level=0):
    for item in items:
        paragraph = document.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
        paragraph.add_run(item)


def add_numbered(document, items):
    for item in items:
        paragraph = document.add_paragraph(style="List Number")
        paragraph.add_run(item)


document = Document()
section = document.sections[0]
section.top_margin = Inches(0.7)
section.bottom_margin = Inches(0.7)
section.left_margin = Inches(0.75)
section.right_margin = Inches(0.75)

styles = document.styles
styles["Normal"].font.name = "Arial"
styles["Normal"].font.size = Pt(10)
styles["Title"].font.name = "Arial"
styles["Title"].font.size = Pt(24)
styles["Title"].font.color.rgb = RGBColor(242, 101, 34)
for style_name, size, color in (
    ("Heading 1", 16, (23, 55, 94)),
    ("Heading 2", 13, (242, 101, 34)),
    ("Heading 3", 11, (23, 55, 94)),
):
    styles[style_name].font.name = "Arial"
    styles[style_name].font.size = Pt(size)
    styles[style_name].font.color.rgb = RGBColor(*color)

header = section.header.paragraphs[0]
header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
header_run = header.add_run("JBS Ethics Application System | Final Implementation Report")
header_run.font.name = "Arial"
header_run.font.size = Pt(8)
header_run.font.color.rgb = RGBColor(100, 100, 100)

footer = section.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
footer.add_run("Johannesburg Business School — 14 December 2026").font.size = Pt(8)

document.add_paragraph()
title = document.add_paragraph(style="Title")
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.add_run("JBS Ethics Application System")
subtitle = document.add_paragraph()
subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = subtitle.add_run("Final Implementation and Workflow Report")
run.bold = True
run.font.size = Pt(18)
run.font.color.rgb = RGBColor(23, 55, 94)

meta = document.add_paragraph()
meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
meta.add_run("Report date: 14 December 2026\n").bold = True
meta.add_run("System: Integrated Ethics and MBA Application\n")
meta.add_run("Scope: student feedback, resubmissions, reviewer/admin workflow, certificates, templates and Form A secondary-data questions")

document.add_paragraph()
summary_box = document.add_table(rows=1, cols=1)
summary_box.alignment = WD_TABLE_ALIGNMENT.CENTER
summary_box.style = "Table Grid"
shade(summary_box.cell(0, 0), "FFF2E8")
set_cell_text(
    summary_box.cell(0, 0),
    "Outcome: The corrected-submission workflow now retains version lineage, student comments are available when feedback is released, certificate eligibility follows the previous approved-with-minor-changes decision, admins retain all decision options, certificate content is editable, and Form A question numbering is consistent. Autosave risks identified for Forms B and C remain documented as follow-up work.",
    size=10,
)

document.add_page_break()
document.add_heading("1. Executive Summary", level=1)
document.add_paragraph(
    "This report records the changes completed during the workflow review and explains how an ethics application moves through the system. The work focused on failures observed during student correction and feedback, inconsistent admin status/action displays, certificate generation, downloadable templates, and Form A secondary-data wording."
)
add_bullets(document, [
    "Student feedback fields now appear for eligible reviewer/admin feedback and accept case-insensitive Yes, No, None, null and blank legacy status values.",
    "Corrected Form A submission reuses the persisted correction draft instead of inserting another submitted record and leaving an empty draft behind.",
    "A corrected version is linked to the reviewed source version through student_feedback_source_form_id.",
    "A previous 'Approved with Minor Changes' decision can make the corrected current version eligible for certificate generation.",
    "The admin dashboard now shows a coherent certificate-decision status and retains Review/Admin Decision and Manage/Send to Reviewers actions.",
    "Certificate content between the applicant table and the standard conditions is dynamic and optional; draft certificates can be deleted safely without deleting the ethics application.",
    "The Capstone Consulting Project Waiver and Declaration download link was corrected.",
    "Form A question 5.5.9 was expanded with Yes/No and a detailed explanation at 5.5.10; 5.5.2 remains the public/private/both question.",
])

document.add_heading("2. Completed Fixes", level=1)
fix_rows = [
    ("Student comment fields", "Broadened feedback-row eligibility and made legacy status comparisons case-insensitive, including Yes, No, None, null and blank values.", "Completed"),
    ("Feedback response storage", "Comments are stored on the appropriate response/current record and linked to the reviewed source version where versions differ.", "Completed"),
    ("Resubmission duplication", "Corrected Form A submission now submits the existing persisted draft instead of creating a second Form A record.", "Completed"),
    ("Version lineage", "Added student_feedback_source_form_id to Forms A, B and C and automatic schema support.", "Completed"),
    ("Post-resubmission redirect", "After a corrected submission, the student is returned to the relevant feedback page instead of an empty dashboard/new-form path.", "Completed"),
    ("Certificate eligibility", "The current corrected version can inherit the previous version's Approved with Minor Changes outcome for the admin certificate decision.", "Completed"),
    ("Admin status", "Replaced the misleading reviewer-waiting message with 'Corrections submitted — Awaiting Ethics Admin certificate decision' when applicable.", "Completed"),
    ("Admin action choices", "Restored Review/Admin Decision and Manage/Send to Reviewers alongside Generate/Continue Certificate.", "Completed"),
    ("Dynamic certificate introduction", "Admins can add, order and remove optional sections/subsections before the standard study conditions, or leave this area empty.", "Completed"),
    ("Delete certificate draft", "Added a protected POST action that clears draft certificate data but preserves the ethics application; issued/sent certificates cannot be deleted.", "Completed"),
    ("Template download", "Corrected the Capstone Consulting Project Waiver and Declaration link to the available static document.", "Completed"),
    ("Form A secondary-data question", "Expanded 5.5.9; retained Yes/No; expanded 5.5.10 explanation; corrected answer-view numbering through 5.5.12.", "Completed"),
]
add_table(document, ["Area", "Implementation", "Status"], fix_rows, widths=[1.55, 4.95, 0.8])

document.add_heading("3. Confirmed Form A Numbering", level=1)
add_table(document, ["Number", "Current purpose"], [
    ("5.5.2", "Is the secondary data public, private, or both?"),
    ("5.5.9", "Are there known or anticipated shortcomings, gaps, missing values, inconsistencies, or other incompleteness in the secondary data? Yes/No."),
    ("5.5.10", "Explain the Yes/No answer, including how completeness, gaps or limitations will be assessed, reported and managed."),
    ("5.5.11", "Is the research methodology and design aligned with secondary-data use?"),
    ("5.5.12", "How will the original owners of the data be acknowledged?"),
], widths=[1.0, 6.3])
document.add_paragraph(
    "The shortcomings/incompleteness question is 5.5.9, not 5.5.2. The latter is reserved for the public/private/both classification. Existing database fields shortcomings_reported and limitations_reporting are reused, so no data migration was necessary for this wording change."
)

document.add_page_break()
document.add_heading("4. End-to-End Workflow", level=1)

document.add_heading("4.1 Initial student application", level=2)
add_numbered(document, [
    "The student uploads the required supporting documents and selects the applicable ethics form.",
    "The student completes the form sections. Autosave protects ordinary form fields while the record remains an unsubmitted draft.",
    "File uploads are saved through their dedicated upload/section submission actions; generic autosave intentionally excludes file inputs.",
    "The student completes the declaration and submits the form. The draft becomes the submitted version and is locked for normal student editing.",
    "The application is routed to the assigned supervisor.",
])

document.add_heading("4.2 Supervisor stage", level=2)
add_numbered(document, [
    "The supervisor reviews the submitted application and supporting documents.",
    "If revisions are required, the form is returned to the student with feedback.",
    "If ready, the supervisor signs/approves the application and sends it to Ethics Admin.",
    "The supervisor submission date and workflow fields identify that ownership has moved from the supervisor to Ethics.",
])

document.add_heading("4.3 Ethics Admin and reviewer assignment", level=2)
add_numbered(document, [
    "Ethics Admin reviews the current version and may make an admin decision or assign/manage reviewers.",
    "Assigned reviewers see only forms allocated to them and submit checklist comments, recommendations and signatures.",
    "When all assigned reviewers have completed their reviews, the routing helper records the reviewer outcome and returns control to Ethics Admin.",
    "An Approved outcome proceeds to the appropriate certificate/REC decision. Approved with Minor Changes remains an admin decision: return for corrections, escalate where appropriate, or generate a certificate after corrected submission.",
])

document.add_heading("4.4 Student corrections and comments", level=2)
add_numbered(document, [
    "When feedback requires corrections, the reviewed form is made visible to the student.",
    "The system creates or reuses a correction draft copied from the reviewed version and records the source form ID.",
    "The student edits and submits that same draft. This preserves the previous version as history and prevents an empty orphan draft.",
    "The student is redirected to the feedback page and submits comments explaining how the feedback was addressed.",
    "The comments are saved on the current response record and linked to the reviewed source version when necessary.",
    "The submitted corrected version returns through the supervisor/admin workflow. The dashboard shows older records as Previous version.",
])

document.add_heading("4.5 Certificate decision", level=2)
add_numbered(document, [
    "For a corrected current version, the system checks the previous linked version's completed reviewer outcome.",
    "If the previous outcome was Approved with Minor Changes, the admin dashboard displays the certificate-decision status and Generate Certificate action.",
    "Certificate eligibility does not remove other admin choices: the admin can still review/return the form or manage/send it to reviewers.",
    "The admin can add optional introductory sections/subsections, edit standard conditions, save a draft, preview, issue and send the certificate.",
    "A saved but unissued certificate draft can be deleted. Deletion clears certificate draft fields only; the ethics application and version history remain intact.",
    "Issued or sent certificates are protected from draft deletion.",
])

document.add_heading("4.6 REC routing", level=2)
document.add_paragraph(
    "Where the risk level or decision requires REC consideration, Ethics Admin can submit the application to REC after the necessary reviewer approval. The system prevents REC submission when required reviewer approval is incomplete. Low-risk minor-change cases are directed toward student correction or certificate action rather than unnecessary REC escalation."
)

document.add_heading("5. Status and Action Interpretation", level=1)
add_table(document, ["Displayed state", "Meaning", "Expected actions"], [
    ("Draft saved — not yet submitted", "An unsubmitted editable record exists.", "Continue form; update documents."),
    ("Form submitted to supervisor", "Student declaration/submission is complete and student editing is locked.", "View form; await supervisor."),
    ("With Ethics Admin", "Supervisor processing is complete and Ethics owns the next decision.", "Admin review; assign reviewers; return/escalate as applicable."),
    ("Awaiting assigned reviewer feedback", "At least one assigned reviewer has not completed the current required review.", "Reviewer completes review; admin manages assignments."),
    ("Form sent back to student", "Corrections and/or student response are required.", "Student edits, resubmits and comments."),
    ("Corrections submitted — Awaiting Ethics Admin certificate decision", "Corrected version is current and the linked prior version was approved with minor changes.", "Review/Admin Decision; Manage/Send to Reviewers; Generate Certificate."),
    ("Submitted to REC", "The case has been escalated to the REC workflow.", "REC review/decision."),
    ("Certificate issued", "Ethics clearance is complete.", "View/send certificate as allowed."),
], widths=[2.1, 3.3, 2.0])

document.add_page_break()
document.add_heading("6. Autosave Review", level=1)
document.add_paragraph(
    "The shared autosave JavaScript passed syntax validation and is connected to the visible Form B and Form C section templates. Form A carries explicit draft identifiers and uses the most mature draft-resolution approach. Generic autosave removes file inputs by design."
)
add_table(document, ["Form", "Current assessment", "Notes"], [
    ("Form A", "Operational / strongest implementation", "Section forms carry forma_id and use active-draft resolution. Corrected submission now reuses the persisted draft."),
    ("Form B", "Connected, but draft identity risk remains", "Autosave uses active/latest unsubmitted draft, while legacy normal section POST routes still use an unordered first record and templates do not carry formb_id."),
    ("Form C", "Connected, but same draft identity risk remains", "Legacy normal section POST routes use an unordered first record and templates do not carry formc_id."),
], widths=[1.0, 2.25, 4.15])
document.add_paragraph(
    "Recommended follow-up: make Forms B and C use one active-draft resolver for autosave, navigation, normal saves and final submission; include the form ID in every section; reload saved values on GET; and add persistence/restoration tests. This was investigated and reported but is not claimed as completed in this report."
)

document.add_heading("7. Draft-versus-Submitted Investigation", level=1)
document.add_paragraph(
    "The student-comment submission route does not create an application draft and the feedback page does not load autosave JavaScript. A read-only inspection of student 12345678 showed three submitted Form A versions and no current unsubmitted draft. The corrected version was submitted at 01:34:07 on 14 December 2026 and the student admin comment was stored on that same record at 01:34:17."
)
add_bullets(document, [
    "The dashboard intentionally lists every version and sorts any unsubmitted record before submitted records.",
    "A previously orphaned draft or an older running Flask process can therefore make a draft appear above the valid submitted version.",
    "After deployment, restart the Flask process and refresh the dashboard to ensure the running application uses the current submission logic.",
    "Do not delete historical submitted versions; they provide the audit trail. Only confirmed meaningless unsubmitted drafts should be cleaned up through an approved maintenance action.",
])

document.add_heading("8. Validation Performed", level=1)
add_bullets(document, [
    "Python application syntax validation completed successfully during the investigations.",
    "Shared autosave and Form B public-domain JavaScript passed Node syntax checks.",
    "Nine updated Form A templates passed Jinja parsing validation.",
    "Workflow validation completed with 15 tests passed and 13 subtests passed. Five SQLAlchemy legacy API warnings were reported; no test failures occurred.",
    "Git diff whitespace checks completed without errors; Windows line-ending conversion warnings are informational.",
    "The corrected Capstone waiver/declaration document exists in the configured static documents directory.",
])

document.add_heading("9. Deployment and Operational Checklist", level=1)
add_numbered(document, [
    "Back up the production database and application files.",
    "Deploy the updated application, templates and model/schema compatibility changes together.",
    "Restart all Flask application processes so no worker continues to use the older submission code.",
    "Log in as a test student, supervisor, reviewer and administrator and execute one complete correction workflow.",
    "Confirm the student sees comment fields, the corrected version is submitted without an extra draft, and the admin sees all decision actions.",
    "Generate, save, delete and regenerate a certificate draft; then issue/send a test certificate using non-production recipient details.",
    "Verify the Capstone waiver/declaration download from the Ethics Pack page.",
    "Schedule the Form B/Form C draft-identity remediation and autosave integration tests as the next technical task.",
])

document.add_heading("10. Files and Components Most Directly Affected", level=1)
add_table(document, ["Component", "Purpose"], [
    ("app/ethics_production_app/app.py", "Workflow, feedback, resubmission, certificate and admin decision logic."),
    ("app/models/ethics_legacy.py", "Version-source and dynamic certificate content fields for Forms A, B and C."),
    ("app/app_factory.py", "Schema compatibility/bootstrap support for new fields."),
    ("templates/student-view-feedback.html", "Student response/comment interface."),
    ("templates/chair-forms-dashboard.html", "Admin statuses, decision options and certificate actions."),
    ("templates/edit_certificate.html and certificate views", "Dynamic sections/subsections and certificate draft controls."),
    ("templates/ethics_pack.html", "Corrected waiver/declaration download link."),
    ("Form A entry, answer and review templates", "Expanded and consistently numbered 5.5.9/5.5.10 questions."),
], widths=[3.0, 4.3])

document.add_heading("11. Final Conclusion", level=1)
document.add_paragraph(
    "The principal correction, feedback and certificate workflows are now aligned with the requested business process. A student can receive feedback, submit a corrected version, provide comments, retain an auditable version chain and return the application to Ethics. Ethics Admin can recognise prior minor-change approval, choose among review, reviewer reassignment, return-to-student and certificate actions, and manage certificate drafts safely. The remaining priority is to unify Form B and Form C draft resolution and add automated autosave persistence tests before those forms are considered equally robust."
)

document.core_properties.title = "JBS Ethics System Final Implementation and Workflow Report"
document.core_properties.subject = "Completed fixes, workflow explanation, validation and follow-up items"
document.core_properties.author = "JBS Ethics Application Project"
document.core_properties.keywords = "ethics workflow, student feedback, resubmission, certificate, autosave"

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
document.save(OUTPUT)
print(OUTPUT)
