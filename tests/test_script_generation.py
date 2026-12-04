import json
import unittest
from unittest.mock import MagicMock, Mock, patch

from script_generation import generate_local_script


class LocalScriptGenerationTests(unittest.TestCase):
    def test_posts_json_contract_to_local_ollama_without_credentials(self):
        generated = {
            "title": "AI 반도체 핵심 정리",
            "image_prompt": "반도체 칩의 추상적 배경",
            "sentences": ["첫 문장입니다.", "둘째 문장입니다.", "셋째 문장입니다.", "넷째 문장입니다."],
        }
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps(
            {"message": {"content": json.dumps(generated, ensure_ascii=False)}},
            ensure_ascii=False,
        ).encode("utf-8")
        opener = Mock(return_value=response)

        with patch.dict("os.environ", {"NEXUS_OLLAMA_MODEL": "qwen2.5:7b"}, clear=False):
            title, sentences, image_prompt = generate_local_script("Future Leak", "분석가", "AI 반도체", opener=opener)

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

    def test_source_context_is_included_as_bounded_grounding_material(self):
        captured = {}

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "title": "원문 기반 제목",
                                    "image_prompt": "",
                                    "sentences": ["원문에서 확인된 사실입니다." for _ in range(4)],
                                },
                                ensure_ascii=False,
                            )
                        }
                    }
                ).encode("utf-8")

        def opener(request, timeout):
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            return Response()

        source = {
            "title": "공식 자료",
            "url": "https://example.com/report",
            "excerpt": "원문에 실제로 포함된 핵심 설명과 검증 가능한 맥락입니다.",
        }
        generate_local_script("Future Leak", "전문가", "주제", opener=opener, source_context=source)
        user_content = captured["payload"]["messages"][1]["content"]
        self.assertIn("공식 자료", user_content)
        self.assertIn("검증 가능한 맥락", user_content)
        self.assertIn("추가하지 말고 불확실", user_content)
        self.assertLessEqual(len(user_content), 8000)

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
