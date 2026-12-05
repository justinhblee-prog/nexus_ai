import pathlib
import unittest


class StudioASRServerContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = pathlib.Path("studio_asr_server.py").read_text(encoding="utf-8")
        cls.requirements = pathlib.Path("requirements-asr.txt").read_text(encoding="utf-8")

    def test_local_asr_server_is_loopback_only_and_origin_scoped(self):
        self.assertIn('uvicorn.run(app, host="127.0.0.1"', self.server)
        self.assertIn("NEXUS_ASR_ALLOWED_ORIGINS", self.server)
        self.assertIn("origin not in ALLOWED_ORIGINS", self.server)
        self.assertIn("Access-Control-Allow-Private-Network", self.server)

    def test_local_upload_is_bounded_and_temporary(self):
        self.assertIn("MAX_UPLOAD_BYTES = 100 * 1024 * 1024", self.server)
        self.assertIn("NamedTemporaryFile", self.server)
        self.assertIn("os.remove(temp_path)", self.server)

    def test_waveform_endpoint_is_loopback_guarded_bounded_and_uses_ffmpeg(self):
        self.assertIn('@app.post("/waveform")', self.server)
        self.assertIn("MAX_WAVEFORM_UPLOAD_BYTES = 25 * 1024 * 1024", self.server)
        self.assertIn("MAX_WAVEFORM_DURATION_SECONDS = 600", self.server)
        self.assertIn("showwavespic", self.server)
        self.assertIn("timeout=45", self.server)
        self.assertIn("base64.b64encode", self.server)

    def test_whisperx_and_http_dependencies_are_optional(self):
        self.assertIn("whisperx", self.requirements)
        self.assertIn("python-multipart", self.requirements)
        self.assertIn("fastapi", self.requirements)
        self.assertIn("uvicorn", self.requirements)


if __name__ == "__main__":
    unittest.main()
