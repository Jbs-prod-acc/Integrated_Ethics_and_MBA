"""Verify role navigation, BI rights and workbook downloads in local Ethics."""

import contextlib
import io
import unittest

import test_workflow_system as workflow_tests

from app import create_app
from app.ethics_production_app import get_mounted_app
from app.extensions import db
from app.models import FormB, User, db_session
from app.workflow_demo import DEFAULT_WORKFLOW_PASSWORD, seed_workflow_demo


class EthicsRouteSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent_app = create_app(workflow_tests.TestConfig)
        with cls.parent_app.app_context():
            seed_workflow_demo(DEFAULT_WORKFLOW_PASSWORD)
        cls.app = get_mounted_app()
        cls.previous_config = {key: cls.app.config.get(key) for key in
                               ('TESTING', 'WTF_CSRF_ENABLED', 'SESSION_COOKIE_SECURE', 'MAIL_SERVER')}
        cls.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False, MAIL_SERVER=None)
        cls.people = {user.email: {'id': user.user_id, 'role': user.role.value}
                      for user in db_session.query(User)}
        student_id = cls.people['student.approved@demo.test']['id']
        cls.form_id = db_session.query(FormB).filter_by(user_id=student_id).one().form_id
        cls.runtime = cls.app.view_functions['power_bi_and_reporting'].__wrapped__.__globals__
        # Normally initialized by the first request; the direct helper test
        # deliberately exercises the same schema setup without making one.
        cls.runtime['ensure_bi_configuration_rights_table'](db_session)
        db_session.remove()

    @classmethod
    def tearDownClass(cls):
        cls.app.config.update(cls.previous_config)
        with cls.parent_app.app_context():
            db.session.remove()
        db_session.remove()

    def tearDown(self):
        db_session.rollback()
        db_session.remove()

    def client_for(self, email):
        client = self.app.test_client()
        person = self.people[email]
        with client.session_transaction() as session:
            session.update(id=person['id'], role=person['role'], loggedin=True, name=email)
            # The legacy supervisor dashboard uses this flag, set by real SSO.
            if person['role'] == 'SUPERVISOR':
                session['supervisor_role'] = 'SUPERVISOR'
        return client

    def test_role_navigation_renders(self):
        routes = [
            ('student.approved@demo.test', '/student-dashboard'),
            ('student.approved@demo.test', '/dashboard'),
            ('student.approved@demo.test', '/ethics_pack'),
            ('student.approved@demo.test', '/student_form_pdf/' + self.form_id + '/B'),
            ('student.approved@demo.test', '/view_certificate/' + self.form_id),
            ('workflow.supervisor@demo.test', '/supervisor_dashboard'),
            ('workflow.reviewer@demo.test', '/review_dashboard'),
            ('workflow.hdc@demo.test', '/rec_dashboard'),
            ('workflow.admin@demo.test', '/chair_landing'),
            ('workflow.admin@demo.test', '/admin_status_monitor'),
            ('workflow.admin@demo.test', '/all_users'),
            ('workflow.mainadmin@demo.test', '/power/bi/and/reporting?bi_rights_per_page=100'),
        ]
        for email, path in routes:
            with self.subTest(email=email, path=path):
                response = self.client_for(email).get(path)
                self.assertEqual(200, response.status_code)
                self.assertIn('text/html', response.content_type)
                if '/power/bi/' in path:
                    self.assertIn(b'workflow.supervisor@demo.test', response.data)

    def test_rec_form_b_month_filter_is_sqlite_compatible(self):
        response = self.client_for('workflow.hdc@demo.test').get(
            '/ethics_reviewer_committee_form_b'
            '?year=2026&month=2026-11&filter_applied=false'
        )

        self.assertEqual(200, response.status_code)
        self.assertIn(b'Form B', response.data)

    def test_excel_exports_are_valid_workbooks(self):
        from openpyxl import load_workbook

        client = self.client_for('workflow.admin@demo.test')
        for path, expected_sheets in [
            ('/export_forms_csv', ['Forms Export']),
            ('/export_agenda_csv', ['Agenda Export']),
            ('/export_reviewer_assignments_csv', ['Reviewer Summary', 'Assignments']),
        ]:
            with self.subTest(path=path):
                captured = io.StringIO()
                with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
                    response = client.get(path)
                self.assertEqual(200, response.status_code, captured.getvalue()[-1000:])
                self.assertIn('spreadsheetml.sheet', response.content_type)
                workbook = load_workbook(io.BytesIO(response.data), read_only=True)
                try:
                    self.assertEqual(expected_sheets, workbook.sheetnames)
                finally:
                    workbook.close()

    def test_bi_rights_can_be_saved_and_read_on_sqlite(self):
        reviewer_id = self.people['workflow.reviewer@demo.test']['id']
        result = self.runtime['save_bi_configuration_and_view_rights'](
            db_session, users=[{'user_id': reviewer_id, 'has_bi_config_rights': 'Yes',
                                'has_bi_view_rights': 'Yes'}], updated_by='smoke-test')
        self.assertTrue(result['success'], result)
        records = self.runtime['attach_bi_access_rights_to_records'](
            db_session, [{'bi_view_name': 'Forms'}], reviewer_id)
        self.assertTrue(records[0]['has_bi_config_rights'])
        self.assertTrue(records[0]['has_bi_view_rights'])


if __name__ == '__main__':
    unittest.main()
