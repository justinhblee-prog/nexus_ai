import base64
import json
import threading
import time
import unittest
from unittest.mock import Mock, patch

from hosted_auth import (
    HostedAuthConfigurationError,
    HostedAuthError,
    HostedAuthUnavailableError,
    clear_verification_cache,
    extract_bearer_token,
    public_auth_config,
    verify_access_token,
)


ENV = {
    "NEXUS_HOSTED_AUTH_ENABLED": "true",
    "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
    "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
}


class HostedAuthConfigTests(unittest.TestCase):
    def test_public_config_contains_only_browser_safe_values(self):
        result = public_auth_config(ENV)
        self.assertEqual(result["supabase_url"], ENV["NEXUS_SUPABASE_URL"])
        self.assertEqual(result["publishable_key"], ENV["NEXUS_SUPABASE_PUBLISHABLE_KEY"])
        self.assertEqual(set(result), {"supabase_url", "publishable_key"})

    def test_disabled_or_missing_configuration_fails_closed(self):
        with self.assertRaises(HostedAuthConfigurationError):
            public_auth_config({"NEXUS_HOSTED_AUTH_ENABLED": "false"})
        with self.assertRaises(HostedAuthConfigurationError):
            public_auth_config({**ENV, "NEXUS_SUPABASE_URL": "http://example.test"})
        with self.assertRaises(HostedAuthConfigurationError):
            public_auth_config({**ENV, "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_secret_do_not_expose"})
        legacy_service_role = "header." + base64.urlsafe_b64encode(
            json.dumps({"role": "service_role"}).encode()
        ).decode().rstrip("=") + ".signature"
        with self.assertRaises(HostedAuthConfigurationError):
            public_auth_config({**ENV, "NEXUS_SUPABASE_PUBLISHABLE_KEY": legacy_service_role})

    def test_bearer_header_is_parsed_strictly(self):
        self.assertEqual(extract_bearer_token("Bearer abc.def"), "abc.def")
        with self.assertRaises(HostedAuthError):
            extract_bearer_token(None)
        with self.assertRaises(HostedAuthError):
            extract_bearer_token("Basic abc")


