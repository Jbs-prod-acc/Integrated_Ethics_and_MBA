"""Acceptance checks for role access and the initial Capstone approval path."""

from io import BytesIO
import unittest
from unittest.mock import patch

from flask import g, render_template
from flask_login import login_user

import test_workflow_system as workflow_tests

from app import create_app
from app.extensions import db
from app.models import MbaDiscipline, MbaForm, MbaProject, MbaProjectDocument, MbaUser, ProjectStatus, db_session, engine
from app.workflow_demo import STUB_PDF, seed_workflow_demo


class WorkflowTransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(workflow_tests.TestConfig)
        with cls.app.app_context():
            cls.fixture = seed_workflow_demo()

    @classmethod
    def tearDownClass(cls):
        with cls.app.app_context():
            db.session.remove()
            db.engine.dispose()
        db_session.remove()
        engine.dispose()

    def setUp(self):
        self.context = self.app.app_context()
        self.context.push()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.rollback()
        db.session.remove()
        db_session.rollback()
        db_session.remove()
        self.context.pop()

    def user(self, short_name):
        return MbaUser.query.filter_by(email=f"workflow.{short_name}@demo.test").one()

    def sign_in(self, short_name):
        user = self.user(short_name)
        with self.client.session_transaction() as session:
            session.clear()
            session["_user_id"] = user.get_id()
            session["_fresh"] = True
        g.pop("_login_user", None)
        return user

    def test_all_role_dashboards_and_booking_pages_render(self):
        roles = {
            "student": "/mba/student-dashboard",
            "supervisor": "/mba/scholar-dashboard",
            "examiner1": "/mba/examiner-dashboard",
            "hdc": "/mba/hdc-dashboard",
            "admin": "/mba/admin-dashboard",
            "mainadmin": "/mba/admin-dashboard",
            "maintenance": "/mba/maintenance/security",
        }
        for role, path in roles.items():
            with self.subTest(role=role):
                self.sign_in(role)
                response = self.client.get(path)
                self.assertEqual(200, response.status_code)
                if role != "maintenance":
                    self.assertEqual(200, self.client.get("/mba/profile").status_code)
                if role in {"student", "supervisor", "admin", "mainadmin"}:
                    for route in ("/mba/booking", "/mba/booking/api/me", "/mba/booking/api/schedule"):
                        self.assertEqual(200, self.client.get(route).status_code, route)

    def test_student_cannot_read_staff_assessment_documents_or_other_projects(self):
        student = self.sign_in("student")
        project = db.session.get(MbaProject, self.fixture["final_project_id"])
        restricted = MbaProjectDocument.query.filter_by(project_id=project.id, doc_type="assessor_report_assessor_1").one()
        self.assertEqual(403, self.client.get(f"/mba/projects/{project.id}/documents/{restricted.id}/download").status_code)
        other_project = MbaProject(
            student_id=self.user("examiner2").id,
            project_title="Independent Leadership Study",
            project_description="Ownership isolation fixture.",
            discipline="Management",
        )
        db.session.add(other_project)
        db.session.commit()
        self.assertNotEqual(student.id, other_project.student_id)
        self.assertEqual(403, self.client.get(f"/mba/projects/{other_project.id}/fill-form/jbs5").status_code)

    def test_reviewed_jbs5_cannot_be_replaced_by_raw_pdf_upload(self):
        self.sign_in("student")
        project = db.session.get(MbaProject, self.fixture["final_project_id"])
        document = MbaProjectDocument.query.filter_by(project_id=project.id, doc_type="jbs5").one()
        before = (document.file_data, document.uploaded_at, project.project_status)
        response = self.client.post(
            f"/mba/projects/{project.id}/upload-form",
            data={"doc_type": "jbs5", "form_file": (BytesIO(STUB_PDF + b"replacement"), "replacement.pdf")},
        )
        self.assertEqual(302, response.status_code)
        db.session.expire_all()
        self.assertEqual(before, (document.file_data, document.uploaded_at, project.project_status))

    def test_student_summary_prioritizes_actual_review_stage(self):
        student = self.user("student")
        project = db.session.get(MbaProject, self.fixture["final_project_id"])
        expectations = {
            "jbs5_submitted_to_hdc": "Wait for HDC to review and approve JBS5.",
            "admin_approved": "Wait for HDC to approve the assessor nominations.",
            "results_submitted_to_hdc": "HDC is reviewing the assessment results.",
            "results_declined": "HDC returned the assessment results.",
            "results_approved": "HDC approved the final assessment results.",
            "graduated": "Your Capstone Project is complete.",
        }
        with self.app.test_request_context("/mba/student-dashboard"):
            login_user(student)
            # Historical records can have incomplete old evidence. Their
            # summary must still report their current approved/review stage.
            for status, expected in expectations.items():
                with self.subTest(status=status):
                    project.project_status = status
                    html = render_template("mba/_student_project_card.html", project=project)
                    self.assertIn(expected, html)

    def test_student_submission_supervisor_acceptance_and_hdc_approval(self):
        """Exercise real POST handlers; replace only the external PDF renderer."""
        generated_pdf = (STUB_PDF, "pdf", "application/pdf")
        with patch("app.mba.routes_forms.generate_form_submission_download_bytes", return_value=generated_pdf), patch(
            "app.mba.route_support.generate_form_submission_download_bytes", return_value=generated_pdf
        ):
            student = self.sign_in("student")
            discipline = MbaDiscipline.query.filter_by(is_active=True).first()
            response = self.client.post("/mba/projects/new", data={
                "project_title": "Responsible Leadership in Community Enterprises",
                "project_description": "An acceptance study of responsible management practices.",
                "discipline_id": discipline.id,
            })
            self.assertEqual(302, response.status_code)
            self.assertIn("/fill-form/jbs5", response.location)
            project_id = int(response.location.split("/projects/")[1].split("/")[0])
            project = db.session.get(MbaProject, project_id)
            response = self.client.post(f"/mba/projects/{project_id}/fill-form/jbs5", data={
                "student_number": student.student_profile.student_number,
                "research_title": project.project_title,
                "abstract": project.project_description,
                "student_signature": "Thandi Workflow",
                "student_signature_date": "2026-11-30",
            })
            self.assertEqual(302, response.status_code)
            db.session.expire_all()
            self.assertEqual(ProjectStatus.ADMIN_SUBMITTED.value, project.project_status)

            self.sign_in("admin")
            supervisor = self.user("supervisor")
            response = self.client.post(f"/mba/projects/{project_id}/admin-action", data={
                "action": "invite_selected_supervisors", "supervisor_ids": str(supervisor.id),
            })
            self.assertEqual(302, response.status_code)
            db.session.expire_all()
            self.assertEqual("pending", project.supervisor_invitations[0].status)

            self.sign_in("supervisor")
            signature_values = {
                "supervisor_full_name": "Prof Sam Supervisor",
                "supervisor_signing_location": "Johannesburg",
                "supervisor_signature_day": "30",
                "supervisor_signature_month": "November",
                "supervisor_signature_year": "2026",
                "supervisor_signature": "Prof Sam Supervisor",
                "supervisor_signature_name": "Prof Sam Supervisor",
            }
            response = self.client.post(f"/mba/projects/{project_id}/supervisor-fill-form", data=signature_values)
            self.assertEqual(302, response.status_code)
            db.session.expire_all()
            self.assertEqual(supervisor.id, project.primary_supervisor_id)
            self.assertEqual("accepted", project.supervisor_invitations[0].status)

            self.sign_in("student")
            response = self.client.post(f"/mba/projects/{project_id}/fill-form/supervisor_agreement", data={
                "supervisor_full_name": "Prof Sam Supervisor",
                "research_title": project.project_title,
                "student_signing_location": "Johannesburg",
                "student_signature_day": "30",
                "student_signature_month": "November",
                "student_signature_year": "2026",
                "student_signature": "Thandi Workflow",
                "student_signature_name": "Thandi Workflow",
            })
            self.assertEqual(302, response.status_code)
            self.sign_in("supervisor")
            response = self.client.post(f"/mba/projects/{project_id}/supervisor-sign-jbs5", data={
                "supervisor_signature": "Prof Sam Supervisor", "supervisor_signature_date": "2026-11-30",
            })
            self.assertEqual(302, response.status_code)
            self.assertTrue(MbaForm.query.filter_by(project_id=project_id, form_type="jbs5").one().supervisor_signed)

            self.sign_in("admin")
            response = self.client.post(f"/mba/projects/{project_id}/admin-action", data={"action": "forward_jbs5_to_hdc"})
            self.assertEqual(302, response.status_code)
            db.session.expire_all()
            self.assertEqual(ProjectStatus.JBS5_SUBMITTED_TO_HDC.value, project.project_status)
            self.sign_in("hdc")
            response = self.client.post(f"/mba/projects/{project_id}/hdc-sign-form/jbs5", data={
                "decision": "approve",
                "head_of_department_signature": "Hope HDC",
                "head_of_department_signature_date": "2026-11-30",
                "jbs_hdc_signature": "Hope HDC",
                "jbs_hdc_signature_date": "2026-11-30",
            })
            self.assertEqual(302, response.status_code)
            db.session.expire_all()
            self.assertEqual(ProjectStatus.JBS5_HDC_APPROVED.value, project.project_status)
            self.assertIsNotNone(project.jbs5_hdc_approved_at)


if __name__ == "__main__":
    unittest.main()
