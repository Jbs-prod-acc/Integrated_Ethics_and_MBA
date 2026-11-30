import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

import test_workflow_system as support

from flask import Flask, abort, g
from app import create_app
from app.error_pages import register_error_pages
from app.ethics_production_app import get_mounted_app
from app.extensions import db
from app.models import LoginLog, MbaReminderState, MbaUser, db_session
from app.workflow_demo import seed_workflow_demo, DEFAULT_WORKFLOW_PASSWORD
from app import mail
from app.login_activity import login_activity_rows, send_weekly_login_reminders


class FriendlyErrorTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(TESTING=True, PROPAGATE_EXCEPTIONS=False)
        register_error_pages(self.app)
        @self.app.route('/error/<int:code>')
        def error(code):
            abort(code)
        @self.app.route('/crash')
        def crash():
            raise RuntimeError('SECRET_DATABASE_DETAIL')
        @self.app.route('/raw')
        def raw():
            return 'SECRET_DATABASE_DETAIL', 503
        @self.app.route('/json-error')
        def json_error():
            return {'error': 'SECRET_DATABASE_DETAIL'}, 500

    def test_common_status_pages_keep_codes_and_recovery_links(self):
        client = self.app.test_client()
        for code in (400, 401, 403, 404, 405, 413, 422, 429, 500, 502, 503, 504):
            with self.subTest(code=code):
                response = client.get('/error/' + str(code))
                self.assertEqual(code, response.status_code)
                self.assertIn(b'JBS MBA', response.data)
                self.assertIn(b'href="/login"', response.data)
                self.assertIn('no-store', response.headers['Cache-Control'])
                if code in (429, 503):
                    self.assertEqual('60', response.headers['Retry-After'])

    def test_unhandled_and_explicit_errors_do_not_expose_internal_details(self):
        for path, code in [('/crash', 500), ('/raw', 503), ('/missing', 404)]:
            response = self.app.test_client().get(path)
            self.assertEqual(code, response.status_code)
            self.assertNotIn(b'SECRET_DATABASE_DETAIL', response.data)
            self.assertIn('X-Request-Reference', response.headers)

    def test_api_errors_are_json_and_method_headers_are_preserved(self):
        response = self.app.test_client().get('/api/missing')
        self.assertEqual(404, response.status_code)
        self.assertEqual(404, response.json['status'])
        response = self.app.test_client().post('/error/405')
        self.assertEqual(405, response.status_code)
        self.assertIn('GET', response.headers['Allow'])
        response = self.app.test_client().get('/json-error')
        self.assertEqual(500, response.status_code)
        self.assertTrue(response.is_json)
        self.assertNotIn(b'SECRET_DATABASE_DETAIL', response.data)


class LoginReminderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(support.TestConfig)
        with cls.app.app_context():
            seed_workflow_demo(DEFAULT_WORKFLOW_PASSWORD)
        cls.ethics = get_mounted_app()
        cls.ethics_config = {key: cls.ethics.config.get(key) for key in ('TESTING', 'WTF_CSRF_ENABLED', 'MAIL_SERVER')}
        cls.ethics.config.update(TESTING=True, WTF_CSRF_ENABLED=False, MAIL_SERVER=None)

    @classmethod
    def tearDownClass(cls):
        cls.ethics.config.update(cls.ethics_config)

    def setUp(self):
        self.context = self.app.app_context()
        self.context.push()
        self.user = MbaUser.query.filter_by(email='workflow.student@demo.test').one()
        MbaReminderState.query.filter(MbaReminderState.reminder_key.like('login-weekly:%')).delete(synchronize_session=False)
        db.session.commit()
        self.old_config = {key: self.app.config.get(key) for key in ('MAIL_SERVER','MAIL_DEFAULT_SENDER','PUBLIC_BASE_URL')}
        self.app.config.update(MAIL_SERVER=None, MAIL_DEFAULT_SENDER='jbs@example.invalid', PUBLIC_BASE_URL='https://portal.example.invalid')
        self.now = datetime(2026, 11, 30, 9, tzinfo=timezone.utc)
        self.row = {'id': self.user.id, 'email': 'recipient@example.invalid', 'name': 'Test recipient', 'last_login': None, 'elapsed': 'Never signed in', 'days': None}

    def tearDown(self):
        self.app.config.update(self.old_config)
        db.session.rollback(); db.session.remove(); db_session.rollback(); db_session.remove()
        self.context.pop()

    def test_missing_smtp_skips_without_trying_network(self):
        with patch('app.mail._open_smtp_server') as smtp:
            self.assertFalse(mail.send_email('recipient@example.invalid', 'Test', 'Body'))
            smtp.assert_not_called()

    def test_legacy_reset_with_missing_mail_returns_generic_success(self):
        client = self.ethics.test_client()
        with patch.dict(self.ethics.config, {'MAIL_SERVER': None}):
            known = client.post('/api/forgot-password', json={'email': self.user.email})
            unknown = client.post('/api/forgot-password', json={'email': 'absent@example.invalid'})
        self.assertEqual(200, known.status_code)
        self.assertEqual(known.json, unknown.json)

    def test_legacy_email_worker_failures_are_nonfatal(self):
        sender = self.ethics.view_functions['forgot_password'].__globals__['send_email']
        values = sender.__globals__
        worker = MagicMock()
        with patch.dict(self.ethics.config, {'MAIL_SERVER': None}), patch.dict(values, {'Thread': worker}):
            self.assertFalse(sender(self.ethics, values['mail'], 'Body', ['recipient@example.invalid']))
            worker.assert_not_called()
        with patch.dict(self.ethics.config, {'MAIL_SERVER': 'smtp.example.invalid'}), patch.dict(values, {'Thread': worker}):
            worker.return_value.start.side_effect = RuntimeError('simulated unavailable thread')
            self.assertFalse(sender(self.ethics, values['mail'], 'Body', ['recipient@example.invalid']))

    def test_smtp_connection_and_message_errors_are_nonfatal(self):
        self.app.config['MAIL_SERVER'] = 'smtp.example.invalid'
        with patch('app.mail._open_smtp_server', side_effect=mail.MailDeliveryError('simulated SMTP rejection')) as smtp:
            self.assertFalse(mail.send_email('recipient@example.invalid', 'Test', 'Body'))
            smtp.assert_called_once()
        with patch('app.mail.build_email_message', side_effect=ValueError('simulated invalid message')):
            self.assertFalse(mail.send_email('recipient@example.invalid', 'Test', 'Body'))

    def test_failed_weekly_email_does_not_claim_delivery_and_can_retry(self):
        self.app.config['MAIL_SERVER'] = 'smtp.example.invalid'
        with patch('app.login_activity.login_activity_rows', return_value=[self.row]), patch('app.login_activity.send_email', return_value=False):
            result = send_weekly_login_reminders(dry_run=False, now=self.now)
            self.assertEqual(1, len(result['failed']))
            self.assertEqual(0, MbaReminderState.query.filter(MbaReminderState.reminder_key.like('login-weekly:%')).count())

    def test_weekly_never_logged_in_email_deduplicates_and_next_week_sends(self):
        self.app.config['MAIL_SERVER'] = 'smtp.example.invalid'
        with patch('app.login_activity.login_activity_rows', return_value=[self.row]), patch('app.login_activity.send_email', return_value=True) as send:
            self.assertEqual(1, len(send_weekly_login_reminders(dry_run=False, now=self.now)['sent']))
            self.assertIn('never signed in', send.call_args.args[2])
            self.assertEqual(1, len(send_weekly_login_reminders(dry_run=False, now=self.now)['already_processed']))
            self.assertEqual(1, send.call_count)
            self.assertEqual(1, len(send_weekly_login_reminders(dry_run=False, now=self.now + timedelta(days=7))['sent']))

    def test_last_login_date_elapsed_and_preview(self):
        self.row.update(last_login=self.now - timedelta(days=12), elapsed='12 day(s) ago', days=12)
        self.app.config['MAIL_SERVER'] = 'smtp.example.invalid'
        with patch('app.login_activity.login_activity_rows', return_value=[self.row]), patch('app.login_activity.send_email', return_value=True) as send:
            preview = send_weekly_login_reminders(now=self.now)
            self.assertEqual(1, len(preview['preview']))
            send.assert_not_called()
            send_weekly_login_reminders(dry_run=False, now=self.now)
            self.assertIn('12 day(s) ago', send.call_args.args[2])
            self.assertIn('/login', send.call_args.args[2])

    def test_successful_mba_login_updates_shared_history(self):
        before = db_session.query(LoginLog).filter_by(user_id=self.user.legacy_user_id).count()
        client = self.app.test_client()
        response = client.post('/login?system=mba', data={'email': self.user.email, 'password': DEFAULT_WORKFLOW_PASSWORD, 'system':'mba'})
        self.assertEqual(302, response.status_code)
        self.assertEqual(before + 1, db_session.query(LoginLog).filter_by(user_id=self.user.legacy_user_id).count())
        row = next(row for row in login_activity_rows() if row['id'] == self.user.id)
        self.assertIsNotNone(row['last_login'])

    def test_admin_activity_page_and_mounted_404_render(self):
        g.pop('_login_user', None)
        client = self.app.test_client()
        client.post('/login?system=mba', data={'email':'workflow.admin@demo.test', 'password':DEFAULT_WORKFLOW_PASSWORD, 'system':'mba'})
        self.assertEqual(200, client.get('/mba/admin/login-activity').status_code)
        for path in ('/not-present', '/ethics/not-present'):
            response = client.get(path)
            self.assertEqual(404, response.status_code)
            self.assertIn(b'Support reference', response.data)

    def test_favicons_and_background_assets_are_available(self):
        client = self.app.test_client()
        for path in ('/favicon.ico', '/ethics/favicon.ico'):
            response = client.get(path)
            self.assertEqual(200, response.status_code, path)
            self.assertEqual('image/png', response.mimetype)
            self.assertTrue(response.data.startswith(b'\x89PNG'))
        for path in ('/static/css/review.css', '/ethics/static/css/review.css'):
            response = client.get(path)
            self.assertEqual(200, response.status_code, path)
            self.assertNotIn(b'dash.jpeg', response.data)


if __name__ == '__main__':
    unittest.main()
