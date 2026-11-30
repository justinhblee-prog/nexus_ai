import json
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

from script_generation import generate_local_script


class LocalScriptGenerationTests(unittest.TestCase):
    def test_posts_json_contract_to_local_ollama_without_credentials(self):
        generated = {
            "title": "AI 반도체 핵심 정리",
            "image_prompt": "반도체 칩의 추상적 배경",
            "sentences": ["첫 문장입니다.", "둘째 문장입니다.", "셋째 문장입니다.", "넷째 문장입니다."],
        }
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps(
            {"message": {"content": json.dumps(generated, ensure_ascii=False)}},
            ensure_ascii=False,
        ).encode("utf-8")
        opener = Mock(return_value=response)

        with patch.dict("os.environ", {"NEXUS_OLLAMA_MODEL": "qwen2.5:7b"}, clear=False):
            title, sentences, image_prompt = generate_local_script(
                "Future Leak", "분석가", "AI 반도체", opener=opener
            )

        self.assertEqual(title, generated["title"])
        self.assertEqual(sentences, generated["sentences"])
        self.assertEqual(image_prompt, generated["image_prompt"])
        request = opener.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(payload["model"], "qwen2.5:7b")
        self.assertEqual(payload["format"], "json")
        self.assertFalse(payload["stream"])
        self.assertEqual(opener.call_args.kwargs["timeout"], 90.0)

    def test_rejects_non_local_ollama_endpoint_without_network_call(self):
        opener = Mock()
        with patch.dict("os.environ", {"NEXUS_OLLAMA_BASE_URL": "https://example.com"}, clear=False):
            with self.assertRaisesRegex(ValueError, "local HTTP Ollama"):
                generate_local_script("Channel", "Persona", "Topic", opener=opener)
        opener.assert_not_called()

    def test_invalid_model_configuration_is_rejected(self):
        opener = Mock()
        with patch.dict("os.environ", {"NEXUS_OLLAMA_MODEL": ""}, clear=False):
            with self.assertRaisesRegex(ValueError, "NEXUS_OLLAMA_MODEL"):
                generate_local_script("Channel", "Persona", "Topic", opener=opener)
        opener.assert_not_called()


if __name__ == "__main__":
    unittest.main()
