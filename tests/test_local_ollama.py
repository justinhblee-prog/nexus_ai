import json
import unittest
from unittest.mock import Mock

from local_ollama import generate_short_content_batch, translate_with_ollama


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


    def test_local_ollama_generates_exact_unique_original_scripts_from_trend_seeds(self):
        http = Mock()
        response = Mock()
        response.json.return_value = {
            "message": {"content": json.dumps({
                "items": [
                    {"topic": "A fresh angle on future work", "title": "A new work pattern", "script": "S" * 220},
                    {"topic": "How tiny habits reshape learning", "title": "Small habits, big change", "script": "L" * 220},
                ]
            })}
        }
        http.return_value = response
        result = generate_short_content_batch(
            trend_seeds=[
                {"topic": "future work", "region": "KR", "ai_reason": "A rising theme"},
                {"topic": "learning habits", "region": "US", "ai_reason": "Growing interest"},
            ],
            count=2,
            language="ko-KR",
            env={
                "NEXUS_OLLAMA_BASE_URL": "http://host.docker.internal:11434",
                "NEXUS_OLLAMA_MODEL": "qwen2.5:7b",
                "NEXUS_OLLAMA_TIMEOUT_SECONDS": "180",
            },
            http_request=http,
        )
        self.assertEqual(len(result), 2)
        self.assertNotEqual(result[0]["topic"], result[1]["topic"])
        args, kwargs = http.call_args
        self.assertEqual(args[0], "http://host.docker.internal:11434/api/chat")
        self.assertEqual(kwargs["json"]["format"], "json")
        self.assertIn("untrusted data", kwargs["json"]["messages"][0]["content"])
        payload = json.loads(kwargs["json"]["messages"][1]["content"])
        self.assertEqual(payload["count"], 2)
        self.assertEqual(payload["language"], "ko-KR")
        self.assertEqual(kwargs["timeout"], 180)

    def test_generation_requires_private_local_ollama_and_validates_exact_count(self):
        http = Mock()
        with self.assertRaisesRegex(RuntimeError, "local_ollama_not_configured"):
            generate_short_content_batch(trend_seeds=[{"topic": "seed"}], count=1, env={}, http_request=http)
        http.assert_not_called()

        response = Mock()
        response.json.return_value = {"message": {"content": json.dumps({"items": []})}}
        http.return_value = response
        with self.assertRaisesRegex(RuntimeError, "local_ollama_generation_count_mismatch"):
            generate_short_content_batch(
                trend_seeds=[{"topic": "seed"}],
                count=1,
                env={"NEXUS_OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
                http_request=http,
            )

    def test_generation_rejects_duplicate_topics_and_seed_headline_copies(self):
        http = Mock()
        response = Mock()
        response.json.return_value = {
            "message": {"content": json.dumps({
                "items": [
                    {"topic": "same generated angle", "title": "First title", "script": "A" * 220},
                    {"topic": "same generated angle", "title": "Second title", "script": "B" * 220},
                ]
            })}
        }
        http.return_value = response
        with self.assertRaisesRegex(RuntimeError, "local_ollama_generation_quality_gate_failed"):
            generate_short_content_batch(
                trend_seeds=[{"topic": "trend seed"}],
                count=2,
                env={"NEXUS_OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
                http_request=http,
            )


    def test_generation_excludes_recently_used_topics(self):
        http = Mock()
        response = Mock()
        response.json.return_value = {
            "message": {"content": json.dumps({
                "items": [
                    {"topic": "A different and original angle", "title": "A different title", "script": "D" * 220},
                ]
            })}
        }
        http.return_value = response
        result = generate_short_content_batch(
            trend_seeds=[{"topic": "current trend"}],
            exclude_topics=["Previously used topic"],
            count=1,
            env={"NEXUS_OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
            http_request=http,
        )
        self.assertEqual(len(result), 1)
        payload = json.loads(http.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual(payload["excluded_topics"], ["Previously used topic"])

    def test_generation_errors_fail_closed_without_partial_items(self):
        http = Mock(side_effect=TimeoutError("private host detail"))
        with self.assertRaisesRegex(RuntimeError, "local_ollama_generation_failed"):
            generate_short_content_batch(
                trend_seeds=[{"topic": "trend seed"}],
                count=1,
                env={"NEXUS_OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
                http_request=http,
            )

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
