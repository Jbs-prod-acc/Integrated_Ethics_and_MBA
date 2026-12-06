"""Deterministic, idempotent demo fixtures for cross-workflow acceptance tests."""

import base64
import hashlib
import json
import os
from datetime import datetime, timedelta

from .extensions import db
from .models import (
    Base,
    FormARequirements,
    FormB,
    MbaDiscipline,
    MbaForm,
    MbaProject,
    MbaProjectDocument,
    MbaRole,
    MbaScholarProfile,
    MbaScholarRole,
    MbaSecurityEvent,
    MbaStudentProfile,
    MbaUser,
    MbaUserSignature,
    ProjectStatus,
    Survey,
    SurveyRecipient,
    SurveyResponse,
    User,
    UserRole,
    Watched,
    db_session,
    engine,
)


DEFAULT_WORKFLOW_PASSWORD = "Workflow-Test-Only-2026!"

STUDENT_STAGE_ACCOUNTS = (
    {"email": "student.onboarding@demo.test", "name": "Naledi Newcomer", "stage": "onboarding", "label": "Complete profile and signature"},
    {"email": "student.draft@demo.test", "name": "Dineo Draft", "stage": "draft", "label": "Complete and submit JBS 5"},
    {"email": "student.supervisor@demo.test", "name": "Sizwe Supervised", "stage": "supervisor", "label": "Complete the Supervisor Agreement"},
    {"email": "student.ethics@demo.test", "name": "Esihle Ethics", "stage": "ethics", "label": "Ethics application awaiting supervisor review"},
    {"email": "student.approved@demo.test", "name": "Amara Approved", "stage": "approved", "label": "Ethics and JBS 5 approved; complete JBS 10"},
    {"email": "student.assessment@demo.test", "name": "Ayanda Assessment", "stage": "assessment", "label": "Manuscript released to assessors"},
    {"email": "student.corrections@demo.test", "name": "Chipo Corrections", "stage": "corrections", "label": "Respond to released assessor comments"},
    {"email": "student.hdc@demo.test", "name": "Hlelo Committee", "stage": "hdc", "label": "Final results awaiting HDC review"},
    {"email": "student.completed@demo.test", "name": "Gugu Graduate", "stage": "completed", "label": "Graduated; approved final assessment"},
)
STUDENT_STAGE_ACCOUNTS = tuple(
    dict(account, mba_role="student", ethics_role="STUDENT", student_number=229900101 + index)
    for index, account in enumerate(STUDENT_STAGE_ACCOUNTS)
)

WORKFLOW_ACCOUNTS = (
    {"email": "ethics.standalone@demo.test", "name": "Standalone Ethics Applicant", "ethics_role": "STUDENT"},
    {"email": "workflow.student@demo.test", "name": "Thandi Workflow", "mba_role": "student", "ethics_role": "STUDENT"},
    {"email": "workflow.supervisor@demo.test", "name": "Prof Sam Supervisor", "mba_role": "scholar", "scholar_role": "supervisor", "ethics_role": "SUPERVISOR"},
    {"email": "workflow.examiner1@demo.test", "name": "Dr Eva Examiner", "mba_role": "examiner"},
    {"email": "workflow.examiner2@demo.test", "name": "Dr Enzo Examiner", "mba_role": "examiner"},
    {"email": "workflow.scholarboth@demo.test", "name": "Dr Bela Scholar", "mba_role": "scholar", "scholar_role": "both"},
    {"email": "workflow.hdc@demo.test", "name": "Prof Hope HDC", "mba_role": "hdc", "ethics_role": "REC"},
    {"email": "workflow.admin@demo.test", "name": "Anele MBA Admin", "mba_role": "admin", "ethics_role": "ADMIN"},
    {"email": "workflow.mainadmin@demo.test", "name": "Morgan Main Admin", "mba_role": "main_admin", "ethics_role": "SUPER_ADMIN"},
    {"email": "workflow.maintenance@demo.test", "name": "Mpho Maintenance", "mba_role": "maintenance"},
    {"email": "workflow.reviewer@demo.test", "name": "Rene Ethics Reviewer", "ethics_role": "REVIEWER"},
) + STUDENT_STAGE_ACCOUNTS

