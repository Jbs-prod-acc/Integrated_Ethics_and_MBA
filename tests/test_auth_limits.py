import unittest

# Configure the shared isolated ORM engines before importing application modules.
from test_workflow_system import TestConfig  # noqa: F401

from flask import Flask

from app.auth import (
    _RATE_LIMIT_EVENTS,
    _check_auth_attempt_limits,
    _release_successful_login_attempt,
)


class AuthenticationLimitTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        _RATE_LIMIT_EVENTS.clear()

    def tearDown(self):
        _RATE_LIMIT_EVENTS.clear()

    def attempt(self, email="student@demo.test", success=False):
        with self.app.test_request_context("/login", environ_base={"REMOTE_ADDR": "127.0.0.1"}):
            allowed = _check_auth_attempt_limits("login", email)
            if allowed and success:
                _release_successful_login_attempt()
            return allowed

    def test_successful_signins_do_not_lock_out_a_shared_computer(self):
        for _ in range(15):
            self.assertTrue(self.attempt(success=True))

    def test_success_retains_previous_failed_attempts(self):
        for _ in range(5):
            self.assertTrue(self.attempt())
        self.assertTrue(self.attempt(success=True))
        self.assertTrue(self.attempt())
        self.assertFalse(self.attempt())

    def test_ip_limit_still_applies_across_different_accounts(self):
        for index in range(12):
            self.assertTrue(self.attempt(email=f"student{index}@demo.test"))
        self.assertFalse(self.attempt(email="another@demo.test"))

    def test_success_does_not_release_another_requests_reservation(self):
        with self.app.test_request_context("/login", environ_base={"REMOTE_ADDR": "127.0.0.1"}):
            self.assertTrue(_check_auth_attempt_limits("login", "student@demo.test"))
            own = list(_RATE_LIMIT_EVENTS[("auth", "login:ip:127.0.0.1")])
            # A later reservation from another in-flight request must survive.
            _RATE_LIMIT_EVENTS[("auth", "login:ip:127.0.0.1")].append(own[0] + 0.01)
            _release_successful_login_attempt()
            self.assertEqual([own[0] + 0.01], list(_RATE_LIMIT_EVENTS[("auth", "login:ip:127.0.0.1")]))
