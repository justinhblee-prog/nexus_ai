import unittest


class StudioTTSServerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pathlib import Path
        cls.server = Path("studio_tts_server.py").read_text(encoding="utf-8")
        cls.requirements = Path("requirements-tts.txt").read_text(encoding="utf-8")

    def test_local_tts_server_is_loopback_only_and_origin_scoped(self):
        self.assertIn('uvicorn.run(app, host="127.0.0.1"', self.server)
        self.assertIn("NEXUS_TTS_ALLOWED_ORIGINS", self.server)
        self.assertIn("origin not in ALLOWED_ORIGINS", self.server)
        self.assertIn("Access-Control-Allow-Private-Network", self.server)

    def test_model_and_dependencies_are_optional_and_isolated(self):
        self.assertIn("qwen-tts==0.1.1", self.requirements)
        self.assertIn("NEXUS_QWEN_TTS_MODEL", self.server)
        self.assertNotIn("qwen-tts", open("requirements.txt", encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