def _demo_pdf_bytes():
    """Build a complete, readable PDF without requiring an optional renderer."""
    stream = (
        b"BT /F1 22 Tf 58 730 Td (MBA Ethics demo document) Tj "
        b"0 -34 Td /F1 14 Tf (Test data only) Tj "
        b"0 -36 Td /F1 11 Tf (Sample evidence for testing forms, downloads and workflow stages.) Tj "
        b"0 -22 Td (This document is not an official approval or assessment.) Tj ET\n"
    )
    objects = (
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /MediaBox [0 0 612 792] /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream",
    )
    document = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(document))
        document.extend(f"{number} 0 obj\n".encode("ascii") + content + b"\nendobj\n")
    xref_offset = len(document)
    document.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets:
        document.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    document.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii"))
    return bytes(document)


STUB_PDF = _demo_pdf_bytes()
ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _split_name(name):
    parts = name.split()
    if parts and parts[0] in {"Prof", "Dr", "Mr", "Mrs", "Ms"}:
        parts = parts[1:]
    return (parts[0] if parts else "Workflow", " ".join(parts[1:]) if len(parts) > 1 else "User")


def _mba_role(account):
    return account.get("mba_role")


def _upsert_mba_user(account, password):
    email = account["email"]
    first_name, last_name = _split_name(account["name"])
    user = MbaUser.query.filter(db.func.lower(MbaUser.email) == email.lower()).first()
    if user is None:
        user = MbaUser(email=email)
        db.session.add(user)
    user.first_name = first_name
    user.last_name = last_name
    user.mba_access = bool(_mba_role(account))
    user.role = _mba_role(account)
    user.scholar_role = account.get("scholar_role")
    user.ethics_access = bool(account.get("ethics_role"))
    user.ethics_role = (account.get("ethics_role") or "").lower() or None
    user.authenticated_student = account.get("ethics_role") == "STUDENT"
    user.is_active = True
    user.popia_confirmed_at = user.popia_confirmed_at or datetime.utcnow()
    user.popia_notice_version = user.popia_notice_version or "demo-v1"
    user.set_password(password)
    db.session.flush()
    if not _mba_role(account):
        # SQLAlchemy's Python-side default may populate ``student`` during the
        # insert even though this is an Ethics-only identity. Clear it in the
        # follow-up update while keeping the unified row for Ethics SSO.
        user.role = None
        user.scholar_role = None
    return user


def _complete_mba_profile(user, account):
    if account.get("stage") == "onboarding":
        # Deliberately leave this identity at the actual profile gate.
        user.has_profile = False
        user.has_signature = False
        return
    if not account.get("mba_role"):
        user.has_profile = False
        return
    if user.role == MbaRole.STUDENT.value:
        profile = user.student_profile or MbaStudentProfile(user_id=user.id)
        db.session.add(profile)
        profile.name = user.first_name
        profile.surname = user.last_name
        profile.title = "Ms"
        profile.contact = "0710000001"
        student_number = account.get("student_number", 229900001)
        profile.student_number = str(student_number)
        profile.secondary_email = user.email.replace("@", ".secondary@")
        profile.module = "MBA Capstone Project"
        profile.block_id = "Demo Block"
        profile.degree = "MBA"
        profile.address = "JBS Demo Campus"
        profile.postal_code = "2006"
        profile.id_passport_number = f"DEMO-STUDENT-{student_number}"
        profile.default_signing_location = "Johannesburg"
        user.student_number = student_number
    elif user.role in {
        MbaRole.SCHOLAR.value,
        MbaRole.EXAMINER.value,
        MbaRole.HDC.value,
        MbaRole.ADMIN.value,
        MbaRole.MAIN_ADMIN.value,
    }:
        profile = user.scholar_profile or MbaScholarProfile(user_id=user.id)
        db.session.add(profile)
        profile.name = user.first_name
        profile.surname = user.last_name
        profile.title = "Prof" if user.role == MbaRole.HDC.value else "Dr"
        profile.contact = "0115590000"
        profile.department = "Johannesburg Business School"
        profile.position = "Workflow Test Stakeholder"
        profile.affiliation = "University of Johannesburg"
        profile.address = "JBS Demo Campus"
        profile.postal_code = "2006"
        profile.default_signing_location = "Johannesburg"
        profile.staff_number = f"DEMO-{user.id}"
        profile.id_passport_number = f"DEMO-STAFF-{user.id}"
        profile.qualification = "Doctorate"
        profile.skills = "research governance and workflow testing"
        profile.research_themes = "business ethics"
        profile.research_interests = "workflow assurance"
        profile.research_disciplines = "management"
    user.has_profile = user.role != MbaRole.MAINTENANCE.value


