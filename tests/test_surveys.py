"""Exercise survey creation, targeting, response validation and result access."""

from io import BytesIO
import json
import re
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path

from werkzeug.datastructures import MultiDict

# All integrated tests must use the same isolated engine initialized by this
# module; importing another configuration after the ORM would split the engines.
import test_workflow_system as workflow_tests

from app import create_app
from app.ethics_production_app import get_mounted_app
from app.ethics_production_app.mounted import _resolve_sqlite_db_path
from app.extensions import db
from app.models import FormA, MbaUser, Survey, SurveyRecipient, SurveyResponse, User, db_session
from app.workflow_demo import DEFAULT_WORKFLOW_PASSWORD, seed_workflow_demo


class SurveyFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent_app = create_app(workflow_tests.TestConfig)
        with cls.parent_app.app_context():
            seed_workflow_demo(DEFAULT_WORKFLOW_PASSWORD)
            cls.student_id = MbaUser.query.filter_by(email='workflow.student@demo.test').one().legacy_user_id
            cls.admin_id = MbaUser.query.filter_by(email='workflow.mainadmin@demo.test').one().legacy_user_id
            other = MbaUser(email='survey.other@demo.test', first_name='Survey', last_name='Other',
                            role='student', mba_access=True, ethics_access=True, ethics_role='student')
            other.set_password(DEFAULT_WORKFLOW_PASSWORD)
            db.session.add(other)
            db.session.commit()
            cls.other_id = other.legacy_user_id
        cls.app = get_mounted_app()
        cls.survey_globals = cls.app.view_functions['survey_builder'].__wrapped__.__globals__
        cls.runtime = SimpleNamespace(**cls.survey_globals)
        cls.previous_config = {key: cls.app.config.get(key) for key in
                               ('TESTING', 'WTF_CSRF_ENABLED', 'SESSION_COOKIE_SECURE', 'MAIL_SERVER')}
        cls.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False, MAIL_SERVER=None)

    @classmethod
    def tearDownClass(cls):
        cls.app.config.update(cls.previous_config)
        with cls.parent_app.app_context():
            db.session.remove()
        db_session.remove()

    def tearDown(self):
        db_session.rollback()
        db_session.remove()

    def client_for(self, user_id, role):
        client = self.app.test_client()
        with client.session_transaction() as session:
            session.update(id=user_id, role=role, loggedin=True)
        return client

    def make_survey(self, recipient=None):
        survey = Survey(title='Survey test ' + uuid.uuid4().hex, introduction='Test introduction',
                        questions_json=json.dumps([
                            {'text': 'Rate your experience', 'type': 'rating', 'required': True},
                            {'text': 'What could improve?', 'type': 'textarea', 'required': False},
                        ]), audience_type='selected_students', created_by_user_id=self.admin_id, is_active=True)
        db_session.add(survey)
        db_session.flush()
        survey_id = survey.survey_id
        db_session.add(SurveyRecipient(survey_id=survey_id, student_user_id=recipient or self.student_id))
        db_session.commit()
        return survey_id

    def builder_data(self, **overrides):
        data = {'title': 'Created through builder ' + uuid.uuid4().hex,
                'introduction': 'Testing survey delivery', 'audience_type': 'selected_students',
                'student_ids': self.student_id, 'question_text[]': ['Rating', 'Feedback'],
                'question_type[]': ['rating', 'textarea'], 'required_question': '0'}
        data.update(overrides)
        return MultiDict(data)

    def test_admin_creates_targeted_survey_and_student_can_submit_once(self):
        admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
        data = self.builder_data()
        with patch.dict(self.survey_globals, send_email=lambda *args: False):
            response = admin.post('/admin/survey-builder', data=data)
        self.assertEqual(302, response.status_code)
        survey = db_session.query(Survey).filter_by(title=data['title']).one()
        survey_id = survey.survey_id
        self.assertEqual([self.student_id], [item.student_user_id for item in
                         db_session.query(SurveyRecipient).filter_by(survey_id=survey_id)])
        self.assertEqual([True, False], [item['required'] for item in json.loads(survey.questions_json)])
        student = self.client_for(self.student_id, 'STUDENT')
        response = student.post('/surveys/' + survey_id,
                                data={'question_0': '5', 'question_1': 'Useful flow'}, follow_redirects=True)
        self.assertEqual(200, response.status_code)
        self.assertIn(b'Completed', response.data)
        student.post('/surveys/' + survey_id, data={'question_0': '1'})
        responses = db_session.query(SurveyResponse).filter_by(survey_id=survey_id).all()
        self.assertEqual(1, len(responses))
        self.assertEqual('5', json.loads(responses[0].answers_json)['0'])

    def test_required_and_rating_validation_reject_invalid_answers(self):
        survey_id = self.make_survey()
        student = self.client_for(self.student_id, 'STUDENT')
        for invalid, message in [('', b'all required questions'), ('6', b'between 1 and 5'),
                                 ('NaN', b'between 1 and 5')]:
            response = student.post('/surveys/' + survey_id,
                                    data={'question_0': invalid, 'question_1': 'Preserve this answer'})
            self.assertEqual(200, response.status_code)
            self.assertIn(message, response.data)
            self.assertEqual(0, db_session.query(SurveyResponse).filter_by(survey_id=survey_id).count())

    def test_student_cannot_read_or_answer_another_recipients_survey(self):
        survey_id = self.make_survey()
        other = self.client_for(self.other_id, 'STUDENT')
        self.assertEqual(404, other.get('/surveys/' + survey_id).status_code)
        self.assertEqual(404, other.post('/surveys/' + survey_id, data={'question_0': '5'}).status_code)
        self.assertNotIn(survey_id.encode(), other.get('/surveys').data)

    def test_student_cannot_manage_surveys_or_read_responses(self):
        survey_id = self.make_survey()
        student = self.client_for(self.student_id, 'STUDENT')
        for path in ['/admin/survey-builder', '/admin/surveys/' + survey_id + '/responses',
                     '/admin/surveys/' + survey_id + '/responses.csv']:
            self.assertEqual(403, student.get(path).status_code)

    def test_inactive_survey_cannot_receive_responses(self):
        survey_id = self.make_survey()
        db_session.query(Survey).filter_by(survey_id=survey_id).update({'is_active': False})
        db_session.commit()
        student = self.client_for(self.student_id, 'STUDENT')
        self.assertEqual(404, student.get('/surveys/' + survey_id).status_code)
        self.assertEqual(404, student.post('/surveys/' + survey_id, data={'question_0': '5'}).status_code)

    def test_admin_can_review_and_export_answers_with_spreadsheet_formula_protection(self):
        survey_id = self.make_survey()
        student = self.client_for(self.student_id, 'STUDENT')
        student.post('/surveys/' + survey_id, data={'question_0': '4', 'question_1': '=1+1'})
        admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
        response = admin.get('/admin/surveys/' + survey_id + '/responses')
        self.assertEqual(200, response.status_code)
        self.assertIn(b'=1+1', response.data)
        response = admin.get('/admin/surveys/' + survey_id + '/responses.csv')
        self.assertEqual(200, response.status_code)
        self.assertIn(b"'=1+1", response.data)
        self.assertIn('attachment;', response.headers['Content-Disposition'])
        self.assertIn('no-store', response.headers['Cache-Control'])

    def test_builder_rejects_unknown_question_types_and_audiences(self):
        admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
        for overrides, message in [({'question_type[]': ['html', 'textarea']}, b'supported question type'),
                                   ({'audience_type': 'everyone'}, b'valid student audience'),
                                   ({'audience_type': 'delayed_applications', 'delay_days': '-5'}, b'application delay')]:
            data = self.builder_data(**overrides)
            response = admin.post('/admin/survey-builder', data=data)
            self.assertEqual(200, response.status_code)
            self.assertIn(message, response.data)
            self.assertEqual(0, db_session.query(Survey).filter_by(title=data['title']).count())

    def test_csrf_protects_builder_and_student_submission(self):
        survey_id = self.make_survey()
        self.app.config['WTF_CSRF_ENABLED'] = True
        try:
            admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
            student = self.client_for(self.student_id, 'STUDENT')
            self.assertEqual(400, admin.post('/admin/survey-builder', data=self.builder_data()).status_code)
            self.assertEqual(400, student.post('/surveys/' + survey_id, data={'question_0': '5'}).status_code)
            self.assertEqual(0, db_session.query(SurveyResponse).filter_by(survey_id=survey_id).count())
        finally:
            self.app.config['WTF_CSRF_ENABLED'] = False

    def test_targeting_excludes_disabled_and_mba_only_users(self):
        with self.parent_app.app_context():
            other = MbaUser.query.filter_by(email='survey.other@demo.test').one()
            original_access, original_active = other.ethics_access, other.is_active
            try:
                other.ethics_access = False
                db.session.commit()
                db_session.expire_all()
                self.assertNotIn(self.other_id, [user.user_id for user in self.runtime.survey_target_students('all_students')])
                other.ethics_access = True
                other.is_active = False
                db.session.commit()
                db_session.expire_all()
                self.assertNotIn(self.other_id, [user.user_id for user in self.runtime.survey_target_students('all_students')])
            finally:
                other.ethics_access, other.is_active = original_access, original_active
                db.session.commit()

    def test_delayed_target_handles_postgres_timezone_aware_dates(self):
        student = db_session.query(User).filter_by(user_id=self.student_id).one()
        old_form = FormA(user_id=student.user_id, created_at=datetime.now(timezone.utc) - timedelta(days=45))
        query = SimpleNamespace(all=lambda: [student])
        with patch.dict(self.survey_globals, _survey_students_query=lambda: query), patch.object(self.runtime.db_session, 'query') as forms:
            forms.side_effect = lambda model: type('Rows', (), {'all': lambda unused: [old_form] if model is FormA else []})()
            recipients = self.runtime.survey_target_students('delayed_applications', 30)
        self.assertEqual([self.student_id], [recipient.user_id for recipient in recipients])

    def test_mba_only_admin_has_native_builder_and_student_is_denied(self):
        with self.parent_app.app_context():
            admin = MbaUser.query.filter_by(email='workflow.admin@demo.test').one()
            previous = admin.ethics_access
            admin.ethics_access = False
            db.session.commit()
        try:
            client = self.parent_app.test_client()
            response = client.post('/login?system=mba', data={'email': 'workflow.admin@demo.test', 'password': DEFAULT_WORKFLOW_PASSWORD, 'system': 'mba'}, follow_redirects=True)
            self.assertEqual(200, response.status_code)
            response = client.get('/mba/admin/survey-builder')
            self.assertEqual(200, response.status_code)
            self.assertIn(b'JBS MBA', response.data)
            self.assertIn(b'Section (level 1)', response.data)
            data = self.builder_data(title='MBA native builder test')
            self.parent_app.config['WTF_CSRF_ENABLED'] = True
            self.assertEqual(400, client.post('/mba/admin/survey-builder', data=data).status_code)
            data['csrf_token'] = re.search(r'name="csrf_token" value="([^"]+)"', response.get_data(as_text=True)).group(1)
            response = client.post('/mba/admin/survey-builder', data=data)
            self.assertEqual(302, response.status_code)
            self.parent_app.config['WTF_CSRF_ENABLED'] = False
            self.assertIn('/mba/admin/survey-builder', response.location)
            survey = db_session.query(Survey).filter_by(title='MBA native builder test').one()
            self.assertEqual(200, client.get('/mba/admin/surveys/' + survey.survey_id + '/responses').status_code)
            student = self.parent_app.test_client()
            student.post('/login?system=mba', data={'email': 'workflow.student@demo.test', 'password': DEFAULT_WORKFLOW_PASSWORD, 'system': 'mba'})
            self.assertEqual(403, student.get('/mba/admin/survey-builder').status_code)
            self.assertEqual(200, student.get('/mba/surveys/' + survey.survey_id).status_code)
        finally:
            self.parent_app.config['WTF_CSRF_ENABLED'] = False
            with self.parent_app.app_context():
                admin = MbaUser.query.filter_by(email='workflow.admin@demo.test').one()
                admin.ethics_access = previous
                db.session.commit()

    def test_grouped_choice_survey_round_trip_and_tamper_rejection(self):
        admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
        data = self.builder_data(**{'question_type[]': ['checkbox', 'number'],
                                   'question_options[]': ['Support\nTeaching\nResources', ''],
                                   'section[]': ['Learning', 'Learning'], 'subsection[]': ['Support', 'Outcomes']})
        response = admin.post('/admin/survey-builder', data=data)
        self.assertEqual(302, response.status_code)
        survey = db_session.query(Survey).filter_by(title=data['title']).one()
        survey_id = survey.survey_id
        question = json.loads(survey.questions_json)[0]
        self.assertEqual('Learning', question['section'])
        self.assertEqual(['Support', 'Teaching', 'Resources'], question['options'])
        student = self.client_for(self.student_id, 'STUDENT')
        rejected = student.post('/surveys/' + survey_id, data={'question_0': ['Not an option']})
        self.assertIn(b'options provided', rejected.data)
        self.assertEqual(0, db_session.query(SurveyResponse).filter_by(survey_id=survey_id).count())
        response = student.post('/surveys/' + survey_id, data={'question_0': ['Support', 'Teaching'], 'question_1': '12.5'})
        self.assertEqual(302, response.status_code)
        stored = db_session.query(SurveyResponse).filter_by(survey_id=survey_id).one()
        self.assertEqual(['Support', 'Teaching'], json.loads(stored.answers_json)['0'])
        exported = admin.get('/admin/surveys/' + survey_id + '/responses.csv')
        self.assertIn(b'Support; Teaching', exported.data)

    def test_extended_answer_types_render_validate_and_export(self):
        admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
        samples = {'text': 'Feedback', 'textarea': 'Long feedback', 'rating': '5',
                   'radio': 'First', 'checkbox': ['First', 'Second'], 'select': 'Second',
                   'yes_no': 'Yes', 'likert': '4', 'likert7': '7', 'rating10': '10', 'nps': '0',
                   'number': '12.5', 'date': '2026-11-30', 'email': 'person@example.com',
                   'time': '13:45', 'url': 'https://example.com', 'phone': '+27 71 123 4567',
                   'slider': '75', 'consent': 'Acknowledged', 'ranking': ['Second', 'First']}
        for kind, answer in samples.items():
            with self.subTest(kind=kind):
                data = self.builder_data(**{'question_text[]': ['Your answer'], 'question_type[]': [kind],
                                           'question_options[]': ['First\nSecond'], 'section[]': ['Experience'],
                                           'subsection[]': ['Support']})
                response = admin.post('/admin/survey-builder', data=data)
                self.assertEqual(302, response.status_code)
                survey = db_session.query(Survey).filter_by(title=data['title']).one()
                student = self.client_for(self.student_id, 'STUDENT')
                page = student.get('/surveys/' + survey.survey_id)
                self.assertEqual(200, page.status_code)
                self.assertIn(b'Experience', page.data)
                self.assertEqual(302, student.post('/surveys/' + survey.survey_id, data={'question_0': answer}).status_code)
                self.assertEqual(200, admin.get('/admin/surveys/' + survey.survey_id + '/responses.csv').status_code)
        from app.survey_questions import validate_answer
        for kind, bad in [('number', 'NaN'), ('date', '2026-02-31'), ('email', 'invalid'),
                          ('time', '25:00'), ('url', 'http://['), ('phone', 'abcdef'), ('slider', '101'),
                          ('consent', 'No'), ('yes_no', 'Maybe'), ('likert7', '8'), ('nps', '11'), ('likert', '6')]:
            self.assertTrue(validate_answer({'type': kind, 'required': True}, bad), kind)

    def test_actual_answer_type_dropdown_matches_full_registry_in_both_workspaces(self):
        from app.survey_questions import ANSWER_TYPES
        ethics = self.client_for(self.admin_id, 'SUPER_ADMIN')
        mba = self.parent_app.test_client()
        mba.post('/login?system=mba', data={'email': 'workflow.admin@demo.test', 'password': DEFAULT_WORKFLOW_PASSWORD, 'system': 'mba'})
        self.assertEqual(23, len(ANSWER_TYPES))
        for client, path in [(ethics, '/admin/survey-builder'), (mba, '/mba/admin/survey-builder')]:
            page = client.get(path)
            self.assertEqual(200, page.status_code)
            selector = re.search(r'<select[^>]*name="question_type\[\]"[^>]*>(.*?)</select>', page.get_data(as_text=True), re.S)
            self.assertIsNotNone(selector, path)
            values = re.findall(r'<option value="([^"]+)"', selector.group(1))
            self.assertEqual(set(ANSWER_TYPES), set(values), path)
            self.assertEqual(len(ANSWER_TYPES), len(values), path)

    def test_grid_questions_validate_each_row_and_export(self):
        admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
        for kind in ('matrix', 'matrix_multi'):
            with self.subTest(kind=kind):
                data = self.builder_data(**{'question_text[]': ['Your experience'], 'question_type[]': [kind],
                                           'question_options[]': ['First\nSecond'], 'question_rows[]': ['Teaching\nSupport']})
                self.assertEqual(302, admin.post('/admin/survey-builder', data=data).status_code)
                survey = db_session.query(Survey).filter_by(title=data['title']).one()
                student = self.client_for(self.student_id, 'STUDENT')
                page = student.get('/surveys/' + survey.survey_id)
                self.assertEqual(200, page.status_code)
                self.assertIn(b'question_0_row_1', page.data)
                invalid = student.post('/surveys/' + survey.survey_id, data={'question_0_row_0': 'First'})
                self.assertIn(b'every row', invalid.data)
                tampered = student.post('/surveys/' + survey.survey_id, data={'question_0_row_0': 'Forged', 'question_0_row_1': 'Second'})
                self.assertIn(b'options provided', tampered.data)
                posted = {'question_0_row_0': ['First', 'Second'] if kind == 'matrix_multi' else 'First', 'question_0_row_1': 'Second'}
                self.assertEqual(302, student.post('/surveys/' + survey.survey_id, data=posted).status_code)
                exported = admin.get('/admin/surveys/' + survey.survey_id + '/responses.csv')
                self.assertIn(b'Teaching: First', exported.data)
                self.assertIn(b'Support: Second', exported.data)
        from app.survey_questions import validate_answer
        self.assertTrue(validate_answer({'type': 'ranking', 'required': True, 'options': ['First', 'Second']}, ['First', 'First']))

    def test_file_upload_and_admin_only_download_in_both_workspaces(self):
        from app.workflow_demo import STUB_PDF
        admin = self.client_for(self.admin_id, 'SUPER_ADMIN')
        data = self.builder_data(**{'question_text[]': ['Supporting document'], 'question_type[]': ['file']})
        self.assertEqual(302, admin.post('/admin/survey-builder', data=data).status_code)
        survey = db_session.query(Survey).filter_by(title=data['title']).one()
        student = self.client_for(self.student_id, 'STUDENT')
        rejected = student.post('/surveys/' + survey.survey_id, data={'question_0': (BytesIO(b'not a pdf'), 'unsafe.pdf')})
        self.assertIn(b'unsupported', rejected.data)
        self.assertEqual(0, db_session.query(SurveyResponse).filter_by(survey_id=survey.survey_id).count())
        self.assertEqual(302, student.post('/surveys/' + survey.survey_id, data={'question_0': (BytesIO(STUB_PDF), 'evidence.pdf')}).status_code)
        stored = db_session.query(SurveyResponse).filter_by(survey_id=survey.survey_id).one()
        path = '/admin/surveys/' + survey.survey_id + '/responses/' + stored.response_id + '/files/0'
        download = admin.get(path)
        self.assertEqual(200, download.status_code)
        self.assertEqual(STUB_PDF, download.data)
        self.assertIn('attachment;', download.headers['Content-Disposition'])
        self.assertEqual(403, student.get(path).status_code)
        self.assertEqual(404, admin.get(path.replace(survey.survey_id, 'not-the-survey')).status_code)
        self.assertIn(b'Download attachment', admin.get('/admin/surveys/' + survey.survey_id + '/responses').data)
        mba = self.parent_app.test_client()
        mba.post('/login?system=mba', data={'email': 'workflow.admin@demo.test', 'password': DEFAULT_WORKFLOW_PASSWORD, 'system': 'mba'})
        self.assertEqual(STUB_PDF, mba.get('/mba' + path).data)
        csv = admin.get('/admin/surveys/' + survey.survey_id + '/responses.csv')
        self.assertIn(b'evidence.pdf', csv.data)
        self.assertNotIn(b'JVBER', csv.data)

    def test_mounted_sqlite_database_path_preserves_hash_characters(self):
        database_path = Path('C:/workspace/#!sandbox.test/demo.db')
        with patch.dict(os.environ, ETHICS_DATABASE_URL='sqlite:///' + database_path.as_posix()):
            self.assertEqual(database_path, _resolve_sqlite_db_path(Path('unused.db')))


if __name__ == '__main__':
    unittest.main()
