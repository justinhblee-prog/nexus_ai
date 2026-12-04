import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.yml"


class AccountDeletionComposeTests(unittest.TestCase):
    def test_api_and_worker_share_explicit_disabled_by_default_gate(self):
        source = COMPOSE.read_text(encoding="utf-8")
        api_service = source.split("  hosted-render-worker:", 1)[0]
        worker_service = source.split("  hosted-account-deletion-worker:", 1)[1].split("  hosted-upload-worker:", 1)[0]
        expected = "NEXUS_ACCOUNT_DELETION_WORKER_ENABLED: ${NEXUS_ACCOUNT_DELETION_WORKER_ENABLED:-false}"
        self.assertIn(expected, api_service)
        self.assertIn(expected, worker_service)
        self.assertIn("NEXUS_ACCOUNT_DELETION_ENABLED: ${NEXUS_ACCOUNT_DELETION_ENABLED:-false}", api_service)

    def test_all_runtime_services_receive_preferred_opaque_supabase_secret_key(self):
        source = COMPOSE.read_text(encoding="utf-8")
        for service in (
            "shorts-center",
            "hosted-render-worker",
            "hosted-account-deletion-worker",
            "hosted-upload-worker",
            "hosted-trend-worker",
        ):
            with self.subTest(service=service):
                section = source.split(f"  {service}:", 1)[1].split("\n  hosted-", 1)[0]
                self.assertIn("NEXUS_SUPABASE_SECRET_KEY: ${NEXUS_SUPABASE_SECRET_KEY:-}", section)
                self.assertIn("NEXUS_SUPABASE_SERVICE_ROLE_KEY: ${NEXUS_SUPABASE_SERVICE_ROLE_KEY:-}", section)


if __name__ == "__main__":
    unittest.main()