def _upsert_signatures(user):
    if not user.mba_access or user.role == MbaRole.MAINTENANCE.value:
        return
    signature_types = ["primary"]
    if user.role == MbaRole.HDC.value:
        signature_types.extend(["head_of_department", "director_of_school", "executive_dean"])
    for signature_type in signature_types:
        row = MbaUserSignature.query.filter_by(user_id=user.id, signature_type=signature_type, is_active=True).first()
        if row is None:
            row = MbaUserSignature(
                user_id=user.id,
                file_data=ONE_PIXEL_PNG,
                mime_type="image/png",
                file_size=len(ONE_PIXEL_PNG),
                sha256=hashlib.sha256(ONE_PIXEL_PNG + str(user.id).encode() + signature_type.encode()).hexdigest(),
                source="workflow_demo",
                signature_type=signature_type,
                is_active=True,
            )
            db.session.add(row)
        row.printed_name = account_display_name(user)
    user.has_signature = True


def account_display_name(user):
    return " ".join(part for part in (user.first_name, user.last_name) if part).strip() or user.email


def _upsert_document(project, doc_type, uploader_id):
    doc = MbaProjectDocument.query.filter_by(project_id=project.id, doc_type=doc_type).first()
    if doc is None:
        doc = MbaProjectDocument(
            project_id=project.id,
            doc_type=doc_type,
            original_name=f"{doc_type}.pdf",
            stored_name=f"workflow_{project.id}_{doc_type}.pdf",
            uploaded_by_id=uploader_id,
        )
        db.session.add(doc)
    doc.file_data = STUB_PDF
    doc.mime_type = "application/pdf"
    doc.file_size = len(STUB_PDF)
    doc.uploaded_at = datetime.utcnow() - timedelta(days=1)
    return doc


def _upsert_form(project, form_type, payload, *, supervisor_signed=False):
    form = MbaForm.query.filter_by(project_id=project.id, form_type=form_type).first()
    if form is None:
        form = MbaForm(project_id=project.id, form_type=form_type)
        db.session.add(form)
    form.payload = payload
    form.student_signed = True
    form.supervisor_signed = supervisor_signed
    form.submitted_at = datetime.utcnow() - timedelta(days=2)
    return form


