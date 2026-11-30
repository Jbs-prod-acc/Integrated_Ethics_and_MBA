"""Real cookie, CSRF, and signed-SSO acceptance through the mounted WSGI app."""

import csv
from html.parser import HTMLParser
from io import StringIO
import json
import unittest

# Initialize the shared isolated engine before importing application modules.
import test_workflow_system as workflow_tests

from app import create_app
from app.ethics_production_app import get_mounted_app
from app.extensions import db
from app.models import SurveyResponse, User, db_session
from app.workflow_demo import DEFAULT_WORKFLOW_PASSWORD, seed_workflow_demo


class HiddenInputs(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.fields = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("type") == "hidden" and attrs.get("name"):
            self.fields[attrs["name"]] = attrs.get("value", "")


class IntegratedSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(workflow_tests.TestConfig)
        cls.app.config.update(WTF_CSRF_ENABLED=True, MAIL_SERVER=None)
        with cls.app.app_context():
            fixture = seed_workflow_demo(DEFAULT_WORKFLOW_PASSWORD)
            cls.survey_id = fixture["survey_id"]
        cls.ethics = get_mounted_app()
        cls.original_ethics_config = {
            key: cls.ethics.config.get(key)
            for key in ("TESTING", "WTF_CSRF_ENABLED", "SESSION_COOKIE_SECURE", "MAIL_SERVER")
        }
        cls.ethics.config.update(TESTING=True, WTF_CSRF_ENABLED=True, SESSION_COOKIE_SECURE=False, MAIL_SERVER=None)

    @classmethod
    def tearDownClass(cls):
        cls.ethics.config.update(cls.original_ethics_config)
        with cls.app.app_context():
            db.session.remove()
        db_session.remove()

    def tearDown(self):
        db_session.rollback()
        db_session.remove()

    def token(self, response, field):
        self.assertEqual(200, response.status_code, response.get_data(as_text=True)[:500])
        value = HiddenInputs(response.get_data(as_text=True)).fields.get(field)
        self.assertTrue(value, f"The rendered form must include a nonempty {field}.")
        return value

    def sign_in(self, client, email, system):
        form = client.get("/login?system=" + system)
        token = self.token(form, "_csrf_token")
        response = client.post("/login?system=" + system, data={
            "email": email,
            "password": DEFAULT_WORKFLOW_PASSWORD,
            "system": system,
            "_csrf_token": token,
        }, follow_redirects=True)
        self.assertEqual(200, response.status_code)
        self.assertNotIn("/login", response.request.path)
        self.assertNotIn(b"Invalid email or password", response.data)
        return response

    def test_real_login_signed_sso_csrf_survey_and_admin_export(self):
        # Do not hold an app/request context around these calls: Flask-Login
        # must load each identity from the browser cookie on every request.
        self.assertIn("csrf", self.ethics.extensions)
        self.assertEqual(self.app.config["SECRET_KEY"], self.ethics.config["SECRET_KEY"])
        client = self.app.test_client()
        dashboard = self.sign_in(client, "workflow.student@demo.test", "mba")
        self.assertEqual("/mba/student-dashboard", dashboard.request.path)
        self.assertIn(b"Student Dashboard", dashboard.data)

        workspace = client.get("/switch/ethics", follow_redirects=True)
        self.assertEqual(200, workspace.status_code)
        self.assertTrue(workspace.request.path.startswith("/ethics/"), workspace.request.path)
        self.assertNotIn("/login", workspace.request.path)
        self.assertTrue(any("/sso-login" in item.location for item in workspace.history if item.location))

        inbox = client.get("/ethics/surveys")
        self.assertEqual(200, inbox.status_code)
        self.assertIn(b"Workflow Acceptance Survey", inbox.data)
        survey_url = "/ethics/surveys/" + self.survey_id
        token = self.token(client.get(survey_url), "csrf_token")
        # Enabling CSRF must actually reject a missing token, then accept the
        # signed token rendered by the mounted Ethics application.
        rejected = client.post(survey_url, data={"question_0": "5"})
        self.assertEqual(400, rejected.status_code)
        response = client.post(survey_url, data={
            "csrf_token": token,
            "question_0": "5",
            "question_1": "Verified through real MBA login and signed Ethics SSO.",
        }, follow_redirects=True)
        self.assertEqual(200, response.status_code)
        self.assertIn(b"Thank you", response.data)
        self.assertIn(b"Completed", response.data)
        # A repeated authenticated submit must retain the first response.
        duplicate = client.post(survey_url, data={"csrf_token": token, "question_0": "1"}, follow_redirects=True)
        self.assertEqual(200, duplicate.status_code)
        self.assertIn(b"already completed", duplicate.data)
        student = db_session.query(User).filter_by(email="workflow.student@demo.test").one()
        stored = db_session.query(SurveyResponse).filter_by(survey_id=self.survey_id, student_user_id=student.user_id).all()
        self.assertEqual(1, len(stored))
        self.assertEqual("5", json.loads(stored[0].answers_json)["0"])
        db_session.remove()

        signed_out = client.get("/logout", follow_redirects=True)
        self.assertEqual("/login", signed_out.request.path)
        self.sign_in(client, "workflow.mainadmin@demo.test", "ethics")
        builder = client.get("/ethics/admin/survey-builder")
        self.assertEqual(200, builder.status_code)
        self.assertIn(b"Survey Builder", builder.data)
        responses_url = "/ethics/admin/surveys/" + self.survey_id + "/responses"
        results = client.get(responses_url)
        self.assertEqual(200, results.status_code)
        self.assertIn(b"Verified through real MBA login and signed Ethics SSO.", results.data)
        exported = client.get(responses_url + ".csv")
        self.assertEqual(200, exported.status_code)
        self.assertIn("attachment;", exported.headers["Content-Disposition"])
        rows = list(csv.reader(StringIO(exported.get_data(as_text=True))))
        self.assertEqual(2, len(rows))
        self.assertIn("workflow.student@demo.test", rows[1])
        self.assertIn("Verified through real MBA login and signed Ethics SSO.", rows[1])


if __name__ == "__main__":
    unittest.main()
