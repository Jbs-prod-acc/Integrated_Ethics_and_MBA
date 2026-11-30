import atexit
import os
import tempfile
import unittest
import uuid
from pathlib import Path


TEST_DB_PATH = Path(tempfile.gettempdir()) / f"mba_ethics_workflow_{uuid.uuid4().hex}.db"
TEST_DB_URI = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["DATABASE_URL"] = TEST_DB_URI
os.environ["ETHICS_DATABASE_URL"] = TEST_DB_URI
os.environ["SECRET_KEY"] = "unit-test-secret-not-production"
os.environ["SESSION_COOKIE_SECURE"] = "false"
os.environ["ETHICS_NUMERIC_THREADS"] = "1"


@atexit.register
def _remove_test_database():
    try:
        TEST_DB_PATH.unlink(missing_ok=True)
    except PermissionError:
        pass


from sqlalchemy.exc import IntegrityError  # noqa: E402

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    MbaProject,
    MbaProjectDocument,
    MbaRole,
    MbaSecurityEvent,
    MbaUser,
    ProjectStatus,
    Survey,
    SurveyRecipient,
    SurveyResponse,
    User,
    db_session,
    engine,
)
from app.mba.route_support import (  # noqa: E402
    hdc_can_access_document,
    hdc_submission_email_messages,
    required_hdc_results_documents_missing,
)
from app.workflow_demo import DEFAULT_WORKFLOW_PASSWORD, WORKFLOW_ACCOUNTS, seed_workflow_demo  # noqa: E402


class TestConfig:
    TESTING = True
    SECRET_KEY = "unit-test-secret-not-production"
    SQLALCHEMY_DATABASE_URI = TEST_DB_URI
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    MAIL_SERVER = None
    MICROSOFT_CLIENT_ID = None
    MICROSOFT_CLIENT_SECRET = None
    MICROSOFT_TENANT_ID = "common"
    MICROSOFT_REDIRECT_URI = None
    PUBLIC_BASE_URL = "http://localhost"
    PREFERRED_URL_SCHEME = "http"
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    MAX_FILE_LENGTH = 8 * 1024 * 1024
    MBA_DATA_ENCRYPTION_KEY = None


class WorkflowSystemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(TestConfig)
        with cls.app.app_context():
            cls.seed_result = seed_workflow_demo(DEFAULT_WORKFLOW_PASSWORD)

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

    def final_project(self):
        return db.session.get(MbaProject, self.seed_result["final_project_id"])

    def test_all_documented_stakeholders_are_injectable(self):
        for account in WORKFLOW_ACCOUNTS:
            user = MbaUser.query.filter(db.func.lower(MbaUser.email) == account["email"]).first()
            self.assertIsNotNone(user, account["email"])
            self.assertTrue(user.check_password(DEFAULT_WORKFLOW_PASSWORD))

    def test_seed_is_idempotent(self):
        before = {
            "users": MbaUser.query.count(),
            "projects": MbaProject.query.count(),
            "documents": MbaProjectDocument.query.count(),
            "surveys": db_session.query(Survey).count(),
            "recipients": db_session.query(SurveyRecipient).count(),
        }
        second = seed_workflow_demo(DEFAULT_WORKFLOW_PASSWORD)
        after = {
            "users": MbaUser.query.count(),
            "projects": MbaProject.query.count(),
            "documents": MbaProjectDocument.query.count(),
            "surveys": db_session.query(Survey).count(),
            "recipients": db_session.query(SurveyRecipient).count(),
        }
        self.assertEqual(before, after)
        self.assertEqual(self.seed_result["final_project_id"], second["final_project_id"])
        self.assertEqual(self.seed_result["survey_id"], second["survey_id"])

    def test_hdc_final_pack_requires_ethics_evidence(self):
        project = self.final_project()
        certificate = next(doc for doc in project.documents if doc.doc_type == "ethics_certificate")
        self.assertNotIn("ethics_certificate", required_hdc_results_documents_missing(project))
        certificate.doc_type = "temporarily_hidden_certificate"
        db.session.flush()
        self.assertIn("ethics_certificate", required_hdc_results_documents_missing(project))

    def test_hdc_can_view_ethics_certificate(self):
        project = self.final_project()
        self.assertEqual(ProjectStatus.RESULTS_SUBMITTED_TO_HDC.value, project.project_status)
        self.assertTrue(hdc_can_access_document(project, "ethics_certificate"))
        self.assertTrue(hdc_can_access_document(project, "ethics_exemption_form"))

    def test_hdc_submission_email_targets_hdc_stakeholder(self):
        with self.app.test_request_context("/"):
            messages = hdc_submission_email_messages(self.final_project(), "results")
        self.assertEqual(["workflow.hdc@demo.test"], [item["recipient"] for item in messages])
        self.assertIn("final assessment results pack", messages[0]["body"])

    def test_maintenance_role_is_restricted_to_monitor(self):
        client = self.app.test_client()
        response = client.post(
            "/login?system=mba",
            data={"email": "workflow.maintenance@demo.test", "password": DEFAULT_WORKFLOW_PASSWORD, "system": "mba"},
            follow_redirects=True,
        )
        self.assertEqual(200, response.status_code)
        self.assertIn(b"Security Maintenance", response.data)
        admin_response = client.get("/mba/admin-dashboard")
        self.assertEqual(302, admin_response.status_code)
        self.assertIn("/mba/maintenance/security", admin_response.headers["Location"])

    def test_mba_only_user_cannot_log_into_ethics(self):
        client = self.app.test_client()
        response = client.post(
            "/login?system=ethics",
            data={"email": "workflow.examiner1@demo.test", "password": DEFAULT_WORKFLOW_PASSWORD, "system": "ethics"},
        )
        self.assertEqual(200, response.status_code)
        self.assertIn(b"does not have Ethics access", response.data)

    def test_failed_login_is_audited(self):
        before = MbaSecurityEvent.query.filter_by(event_type="login_failed").count()
        client = self.app.test_client()
        client.post(
            "/login?system=mba",
            data={"email": "workflow.student@demo.test", "password": "incorrect", "system": "mba"},
        )
        after = MbaSecurityEvent.query.filter_by(event_type="login_failed").count()
        self.assertEqual(before + 1, after)

    def test_duplicate_survey_response_is_rejected_by_unique_constraint(self):
        survey_id = self.seed_result["survey_id"]
        student = db_session.query(User).filter_by(email="workflow.student@demo.test").first()
        first = SurveyResponse(survey_id=survey_id, student_user_id=student.user_id, answers_json='{"0":"5"}')
        db_session.add(first)
        db_session.commit()
        db_session.add(SurveyResponse(survey_id=survey_id, student_user_id=student.user_id, answers_json='{"0":"4"}'))
        with self.assertRaises(IntegrityError):
            db_session.commit()
        db_session.rollback()
        self.assertEqual(
            1,
            db_session.query(SurveyResponse).filter_by(survey_id=survey_id, student_user_id=student.user_id).count(),
        )

    def test_maintenance_role_value_is_not_admin(self):
        user = MbaUser.query.filter_by(email="workflow.maintenance@demo.test").first()
        self.assertEqual(MbaRole.MAINTENANCE.value, user.role)
        self.assertFalse(user.is_admin_role())


if __name__ == "__main__":
    unittest.main()