def _seed_mba_workflow(users):
    discipline = MbaDiscipline.query.filter_by(name="Workflow Assurance").first()
    if discipline is None:
        discipline = MbaDiscipline(name="Workflow Assurance", is_active=True, sort_order=999)
        db.session.add(discipline)
        db.session.flush()

    student = users["workflow.student@demo.test"]
    supervisor = users["workflow.supervisor@demo.test"]
    examiner1 = users["workflow.examiner1@demo.test"]
    examiner2 = users["workflow.examiner2@demo.test"]
    statuses = (
        ProjectStatus.CREATED.value,
        ProjectStatus.ADMIN_SUBMITTED.value,
        ProjectStatus.JBS5_SUBMITTED_TO_HDC.value,
        ProjectStatus.JBS5_HDC_APPROVED.value,
        ProjectStatus.ADMIN_APPROVED.value,
        ProjectStatus.HDC_VERIFIED.value,
        ProjectStatus.RESULTS_SUBMITTED_TO_HDC.value,
        ProjectStatus.RESULTS_APPROVED.value,
        ProjectStatus.GRADUATED.value,
    )
    projects = {}
    for index, status in enumerate(statuses, start=1):
        title = f"Workflow Demonstration Stage {index} Management Study"
        project = MbaProject.query.filter_by(student_id=student.id, project_title=title).first()
        if project is None:
            project = MbaProject(
                student_id=student.id,
                project_title=title,
                project_description=f"Acceptance fixture for the {status} stage.",
                discipline=discipline.name,
                discipline_id=discipline.id,
            )
            db.session.add(project)
            db.session.flush()
        project.project_status = status
        project.primary_supervisor_id = supervisor.id
        project.primary_supervisor_invitation_status = "accepted"
        project.supervisor_confirmed = True
        project.assignment_confirmed = True
        project.supervisor_accepted_at = datetime.utcnow() - timedelta(days=30)
        project.assessor_1_id = examiner1.id
        project.assessor_2_id = examiner2.id
        project.assessor_1_invitation_status = "accepted"
        project.assessor_2_invitation_status = "accepted"
        project.assessors_confirmed = True
        project.module_completion_status = "completed"
        projects[status] = project

    final_project = projects[ProjectStatus.RESULTS_SUBMITTED_TO_HDC.value]
    final_project.jbs5_hdc_approved_at = datetime.utcnow() - timedelta(days=25)
    final_project.results_submitted_to_hdc_at = datetime.utcnow() - timedelta(hours=4)
    final_project.results_hdc_decision = "pending"

    student_docs = (
        "jbs5",
        "jbs10",
        "jbs1_declaration",
        "plagiarism_declaration",
        "affidavit_stamped",
        "global_document",
        "combined_turnitin_ai_report",
        "ethics_certificate",
        "dissertation",
    )
    for doc_type in student_docs:
        _upsert_document(final_project, doc_type, student.id)
    _upsert_document(final_project, "assessment_summary", supervisor.id)
    _upsert_document(final_project, "assessor_report_assessor_1", examiner1.id)
    _upsert_document(final_project, "assessor_report_assessor_2", examiner2.id)

    _upsert_form(final_project, "jbs5", {"research_title": final_project.project_title}, supervisor_signed=True)
    _upsert_form(final_project, "jbs10", {"supervisor_signature": account_display_name(supervisor)}, supervisor_signed=True)
    _upsert_form(final_project, "jbs1_declaration", {"office_program_manager": "Demo Admin"}, supervisor_signed=True)
    _upsert_form(final_project, "assessment_result_assessor_1", {"grade": "72", "recommendation": "Pass"})
    _upsert_form(final_project, "assessment_result_assessor_2", {"grade": "76", "recommendation": "Pass"})
    _upsert_form(final_project, "assessment_summary", {"capstone_average": "74", "final_mark": "74"}, supervisor_signed=True)
    return final_project