class HostedAuthTokenTests(unittest.TestCase):
    def setUp(self):
        clear_verification_cache()

    def _verify(self, claims):
        jwt_module = Mock()
        jwt_module.PyJWKClient.return_value.get_signing_key_from_jwt.return_value.key = "verified-key"
        jwt_module.decode.return_value = claims
        token = "header.payload.signature"
        result = verify_access_token(token, ENV, jwt_module=jwt_module)
        return result, jwt_module

    def test_verified_identity_is_normalized_and_minimized(self):
        user_id = "11111111-1111-4111-8111-111111111111"
        claims = {
            "sub": user_id, "email": "member@example.test", "role": "authenticated",
            "iss": "https://example-project.supabase.co/auth/v1", "aud": "authenticated",
            "exp": 2_000_000_000, "iat": 1_900_000_000,
            "user_metadata": {"is_admin": True},
        }
        result, jwt_module = self._verify(claims)
        self.assertEqual(result, {"user_id": user_id, "email": "member@example.test", "role": "authenticated"})
        kwargs = jwt_module.decode.call_args.kwargs
        self.assertEqual(kwargs["algorithms"], ["ES256", "RS256"])
        self.assertEqual(kwargs["audience"], "authenticated")
        self.assertEqual(kwargs["issuer"], "https://example-project.supabase.co/auth/v1")
        self.assertIn("sub", kwargs["options"]["require"])

    def test_verified_amr_timestamp_is_returned_for_recent_password_reauthentication(self):
        user_id = "11111111-1111-4111-8111-111111111111"
        claims = {
            "sub": user_id, "email": "member@example.test", "role": "authenticated",
            "iss": "https://example-project.supabase.co/auth/v1", "aud": "authenticated",
            "exp": 2_000_000_000, "iat": 1_900_000_000, "amr": [{"method": "password", "timestamp": 1_999_999_900}],
        }
        result, _ = self._verify(claims)
        self.assertEqual(result["amr"], [{"method": "password", "timestamp": 1_999_999_900}])

    def test_invalid_subject_or_role_is_rejected(self):
        base = {
            "sub": "not-a-uuid", "role": "authenticated",
            "iss": "https://example-project.supabase.co/auth/v1",
        }
        jwt_module = Mock()
        jwt_module.PyJWKClient.return_value.get_signing_key_from_jwt.return_value.key = "verified-key"
        jwt_module.decode.return_value = base
        with self.assertRaises(HostedAuthError):
            verify_access_token("token", ENV, jwt_module=jwt_module)

        claims = {**base, "sub": "11111111-1111-4111-8111-111111111111", "role": "anon"}
        jwt_module = Mock()
        jwt_module.PyJWKClient.return_value.get_signing_key_from_jwt.return_value.key = "verified-key"
        jwt_module.decode.return_value = claims
        with self.assertRaises(HostedAuthError):
            verify_access_token("token", ENV, jwt_module=jwt_module)


    def test_legacy_hs256_token_is_verified_by_supabase_auth_user_endpoint(self):
        user_id = "11111111-1111-4111-8111-111111111111"
        claims = {
            "sub": user_id, "email": "member@example.test", "role": "authenticated",
            "iss": "https://example-project.supabase.co/auth/v1", "aud": "authenticated",
        }
        jwt_module = Mock()
        jwt_module.get_unverified_header.return_value = {"alg": "HS256"}
        jwt_module.decode.return_value = claims
        response = Mock(status_code=200)
        response.json.return_value = {"id": user_id, "email": "member@example.test"}
        with patch("requests.get", return_value=response) as auth_get:
            result = verify_access_token("legacy.hs256.token", ENV, jwt_module=jwt_module)
        self.assertEqual(result, {"user_id": user_id, "email": "member@example.test", "role": "authenticated"})
        self.assertEqual(auth_get.call_args.args[0], "https://example-project.supabase.co/auth/v1/user")
        self.assertEqual(auth_get.call_args.kwargs["headers"]["apikey"], ENV["NEXUS_SUPABASE_PUBLISHABLE_KEY"])

    def test_legacy_hs256_token_is_rejected_when_auth_server_rejects_it(self):
        claims = {
            "sub": "11111111-1111-4111-8111-111111111111",
            "role": "authenticated",
            "iss": "https://example-project.supabase.co/auth/v1",
            "aud": "authenticated",
        }
        jwt_module = Mock()
        jwt_module.get_unverified_header.return_value = {"alg": "HS256"}
        jwt_module.decode.return_value = claims
        response = Mock(status_code=401)
        with unittest.mock.patch("requests.get", return_value=response):
            with self.assertRaises(HostedAuthError):
                verify_access_token("legacy.invalid.token", ENV, jwt_module=jwt_module)

    def _legacy(self, token="legacy.hs256.token", exp=None, email="member@example.test"):
        user_id = "11111111-1111-4111-8111-111111111111"
        claims = {
            "sub": user_id, "email": email, "role": "authenticated",
            "iss": "https://example-project.supabase.co/auth/v1", "aud": "authenticated",
        }
        if exp is not None:
            claims["exp"] = exp
        jwt_module = Mock()
        jwt_module.get_unverified_header.return_value = {"alg": "HS256"}
        jwt_module.decode.return_value = claims
        response = Mock(status_code=200)
        response.json.return_value = {"id": user_id, "email": email}
        return jwt_module, response

    def test_legacy_hs256_verification_is_cached_per_token(self):
        jwt_module, response = self._legacy(exp=time.time() + 3600)
        with patch("requests.get", return_value=response) as auth_get:
            first = verify_access_token("legacy.hs256.token", ENV, jwt_module=jwt_module)
            second = verify_access_token("legacy.hs256.token", ENV, jwt_module=jwt_module)
        self.assertEqual(first, second)
        self.assertEqual(auth_get.call_count, 1, "repeated requests with the same token must reuse the verified result")
        other_module, other_response = self._legacy(token="other", exp=time.time() + 3600)
        with patch("requests.get", return_value=other_response) as other_get:
            verify_access_token("legacy.hs256.other", ENV, jwt_module=other_module)
        self.assertEqual(other_get.call_count, 1)

    def test_legacy_hs256_concurrent_requests_share_one_auth_user_call(self):
        jwt_module, response = self._legacy(exp=time.time() + 3600)
        calls = []
        started = threading.Event()
        release = threading.Event()

        def slow_get(*args, **kwargs):
            calls.append(args[0])
            started.set()
            release.wait(timeout=3)
            return response

        results = []
        errors = []

        def worker():
            try:
                results.append(verify_access_token("legacy.hs256.token", ENV, jwt_module=jwt_module))
            except Exception as exc:  # noqa: BLE001 - recorded for the assertion below
                errors.append(exc)

        with patch("requests.get", side_effect=slow_get):
            threads = [threading.Thread(target=worker) for _ in range(8)]
            for thread in threads:
                thread.start()
            started.wait(timeout=2)
            time.sleep(0.15)
            release.set()
            for thread in threads:
                thread.join(timeout=5)
        self.assertFalse(errors)
        self.assertEqual(len(results), 8)
        self.assertEqual(len(calls), 1, "concurrent requests with the same token must share one /auth/v1/user call")

    def test_legacy_hs256_upstream_rate_limit_is_reported_as_unavailable(self):
        jwt_module, _ = self._legacy(exp=time.time() + 3600)
        limited = Mock(status_code=429)
        with patch("requests.get", return_value=limited):
            with self.assertRaises(HostedAuthUnavailableError):
                verify_access_token("legacy.rate.limited", ENV, jwt_module=jwt_module)

    def test_legacy_hs256_expired_token_is_rejected_without_calling_supabase(self):
        jwt_module, response = self._legacy(exp=time.time() - 60)
        with patch("requests.get", return_value=response) as auth_get:
            with self.assertRaises(HostedAuthError):
                verify_access_token("legacy.expired.token", ENV, jwt_module=jwt_module)
        auth_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
