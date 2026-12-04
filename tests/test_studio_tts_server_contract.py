import unittest
from unittest.mock import patch

from fastapi import HTTPException

import studio_tts_server as server
from studio_tts import StudioTTSError
from studio_translation import StudioTranslationError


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


    def test_health_does_not_load_or_download_model_weights(self):
        result = server.health()
        self.assertTrue(result["ok"])
        self.assertEqual(result["service"], "nexus-local-tts")
        self.assertFalse(result["model_loaded"])
        self.assertEqual(result["languages"], ["ko", "en", "ja"])

    def test_synthesis_endpoint_returns_wav_and_audio_metadata_headers(self):
        payload = {
            "audio": b"RIFF-test-wav",
            "content_type": "audio/wav",
            "sample_rate": 24000,
            "language": "ko",
            "speaker": "Sohee",
            "model": "test-model",
        }
        request = server.SynthesizeRequest(text="NEXUS TTS test", language="ko", speaker="Sohee")
        with patch.object(server, "synthesize_qwen3_tts", return_value=payload):
            response = server.synthesize(request)
        self.assertEqual(response.media_type, "audio/wav")
        self.assertEqual(response.body, payload["audio"])
        self.assertEqual(response.headers["X-Audio-Sample-Rate"], "24000")
        self.assertEqual(response.headers["X-TTS-Speaker"], "Sohee")

    def test_translation_endpoint_returns_reviewable_local_translation(self):
        request = server.TranslateRequest(
            text="안녕하세요. 오늘의 주제를 소개합니다.",
            source_language="ko",
            target_language="en",
        )
        with patch.object(server, "translate_script_local", return_value="Hello. Here is today's topic.") as translate:
            response = server.translate(request)
        self.assertEqual(response["translation"], "Hello. Here is today's topic.")
        self.assertEqual(response["target_language"], "en")
        translate.assert_called_once()

    def test_translation_endpoint_maps_local_ollama_failure_to_service_unavailable(self):
        request = server.TranslateRequest(text="안녕하세요", source_language="ko", target_language="ja")
        with patch.object(server, "translate_script_local", side_effect=StudioTranslationError("local_translation_request_failed:URLError")):
            with self.assertRaises(HTTPException) as raised:
                server.translate(request)
        self.assertEqual(raised.exception.status_code, 503)

    def test_http_translation_rejects_invalid_language_before_ollama(self):
        from fastapi.testclient import TestClient
        with TestClient(server.app, base_url="http://127.0.0.1") as client:
            response = client.post("/translate", json={
                "text": "hello", "source_language": "en", "target_language": "fr"
            })
        self.assertEqual(response.status_code, 422)


    def test_unsupported_speaker_is_returned_as_client_error(self):
        request = server.SynthesizeRequest(text="NEXUS TTS test", language="ko", speaker="Ryan")
        with patch.object(server, "synthesize_qwen3_tts", side_effect=StudioTTSError("unsupported_tts_speaker")):
            with self.assertRaises(HTTPException) as raised:
                server.synthesize(request)
        self.assertEqual(raised.exception.status_code, 422)


    def test_local_acceptance_benchmark_requires_explicit_download_acknowledgement(self):
        from pathlib import Path
        script = Path("scripts/smoke_local_tts.py").read_text(encoding="utf-8")
        self.assertIn("--allow-model-download", script)
        self.assertIn("Qwen3-TTS", script)
        self.assertIn('("ko", "en", "ja")', script)
        self.assertIn("benchmark-report.json", script)
        self.assertIn("peak_cuda_memory_allocated_mb", script)

    def test_http_health_route_is_model_free(self):
        from fastapi.testclient import TestClient
        with TestClient(server.app, base_url="http://127.0.0.1") as client:
            response = client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertFalse(response.json()["model_loaded"])

    def test_http_synthesis_rejects_invalid_payload_before_model_load(self):
        from fastapi.testclient import TestClient
        with TestClient(server.app, base_url="http://127.0.0.1") as client:
            response = client.post("/synthesize", json={
                "text": "hello", "language": "fr", "speaker": "Ryan"
            })
        self.assertEqual(response.status_code, 422)

    def test_http_server_rejects_non_loopback_host(self):
        from fastapi.testclient import TestClient
        with TestClient(server.app, base_url="http://example.com") as client:
            response = client.get("/health")
        self.assertEqual(response.status_code, 403)

    def test_http_server_rejects_unapproved_browser_origin(self):
        from fastapi.testclient import TestClient
        with TestClient(server.app, base_url="http://127.0.0.1") as client:
            response = client.post(
                "/synthesize",
                headers={"Origin": "https://attacker.example"},
                json={"text": "hello", "language": "ko"},
            )
        self.assertEqual(response.status_code, 403)



if __name__ == "__main__":
    unittest.main()
