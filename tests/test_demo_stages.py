"""Acceptance checks for the student accounts supplied for manual testing."""

import unittest

import test_workflow_system as workflow_tests

from app import create_app
from app.extensions import db
from app.models import FormARequirements, FormB, MbaProject, MbaUser, SurveyRecipient, User, db_session, engine
from app.mba.route_support import (
    all_assessor_acceptance_packs_complete,
    corrections_released_to_student,
    jbs1_program_manager_signed,
    jbs10_supervisor_signed,
    intent_to_submit_supervisor_signed,
    mba_profile_missing_fields,
    project_corrections_status,
    project_has_active_corrections,
    required_hdc_results_documents_missing,
)
from app.workflow_demo import DEFAULT_WORKFLOW_PASSWORD, STUDENT_STAGE_ACCOUNTS, seed_workflow_demo


class StudentDemoStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(workflow_tests.TestConfig)
        with cls.app.app_context():
            cls.fixture = seed_workflow_demo(DEFAULT_WORKFLOW_PASSWORD)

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

    def tearDown(self):
        db.session.rollback()
        db.session.remove()
        db_session.rollback()
        db_session.remove()
        self.context.pop()

    def user(self, stage):
        return MbaUser.query.filter_by(email=f"student.{stage}@demo.test").one()

    def project(self, stage):
        return MbaProject.query.filter_by(student_id=self.user(stage).id).one()

    def login(self, stage):
        client = self.app.test_client()
        response = client.post("/login?system=mba", data={"system": "mba", "email": self.user(stage).email, "password": DEFAULT_WORKFLOW_PASSWORD}, follow_redirects=True)
        self.assertEqual(200, response.status_code)
        return client, response

    def test_each_stage_has_distinct_identity_and_project(self):
        numbers = set()
        for account in STUDENT_STAGE_ACCOUNTS:
            user = self.user(account["stage"])
            self.assertTrue(user.check_password(DEFAULT_WORKFLOW_PASSWORD))
            if account["stage"] == "onboarding":
                self.assertTrue(mba_profile_missing_fields(user))
                self.assertEqual(0, MbaProject.query.filter_by(student_id=user.id).count())
            else:
                self.assertEqual([], mba_profile_missing_fields(user), account["email"])
                self.assertNotIn(user.student_number, numbers)
                numbers.add(user.student_number)
                self.project(account["stage"])

    def test_onboarding_lands_at_real_profile_gate(self):
        _, response = self.login("onboarding")
        self.assertEqual("/mba/profile", response.request.path)

    def test_later_stage_dashboards_render(self):
        for stage, phrase in (
            ("draft", b"Fill JBS 5 Form"),
            ("supervisor", b"Complete the Supervisor Agreement form"),
            ("ethics", b"Upload the Ethics Certificate"),
            ("approved", b"Complete JBS10"),
            ("assessment", b"Your assessors are reviewing"),
            ("corrections", b"Response to Assessors' Comments required"),
            ("hdc", b"HDC is reviewing the assessment results"),
            ("completed", b"Graduated"),
        ):
            with self.subTest(stage=stage):
                _, response = self.login(stage)
                self.assertEqual("/mba/student-dashboard", response.request.path)
                self.assertIn(phrase, response.data)

    def test_approved_account_can_open_released_jbs10(self):
        client, _ = self.login("approved")
        project = self.project("approved")
        response = client.get(f"/mba/projects/{project.id}/fill-form/jbs10")
        self.assertEqual(200, response.status_code)
        self.assertIn(b"JBS", response.data)

    def test_corrections_are_released_and_actionable(self):
        project = self.project("corrections")
        self.assertTrue(project_has_active_corrections(project))
        self.assertTrue(corrections_released_to_student(project))
        self.assertEqual("awaiting_student", project_corrections_status(project))
        client, _ = self.login("corrections")
        response = client.get("/mba/student-corrections")
        self.assertEqual(200, response.status_code)
        self.assertIn(b"Fill Response Form", response.data)
        response = client.get(f"/mba/projects/{project.id}/fill-form/corrections_response")
        self.assertEqual(200, response.status_code)

    def test_final_pack_has_coherent_completed_prerequisites(self):
        for stage in ("assessment", "corrections", "hdc", "completed"):
            with self.subTest(stage=stage):
                project = self.project(stage)
                self.assertTrue(jbs10_supervisor_signed(project))
                self.assertTrue(intent_to_submit_supervisor_signed(project))
                self.assertTrue(jbs1_program_manager_signed(project))
                self.assertTrue(all_assessor_acceptance_packs_complete(project))
        for stage in ("hdc", "completed"):
            self.assertEqual([], required_hdc_results_documents_missing(self.project(stage)))

    def test_ethics_pending_and_approved_accounts_have_dashboard_evidence(self):
        for stage in ("ethics", "approved", "assessment", "corrections", "hdc", "completed"):
            user = db_session.query(User).filter_by(email=f"student.{stage}@demo.test").one()
            form = db_session.query(FormB).filter_by(user_id=user.user_id).one()
            self.assertIsNotNone(db_session.query(FormARequirements).filter_by(user_id=user.user_id).one())
            self.assertTrue(form.submitted)
            self.assertEqual(stage != "ethics", bool(form.certificate_received))
            self.assertEqual(stage != "ethics", bool(form.submitted_to_admin))

    def test_each_student_receives_the_demo_survey(self):
        for account in STUDENT_STAGE_ACCOUNTS:
            user = db_session.query(User).filter_by(email=account["email"]).one()
            self.assertEqual(1, db_session.query(SurveyRecipient).filter_by(survey_id=self.fixture["survey_id"], student_user_id=user.user_id).count())

    def test_student_cannot_open_another_stages_form(self):
        client, _ = self.login("draft")
        response = client.get(f"/mba/projects/{self.project('approved').id}/fill-form/jbs10")
        self.assertEqual(403, response.status_code)


if __name__ == "__main__":
    unittest.main()