def _seed_student_stages(users):
    """Give each student one coherent project with all earlier gates satisfied."""
    now = datetime.utcnow()
    date_value = (now - timedelta(days=10)).strftime("%Y-%m-%d")
    supervisor = users["workflow.supervisor@demo.test"]
    admin = users["workflow.admin@demo.test"]
    discipline = MbaDiscipline.query.filter_by(name="Workflow Assurance").one()
    statuses = {
        "draft": ProjectStatus.CREATED.value,
        "supervisor": ProjectStatus.ADMIN_SUBMITTED.value,
        "ethics": ProjectStatus.ADMIN_SUBMITTED.value,
        "approved": ProjectStatus.JBS5_HDC_APPROVED.value,
        "assessment": ProjectStatus.HDC_VERIFIED.value,
        "corrections": ProjectStatus.HDC_VERIFIED.value,
        "hdc": ProjectStatus.RESULTS_SUBMITTED_TO_HDC.value,
        "completed": ProjectStatus.GRADUATED.value,
    }
    stages = []
    for account in STUDENT_STAGE_ACCOUNTS:
        stage = account["stage"]
        student = users[account["email"]]
        entry = {"email": student.email, "stage": stage, "label": account["label"], "project_id": None}
        stages.append(entry)
        if stage == "onboarding":
            continue
        title = f"Responsible Management Practices in the {stage.title()} Demonstration Study"
        project = MbaProject.query.filter_by(student_id=student.id, project_title=title).first()
        if project is None:
            project = MbaProject(student_id=student.id, project_title=title, project_description=account["label"], discipline=discipline.name, discipline_id=discipline.id)
            db.session.add(project)
            db.session.flush()
        entry["project_id"] = project.id
        project.project_status = statuses[stage]
        project.qualification = "MBA"
        project.primary_supervisor_id = supervisor.id if stage != "draft" else None
        project.primary_supervisor_invitation_status = "accepted" if stage != "draft" else None
        project.supervisor_accepted_at = now - timedelta(days=30) if stage != "draft" else None
        project.supervisor_confirmed = stage != "draft"
        project.assignment_confirmed = stage != "draft"
        project.module_completion_status = "completed" if stage != "draft" else "not_checked"
        project.module_completion_response = "yes" if stage != "draft" else None
        project.jbs5_hdc_approved_at = now - timedelta(days=20) if stage in {"approved", "assessment", "corrections", "hdc", "completed"} else None
        project.results_hdc_decision = "approved" if stage == "completed" else "pending" if stage == "hdc" else None
        project.results_submitted_to_hdc_at = now - timedelta(days=2) if stage in {"hdc", "completed"} else None
        project.results_hdc_reviewed_at = now - timedelta(days=1) if stage == "completed" else None
        project.results_hdc_approved_mark = 74 if stage == "completed" else None
        project.results_hdc_approved_classification = "Merit" if stage == "completed" else None
        project.results_released_to_supervisor_at = now - timedelta(hours=12) if stage == "completed" else None
        project.corrections_requested_at = now - timedelta(days=2) if stage == "corrections" else None
        project.assessment_results_forwarded_to_supervisor_at = now - timedelta(days=2) if stage == "corrections" else None
        project.corrections_released_to_student_at = now - timedelta(days=1) if stage == "corrections" else None
        project.corrections_student_resubmitted_at = None
        project.corrections_supervisor_approved_at = None
        project.corrections_supervisor_rejected_at = None
        if stage == "draft":
            continue

        payload = {
            "full_name": account["name"], "student_name": account["name"],
            "student_number": str(account["student_number"]), "email": student.email,
            "research_title": title, "discipline": discipline.name, "degree": "MBA",
            "signature_name": account["name"], "signature_date": date_value,
            "supervisor_signature": account_display_name(supervisor), "supervisor_signature_date": date_value,
        }
        _upsert_document(project, "jbs5", student.id)
        _upsert_form(project, "jbs5", dict(payload, abstract="Demonstration research on responsible management practices."), supervisor_signed=stage != "supervisor")
        if stage == "supervisor":
            continue
        _upsert_document(project, "supervisor_agreement", student.id)
        _upsert_form(project, "supervisor_agreement", dict(payload, agreement_declaration=True), supervisor_signed=True)
        if stage == "ethics":
            continue
        _upsert_document(project, "ethics_certificate", student.id)
        if stage == "approved":
            continue

        for doc_type in ("jbs10", "intent_to_submit", "jbs1_declaration", "plagiarism_declaration", "affidavit_stamped", "global_document", "combined_turnitin_ai_report"):
            _upsert_document(project, doc_type, student.id)
        for form_type in ("jbs10", "intent_to_submit", "jbs1_declaration", "plagiarism_declaration", "affidavit"):
            _upsert_form(project, form_type, dict(payload, office_program_manager=account_display_name(admin), office_program_manager_date=date_value, supervisor_agree_signature=account_display_name(supervisor)), supervisor_signed=True)
        _upsert_document(project, "dissertation", admin.id)
        _upsert_document(project, "external_examiner_nomination", supervisor.id)
        _upsert_form(project, "external_examiner_nomination", dict(payload, supervisor_signature_name=account_display_name(supervisor)), supervisor_signed=True)
        project.nomination_form_submitted = True
        project.nomination_form_approved = True
        project.assessors_confirmed = True
        project.assessors_nominated_at = now - timedelta(days=12)
        project.dissertation_released_to_assessors = True
        project.dissertation_released_at = now - timedelta(days=8)
        for slot, email, grade in (("assessor_1", "workflow.examiner1@demo.test", "72"), ("assessor_2", "workflow.examiner2@demo.test", "76")):
            assessor = users[email]
            setattr(project, f"{slot}_id", assessor.id)
            setattr(project, f"{slot}_invitation_status", "accepted")
            setattr(project, f"{slot}_hdc_decision", "approved")
            setattr(project, f"{slot}_hdc_decision_at", now - timedelta(days=9))
            setattr(project, f"{slot}_hdc_decision_assessor_id", assessor.id)
            for prefix in ("assessor_temp_appointment", "assessor_temp_claim", "assessor_cv", "assessor_highest_qualification"):
                _upsert_document(project, f"{prefix}_{slot}", assessor.id)
            if stage == "assessment":
                continue
            recommendation = "Accept subject to minor revisions to the satisfaction of the Supervisor / Head of School" if stage == "corrections" else "Accept"
            _upsert_form(project, f"assessment_result_{slot}", dict(payload, grade=grade, recommendation=recommendation, assessor_name=account_display_name(assessor), written_assessment="Clarify how the study findings relate to the research objectives and update the conclusion."))
            _upsert_document(project, f"assessor_report_{slot}", assessor.id)
        if stage in {"hdc", "completed"}:
            _upsert_document(project, "assessment_summary", supervisor.id)
            _upsert_form(project, "assessment_summary", dict(payload, capstone_average="74", final_mark="74", supervisor_signature_name=account_display_name(supervisor)), supervisor_signed=True)
    return stages


