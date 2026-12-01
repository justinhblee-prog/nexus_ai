import importlib
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from starlette.requests import Request


class SessionCookieSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stubs = {
            "video_maker": types.ModuleType("video_maker"),
            "yt_uploader": types.ModuleType("yt_uploader"),
            "trend_radar": types.ModuleType("trend_radar"),
        }
        cls.module_patch = patch.dict(sys.modules, stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        sys.modules.pop("api_server", None)

    def _request(self, scheme, cookie=None):
        return Request({
            "type": "http",
            "http_version": "1.1",
            "method": "POST",
            "scheme": scheme,
            "path": "/api/session/login",
            "raw_path": b"/api/session/login",
            "query_string": b"",
            "headers": [(b"cookie", f"nexus_session={cookie}".encode("ascii"))] if cookie else [],
            "server": ("nexus.local", 443 if scheme == "https" else 80),
            "client": ("127.0.0.1", 12345),
        })

    def setUp(self):
        self.old_password = self.api.API_PASSWORD
        self.old_secret = self.api.SESSION_SECRET
        self.api.API_PASSWORD = "nexus-test-password"
        self.api.SESSION_SECRET = "s" * 48

    def tearDown(self):
        self.api.API_PASSWORD = self.old_password
        self.api.SESSION_SECRET = self.old_secret

    def test_authentication_is_required_when_runtime_flag_is_unset(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(self.api.auth_is_required())

    def test_authentication_can_only_be_disabled_explicitly(self):
        with patch.dict(os.environ, {"NEXUS_AUTH_ENABLED": "false"}, clear=True):
            self.assertFalse(self.api.auth_is_required())

    def test_revocation_database_connection_failure_fails_closed(self):
        cookie = self.api.create_session_cookie()
        with patch.object(self.api, "get_db", side_effect=sqlite3.OperationalError("database unavailable")):
            self.assertFalse(self.api.verify_session_cookie(cookie))

    def test_logout_reports_unavailable_when_revocation_database_cannot_connect(self):
        cookie = self.api.create_session_cookie()
        request = Request({
            "type": "http", "http_version": "1.1", "method": "POST",
            "scheme": "http", "path": "/api/session/logout",
            "raw_path": b"/api/session/logout", "query_string": b"",
            "headers": [(b"cookie", f"nexus_session={cookie}".encode("ascii"))],
            "server": ("nexus.local", 80), "client": ("127.0.0.1", 12345),
        })
        with patch.object(self.api, "get_db", side_effect=sqlite3.OperationalError("database unavailable")):
            with self.assertRaises(self.api.HTTPException) as raised:
                self.api.session_logout(request)
        self.assertEqual(raised.exception.status_code, 503)

    def test_logout_revokes_cookie_and_clears_browser_cookie(self):
        cookie = self.api.create_session_cookie()
        request = Request({
            "type": "http", "http_version": "1.1", "method": "POST",
            "scheme": "http", "path": "/api/session/logout",
            "raw_path": b"/api/session/logout", "query_string": b"",
            "headers": [(b"cookie", f"nexus_session={cookie}".encode("ascii"))],
            "server": ("nexus.local", 80), "client": ("127.0.0.1", 12345),
        })
        # Match application startup while keeping the test database isolated.
        previous_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                os.chdir(temp_dir)
                self.api.init_app_db()
                response = self.api.session_logout(request)
                self.assertIn("nexus_session", response.headers.get("set-cookie", ""))
                self.assertFalse(self.api.verify_session_cookie(cookie))
            finally:
                os.chdir(previous_cwd)

    def test_example_environment_requires_authentication_by_default(self):
        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, ".env.example"), encoding="utf-8") as handle:
            example = handle.read()
        self.assertIn("NEXUS_AUTH_ENABLED=true", example)
        self.assertNotIn("NEXUS_AUTH_ENABLED=false", example)
        self.assertIn("NEXUS_API_PASSWORD=", example)
        self.assertIn("NEXUS_SESSION_SECRET=", example)
        self.assertNotIn("replace-with-a-long-unique-password", example)
        self.assertNotIn("replace-with-at-least-32-random-characters", example)

    def test_compose_requires_authentication_when_variable_is_unset(self):
        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, "docker-compose.yml"), encoding="utf-8") as handle:
            compose = handle.read()
        self.assertIn("NEXUS_AUTH_ENABLED: ${NEXUS_AUTH_ENABLED:-true}", compose)

    def test_https_session_cookie_is_secure_by_default(self):
        with patch.dict(os.environ, {"NEXUS_COOKIE_SECURE": "auto"}):
            response = self.api.session_login(
                self.api.LoginReq(password="nexus-test-password"), self._request("https")
            )
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)
        self.assertIn("secure", cookie)

    def test_local_http_session_cookie_remains_usable_without_secure_flag(self):
        with patch.dict(os.environ, {"NEXUS_COOKIE_SECURE": "auto"}):
            response = self.api.session_login(
                self.api.LoginReq(password="nexus-test-password"), self._request("http")
            )
        self.assertNotIn("secure", response.headers["set-cookie"].lower())

    def test_explicit_secure_override_is_respected(self):
        with patch.dict(os.environ, {"NEXUS_COOKIE_SECURE": "true"}):
            response = self.api.session_login(
                self.api.LoginReq(password="nexus-test-password"), self._request("http")
            )
        self.assertIn("secure", response.headers["set-cookie"].lower())


if __name__ == "__main__":
    unittest.main()
