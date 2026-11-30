import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SETUP_SCRIPT = ROOT / "scripts" / "setup-local-nexus.ps1"
ENV_EXAMPLE = ROOT / ".env.example"


class LocalSetupSecurityTests(unittest.TestCase):
    def test_example_environment_never_contains_usable_placeholder_credentials(self):
        values = {}
        for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
            match = re.match(r"^\\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$", line)
            if match:
                values[match.group(1)] = match.group(2).strip()
        self.assertEqual(values.get("NEXUS_API_PASSWORD"), "")
        self.assertEqual(values.get("NEXUS_SESSION_SECRET"), "")
        self.assertEqual(values.get("NEXUS_AUTH_ENABLED"), "true")

    def test_setup_rejects_placeholder_password_and_replaces_existing_env_line(self):
        script = SETUP_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("function Test-PlaceholderSecret([string]$Value)", script)
        self.assertRegex(
            script,
            r"replace\[-_ \]with\|change\[-_ \]me\|example\|your\[-_ \]\|placeholder",
        )
        self.assertIn(
            'if (-not $Values.ContainsKey("NEXUS_API_PASSWORD") -or (Test-PlaceholderSecret',
            script,
        )
        self.assertIn('$Lines[$Index] = "NEXUS_API_PASSWORD=$Password"', script)
        self.assertIn("Read-Host", script)
        self.assertIn("ZeroFreeBSTR", script)

    def test_setup_regenerates_missing_short_or_placeholder_session_secret(self):
        script = SETUP_SCRIPT.read_text(encoding="utf-8")
        self.assertIn(
            'or (Test-PlaceholderSecret ([string]$Values["NEXUS_SESSION_SECRET"]))',
            script,
        )
        self.assertIn("secrets.token_urlsafe(48)", script)
        self.assertIn('$Lines[$Index] = "NEXUS_SESSION_SECRET=$Secret"', script)

    def test_setup_keeps_authentication_enabled_by_default_and_rejects_opt_out(self):
        script = SETUP_SCRIPT.read_text(encoding="utf-8")
        self.assertIn('NEXUS_AUTH_ENABLED=true', script)
        self.assertIn('NEXUS_AUTH_ENABLED=false', script)
        self.assertIn('NEXUS_AUTH_ENABLED=true', ENV_EXAMPLE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