def _seed_ethics_workflow(password):
    Base.metadata.create_all(engine)
    legacy_users = {}
    for account in WORKFLOW_ACCOUNTS:
        ethics_role = account.get("ethics_role")
        if not ethics_role:
            continue
        user = db_session.query(User).filter(db.func.lower(User.email) == account["email"].lower()).first()
        if user is None:
            user = User(
                full_name=account["name"],
                email=account["email"],
                password=password,
                role=UserRole(ethics_role),
            )
            db_session.add(user)
        else:
            user.full_name = account["name"]
            user.role = UserRole(ethics_role)
            user.password = password
        user.authenticate_student = "true"
        user.authenticated_student = True
        legacy_users[account["email"]] = user
    db_session.flush()

    supervisor = legacy_users["workflow.supervisor@demo.test"]
    for account in STUDENT_STAGE_ACCOUNTS:
        student = legacy_users[account["email"]]
        stage = account["stage"]
        student.student_number = account["student_number"]
        student.supervisor_id = supervisor.user_id if stage not in {"onboarding", "draft"} else None
        if stage in {"onboarding", "draft"}:
            continue
        watched = db_session.query(Watched).filter_by(user_id=student.user_id).first()
        if watched is None:
            db_session.add(Watched(user_id=student.user_id, watched=True))
        else:
            watched.watched = True
        if stage == "supervisor":
            continue
        requirements = db_session.query(FormARequirements).filter_by(user_id=student.user_id).first()
        if requirements is None:
            requirements = FormARequirements(user_id=student.user_id, form_type="B")
            db_session.add(requirements)
        requirements.proposal_path = STUB_PDF
        requirements.proposal_path_filename = "demo_research_proposal.pdf"
        form = db_session.query(FormB).filter_by(user_id=student.user_id).first()
        if form is None:
            form = FormB(user_id=student.user_id)
            db_session.add(form)
        form.applicant_name = student.full_name
        form.student_number = str(student.student_number)
        form.institution = "University of Johannesburg"
        form.department = "Johannesburg Business School"
        form.degree = "MBA"
        form.mobile = "0710000001"
        form.email = student.email
        form.supervisor = supervisor.full_name
        form.supervisor_email = supervisor.email
        form.study_title = f"Responsible Management Practices in the {stage.title()} Demonstration Study"
        form.project_description = "Demonstration secondary-data study of responsible management."
        form.data_nature = "Public, anonymised secondary research data"
        form.data_origin = "Public demonstration dataset"
        form.data_public = True
        form.personal_info = False
        form.risk_level = "Low"
        form.proposal_path = STUB_PDF
        form.proposal_filename = "demo_research_proposal.pdf"
        form.declaration_name = student.full_name
        form.declaration_date = datetime.utcnow() - timedelta(days=21)
        form.submitted = True
        form.submitted_at = datetime.utcnow() - timedelta(days=20)
        pending = stage == "ethics"
        form.form_supervisor_status = "Submitted" if pending else "Approved"
        form.submitted_to_admin = not pending
        form.rejected_or_accepted = not pending
        form.status = None if pending else "Approved"
        form.rec_status = None if pending else "Approved"
        form.ethics_decision = None if pending else "Approved"
        form.supervisor_signature = None if pending else supervisor.full_name
        form.signature_date = None if pending else datetime.utcnow() - timedelta(days=19)
        form.certificate_received = not pending
        form.certificate_issued = None if pending else datetime.utcnow() - timedelta(days=5)
        form.certificate_end_date = None if pending else datetime.utcnow() + timedelta(days=1095)
        form.certificate_code = None if pending else f"JBS-ETHICS-DEMO-{student.student_number}"
        form.certificate_heading = None if pending else "Ethical Clearance Granted"
        form.certificate_issuer = None if pending else "Demonstration Research Ethics Committee"

    student = legacy_users["workflow.student@demo.test"]
    student.student_number = 229900001
    student.supervisor_id = supervisor.user_id
    requirements = db_session.query(FormARequirements).filter_by(user_id=student.user_id).first()
    if requirements is None:
        requirements = FormARequirements(user_id=student.user_id, form_type="B")
        db_session.add(requirements)
    requirements.proposal_path = STUB_PDF
    requirements.proposal_path_filename = "demo_research_proposal.pdf"
    watched = db_session.query(Watched).filter_by(user_id=student.user_id).first()
    if watched is None:
        db_session.add(Watched(user_id=student.user_id, watched=True))
    else:
        watched.watched = True

    form = db_session.query(FormB).filter_by(user_id=student.user_id).first()
    if form is None:
        form = FormB(user_id=student.user_id)
        db_session.add(form)
    form.applicant_name = student.full_name
    form.student_number = str(student.student_number)
    form.email = student.email
    form.supervisor = supervisor.full_name
    form.supervisor_email = supervisor.email
    form.study_title = "Workflow Demonstration Stage Seven Management Study"
    form.submitted = True
    form.submitted_at = datetime.utcnow() - timedelta(days=20)
    form.status = "Approved"
    form.rec_status = "Approved"
    form.certificate_issued = datetime.utcnow() - timedelta(days=5)
    form.certificate_end_date = datetime.utcnow() + timedelta(days=1095)
    form.certificate_code = "JBS-ETHICS-DEMO-001"
    form.certificate_received = True
    form.certificate_heading = "Ethical Clearance Granted"

    survey = db_session.query(Survey).filter_by(title="Workflow Acceptance Survey").first()
    if survey is None:
        survey = Survey(
            title="Workflow Acceptance Survey",
            introduction="Confirm that the end-to-end workflow is clear and usable.",
            questions_json=json.dumps(
                [
                    {"text": "How clear was the workflow?", "type": "rating", "required": True},
                    {"text": "What should be improved?", "type": "textarea", "required": False},
                ]
            ),
            audience_type="selected_students",
            created_by_user_id=legacy_users["workflow.mainadmin@demo.test"].user_id,
            is_active=True,
        )
        db_session.add(survey)
        db_session.flush()
    for account in WORKFLOW_ACCOUNTS:
        if account.get("ethics_role") != "STUDENT":
            continue
        recipient_student = legacy_users[account["email"]]
        recipient = db_session.query(SurveyRecipient).filter_by(survey_id=survey.survey_id, student_user_id=recipient_student.user_id).first()
        if recipient is None:
            db_session.add(SurveyRecipient(survey_id=survey.survey_id, student_user_id=recipient_student.user_id))
        db_session.query(SurveyResponse).filter_by(survey_id=survey.survey_id, student_user_id=recipient_student.user_id).delete(synchronize_session=False)
    db_session.commit()
    return survey.survey_id


