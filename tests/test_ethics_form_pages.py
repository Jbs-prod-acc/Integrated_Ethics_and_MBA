"""Load each Ethics form section with a saved draft."""
import unittest
import test_workflow_system as workflow
from app import create_app
from app.extensions import db
from app.models import Base, engine, db_session, MbaUser, FormB, FormC, FormARequirements
from app.ethics_production_app import get_mounted_app

class EthicsFormPagesTests(unittest.TestCase):
    def test_form_b_and_c_sections_render_with_drafts(self):
        parent = create_app(workflow.TestConfig)
        with parent.app_context():
            db.create_all()
            Base.metadata.create_all(engine)
        ethics = get_mounted_app()
        ethics.config.update(TESTING=True, WTF_CSRF_ENABLED=False, MAIL_SERVER=None)
        for kind, model, sections in [('b', FormB, 3), ('c', FormC, 4)]:
            with parent.app_context():
                user = MbaUser(email=f'form{kind}@verification.test', first_name='Form', last_name=kind, ethics_access=True, ethics_role='student')
                user.set_password('VerificationOnly!2026')
                db.session.add(user)
                db.session.commit()
                user_id = user.legacy_user_id
            requirements = FormARequirements(user_id=user_id, form_type=kind.upper())
            db_session.add(requirements)
            db_session.flush()
            values = dict(user_id=user_id)
            if hasattr(model, "attachment_id"):
                values["attachment_id"] = requirements.id
            # Supply the normal applicant fields required by each draft schema.
            for column in model.__table__.columns:
                if not column.nullable and column.default is None and column.server_default is None and not column.primary_key:
                    values.setdefault(column.key, 'Draft test value')
            draft = model(**values)
            db_session.add(draft)
            db_session.commit()
            client = ethics.test_client()
            with client.session_transaction() as session:
                session.update(id=user_id, role='STUDENT')
            for section in range(1, sections + 1):
                with self.subTest(form=kind, section=section):
                    response = client.get(f'/form_{kind}_sec{section}')
                    self.assertEqual(response.status_code, 200)
            response = client.get('/form_d_answers')
            self.assertEqual(response.status_code, 302)
            self.assertIn('student-dashboard', response.location)
            db_session.remove()
