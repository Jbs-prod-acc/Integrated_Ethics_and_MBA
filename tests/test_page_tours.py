import unittest
from flask import Flask, session, make_response
from flask_login import LoginManager, UserMixin
from app.page_tours import register_page_tours


class TourUser(UserMixin):
    system_name = 'mba'

    def __init__(self, identity, role):
        self.id, self.role = identity, role


class PageTourTests(unittest.TestCase):
    def make_app(self, legacy=False):
        app = Flask(__name__)
        app.secret_key = 'test-only-tour-key'
        app.config['TESTING'] = True
        if not legacy:
            manager = LoginManager(app)

            @manager.user_loader
            def load(identity):
                return TourUser(identity, session.get('test_role', 'student'))

        @app.get('/page')
        def page():
            return '<html><body><main><h1>My dashboard</h1><h2>My projects</h2></main></body></html>'

        @app.get('/api/data')
        def data():
            return {'ok': True}

        @app.get('/download')
        def download():
            response = make_response('<html><body>Export</body></html>')
            response.headers['Content-Disposition'] = 'attachment; filename=export.html'
            return response

        register_page_tours(app, legacy=legacy)
        return app

    def sign_in(self, client, identity, role, legacy=False):
        with client.session_transaction() as state:
            if legacy:
                state.update(loggedin=True, id=identity, role=role)
            else:
                state.update(_user_id=identity, _fresh=True, test_role=role)

    def test_all_mba_roles_receive_tours_with_separate_account_keys(self):
        client = self.make_app().test_client()
        previous = None
        import re
        for index, role in enumerate(('student','scholar','examiner','hdc','admin','main_admin','maintenance')):
            self.sign_in(client, 'person-' + str(index), role)
            response = client.get('/page')
            self.assertIn(f'data-role="{role}"'.encode(), response.data)
            self.assertEqual(1, response.data.count(b'data-jbs-page-tour'))
            self.assertIn('no-store', response.headers['Cache-Control'])
            key = re.search(rb'data-account="([a-f0-9]+)"', response.data).group(1)
            self.assertNotEqual(key, previous)
            previous = key

    def test_all_ethics_roles_receive_tours(self):
        client = self.make_app(legacy=True).test_client()
        for role in ('student','supervisor','reviewer','rec','admin','super_admin'):
            self.sign_in(client, 'ethics-person', role, legacy=True)
            response = client.get('/page')
            self.assertIn(b'data-workspace="ethics"', response.data)
            self.assertIn(f'data-role="{role}"'.encode(), response.data)

    def test_public_errors_api_and_downloads_are_untouched(self):
        client = self.make_app().test_client()
        self.assertNotIn(b'data-jbs-page-tour', client.get('/page').data)
        self.sign_in(client, 'person', 'student')
        for path in ('/absent','/api/data','/download'):
            self.assertNotIn(b'data-jbs-page-tour', client.get(path).data)
        self.assertEqual({'ok':True}, client.get('/api/data').json)


if __name__ == '__main__':
    unittest.main()
