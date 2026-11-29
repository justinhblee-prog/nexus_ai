import json
import unittest
from unittest.mock import Mock

from local_ollama import translate_with_ollama


class LocalOllamaTranslationTests(unittest.TestCase):
    def test_local_ollama_translates_copy_using_explicit_locale_and_json_contract(self):
        http = Mock()
        response = Mock()
        response.json.return_value = {
            "message": {"content": json.dumps({
                "title": "Translated title",
                "description": "Translated description",
            })}
        }
        http.return_value = response
        result = translate_with_ollama(
            title="Original title",
            description="Original description",
            target_locale="en-US",
            platform_id="youtube",
            env={
                "NEXUS_OLLAMA_BASE_URL": "http://host.docker.internal:11434",
                "NEXUS_OLLAMA_MODEL": "qwen2.5:7b",
                "NEXUS_OLLAMA_TIMEOUT_SECONDS": "180",
            },
            http_request=http,
        )
        self.assertEqual(result, {
            "title": "Translated title",
            "description": "Translated description",
        })
        args, kwargs = http.call_args
        self.assertEqual(args[0], "http://host.docker.internal:11434/api/chat")
        self.assertEqual(kwargs["json"]["model"], "qwen2.5:7b")
        self.assertEqual(kwargs["json"]["format"], "json")
        user_payload = json.loads(kwargs["json"]["messages"][1]["content"])
        self.assertEqual(user_payload["target_locale"], "en-US")
        self.assertEqual(user_payload["platform_id"], "youtube")
        self.assertIn("Do not add facts", kwargs["json"]["messages"][0]["content"])
        self.assertEqual(kwargs["timeout"], 180)

    def test_translation_is_disabled_without_explicit_local_ollama_endpoint(self):
        http = Mock()
        with self.assertRaisesRegex(RuntimeError, "local_ollama_not_configured"):
            translate_with_ollama(
                title="Title", description="Body", target_locale="ja-JP",
                platform_id="tiktok", env={}, http_request=http,
            )
        http.assert_not_called()

    def test_public_translation_endpoint_is_rejected_to_keep_processing_local(self):
        http = Mock()
        with self.assertRaisesRegex(RuntimeError, "local_ollama_endpoint_must_be_private"):
            translate_with_ollama(
                title="Title", description="Body", target_locale="en-US",
                platform_id="youtube",
                env={"NEXUS_OLLAMA_BASE_URL": "https://translate.example.com"},
                http_request=http,
            )
        http.assert_not_called()

    def test_translation_errors_fail_closed_without_returning_partial_copy(self):
        http = Mock(side_effect=TimeoutError("private host detail"))
        with self.assertRaisesRegex(RuntimeError, "local_ollama_translation_failed"):
            translate_with_ollama(
                title="Title", description="Body", target_locale="ja-JP",
                platform_id="tiktok",
                env={"NEXUS_OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
                http_request=http,
            )


if __name__ == "__main__":
    unittest.main()
