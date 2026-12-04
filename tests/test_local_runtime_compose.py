import unittest
from pathlib import Path


class LocalRuntimeComposeTests(unittest.TestCase):
    def test_windows_host_ollama_configuration_reaches_studio_container(self):
        root = Path(__file__).resolve().parents[1]
        compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
        example = (root / ".env.example").read_text(encoding="utf-8")
        for key in (
            "NEXUS_OLLAMA_BASE_URL",
            "NEXUS_OLLAMA_MODEL",
            "NEXUS_OLLAMA_TIMEOUT_SECONDS",
            "NEXUS_ALLOW_PAID_AI",
            "NEXUS_VIDEO_ENCODER",
            "NEXUS_ALLOW_PAID_AI",
            "NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED",
        ):
            self.assertIn(key + ":", compose)
            self.assertIn(key + "=", example)
        self.assertIn("host.docker.internal:11434", example)
        services = compose.split("services:", 1)[1]
        studio = services.split("  hosted-render-worker:", 1)[0]
        benchmark = services.split("  local-benchmark:", 1)[1].split("  hosted-render-worker:", 1)[0]
        hosted_renderer = services.split("  hosted-render-worker:", 1)[1].split("  hosted-account-deletion-worker:", 1)[
            0
        ]
        self.assertIn("gpus: all", studio)
        self.assertIn("gpus: all", hosted_renderer)
        self.assertIn('profiles: ["benchmark"]', benchmark)
        self.assertIn('entrypoint: ["python", "scripts/benchmark_nexus_daily_batch.py"]', benchmark)
        self.assertIn('NEXUS_ALLOW_PAID_AI: "false"', benchmark)
        self.assertIn("NEXUS_ALLOW_PAID_AI=false", example)


if __name__ == "__main__":
    unittest.main()
