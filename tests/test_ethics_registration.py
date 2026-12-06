"""Standalone Ethics registration against an isolated integrated schema."""
import unittest
import test_workflow_system as workflow
from app import create_app
from app.extensions import db
from app.models import Base, engine, db_session, User, MbaUser, MbaStudentProfile, MbaProject
from app.ethics_production_app import get_mounted_app

class EthicsRegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent = create_app(workflow.TestConfig)
        with cls.parent.app_context():
            db.create_all()
            Base.metadata.create_all(engine)
        cls.ethics = get_mounted_app()
        cls.ethics.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SESSION_COOKIE_SECURE=False, MAIL_SERVER=None)

    def test_standalone_registration_and_activated_login(self):
        client = self.ethics.test_client()
        data = dict(full_name='Standalone Applicant', student_number='987654321',
                    email='standalone@verification.test', password='StrongVerify!2026',
                    confirm_password='StrongVerify!2026')
        response = client.post('/api/register', data=data)
        self.assertEqual(response.status_code, 302)
        self.assertIn('applicant-declaration', response.location)
        user = db_session.query(User).filter_by(email=data['email']).one()
        original_id, original_hash = user.user_id, user.password
        with self.parent.app_context():
            shared = MbaUser.query.filter_by(email=data['email']).one()
            self.assertFalse(shared.mba_access)
            self.assertTrue(shared.ethics_access)
            self.assertIsNone(shared.role)
            self.assertEqual(shared.ethics_role, 'student')
            self.assertEqual(MbaStudentProfile.query.count(), 0)
            self.assertEqual(MbaProject.query.count(), 0)
        # Activation remains an Ethics administrator responsibility.
        user.authenticate_student = 'true'
        user.authenticated_student = True
        db_session.commit()
        login = self.parent.test_client().post('/login', data={
            'system':'ethics', 'email':data['email'], 'password':data['password']})
        self.assertEqual(login.status_code, 302)
        self.assertIn('ethics-sso', login.location)
        from urllib.parse import urlsplit, parse_qs
        token = parse_qs(urlsplit(login.location).query)['token'][0]
        response = client.get('/sso-login', query_string={'token':token})
        self.assertEqual(response.status_code, 302)
        self.assertIn('student_choose_supervisor', response.location)
        for path in ['/student_choose_supervisor', '/data-use-consent', '/ethics_pack']:
            self.assertEqual(client.get(path).status_code, 200)
        user = db_session.query(User).filter_by(email=data['email']).one()
        self.assertEqual(user.user_id, original_id)
        self.assertEqual(user.password, original_hash)
        duplicate = client.post('/api/register', data=data)
        self.assertIn(b'Email already registered', duplicate.data)
        self.assertEqual(db_session.query(User).filter_by(email=data['email']).count(), 1)
        db_session.remove()
