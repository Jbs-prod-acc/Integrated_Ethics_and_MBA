import unittest
import test_workflow_system as workflow
from app import create_app
from app.extensions import db
from app.models import Base, engine, db_session, MbaUser, FormA, FormARequirements
from app.ethics_production_app import get_mounted_app

class SectionFourTests(unittest.TestCase):
    def test_load_save_and_reload_public_data_description(self):
        parent = create_app(workflow.TestConfig)
        with parent.app_context():
            db.create_all()
            Base.metadata.create_all(engine)
            user = MbaUser(email='section4@verification.test', first_name='Section', last_name='Four', ethics_access=True, ethics_role='student')
            user.set_password('VerificationOnly!2026')
            db.session.add(user)
            db.session.commit()
            user_id = user.legacy_user_id
        requirements = FormARequirements(user_id=user_id, form_type="A")
        db_session.add(requirements)
        db_session.flush()
        form = FormA(user_id=user_id, attachment_id=requirements.id, public_data_description='Stats SA census', applicant_name='Section Four', student_number='123456789', institution='UJ', department='Research', degree='PhD', study_title='Public data study', mobile='0710000000', email='section4@verification.test', supervisor='Test Supervisor', supervisor_email='supervisor@verification.test')
        db_session.add(form)
        db_session.commit()
        ethics = get_mounted_app()
        ethics.config.update(TESTING=True, WTF_CSRF_ENABLED=False, MAIL_SERVER=None)
        client = ethics.test_client()
        with client.session_transaction() as session:
            session.update(id=user_id, role='STUDENT')
        response = client.get('/form_a_sec4')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Stats SA census', response.data)
        response = client.post('/form_a_sec4', data={
            'sample_size[]':'20', 'secondary_data':'Yes', 'data_type':'public',
            'public_data_description':'Updated public research archive', 'quantitative':'Yes'})
        self.assertEqual(response.status_code, 302)
        self.assertIn('form_a_sec5', response.location)
        db_session.expire_all()
        saved = db_session.query(FormA).filter_by(user_id=user_id).one()
        self.assertEqual(saved.public_data_description, 'Updated public research archive')
        self.assertEqual(saved.sampling_size, '20')
        response = client.get('/form_a_sec4')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Updated public research archive', response.data)
        for section in range(1, 7):
            with self.subTest(section=section):
                response = client.get(f'/form_a_sec{section}')
                self.assertEqual(response.status_code, 200)
        db_session.remove()