def seed_workflow_demo(password=DEFAULT_WORKFLOW_PASSWORD):
    """Seed every stakeholder and representative workflow state; safe to rerun."""
    if (db.engine.dialect.name != "sqlite" or engine.dialect.name != "sqlite") and os.getenv("ALLOW_WORKFLOW_DEMO_SEED", "").lower() not in {"1", "true", "yes"}:
        raise RuntimeError(
            "Refusing to seed a non-SQLite database. Set ALLOW_WORKFLOW_DEMO_SEED=true only for an approved demo/test database."
        )
    db.create_all()
    users = {}
    for account in WORKFLOW_ACCOUNTS:
        user = _upsert_mba_user(account, password)
        _complete_mba_profile(user, account)
        if account.get("stage") != "onboarding":
            _upsert_signatures(user)
        users[account["email"]] = user
    db.session.commit()

    final_project = _seed_mba_workflow(users)
    student_stages = _seed_student_stages(users)
    if not MbaSecurityEvent.query.filter_by(event_type="fixture_ready").first():
        db.session.add(
            MbaSecurityEvent(
                event_type="fixture_ready",
                severity="info",
                user_email="workflow.maintenance@demo.test",
                message="Cross-workflow acceptance fixture is ready",
                details="No production credentials or personal data are included.",
            )
        )
    db.session.commit()

    survey_id = _seed_ethics_workflow(password)
    return {
        "password": password,
        "accounts": WORKFLOW_ACCOUNTS,
        "final_project_id": final_project.id,
        "survey_id": survey_id,
        "student_stages": student_stages,
    }
