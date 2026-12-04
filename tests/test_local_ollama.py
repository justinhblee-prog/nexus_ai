import json
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from local_ollama import (
    adapt_short_content_for_platform,
    generate_short_content_batch,
    translate_script_with_ollama,
    translate_with_ollama,
)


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
                "NEXUS_OLLAMA_BASE_URL": "http://ollama:11434",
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
        self.assertEqual(args[0], "http://ollama:11434/api/chat")
        self.assertEqual(kwargs["json"]["model"], "qwen2.5:7b")
        self.assertEqual(kwargs["json"]["format"], "json")
        user_payload = json.loads(kwargs["json"]["messages"][1]["content"])
        self.assertEqual(user_payload["target_locale"], "en-US")
        self.assertEqual(user_payload["platform_id"], "youtube")
        self.assertIn("Do not add facts", kwargs["json"]["messages"][0]["content"])
        self.assertEqual(kwargs["timeout"], 180)

    def test_local_ollama_translates_full_script_without_summarizing(self):
        http = Mock()
        response = Mock()
        response.json.return_value = {
            "message": {"content": json.dumps({
                "title": "Translated title",
                "script": "Translated full script with preserved paragraph breaks.\\nSecond paragraph.",
            })}
        }
        http.return_value = response
        result = translate_script_with_ollama(
            title="Original title",
            script="Original paragraph.\\nSecond paragraph.",
            target_locale="ja-JP",
            env={
                "NEXUS_OLLAMA_BASE_URL": "http://ollama:11434",
                "NEXUS_OLLAMA_MODEL": "qwen2.5:7b",
                "NEXUS_OLLAMA_TIMEOUT_SECONDS": "180",
            },
            http_request=http,
        )
        self.assertEqual(result["title"], "Translated title")
        self.assertIn("\\nSecond paragraph.", result["script"])
        payload = json.loads(http.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual(payload["target_locale"], "ja-JP")
        self.assertEqual(payload["script"], "Original paragraph.\\nSecond paragraph.")
        self.assertIn("Do not summarize", http.call_args.kwargs["json"]["messages"][0]["content"])

    def test_script_translation_rejects_non_private_endpoint_and_unknown_locale(self):
        http = Mock()
        with self.assertRaisesRegex(ValueError, "target_locale"):
            translate_script_with_ollama(
                title="Title", script="Body", target_locale="fr-FR",
                env={"NEXUS_OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
                http_request=http,
            )
        with self.assertRaisesRegex(RuntimeError, "local_ollama_endpoint_must_be_private"):
            translate_script_with_ollama(
                title="Title", script="Body", target_locale="en-US",
                env={"NEXUS_OLLAMA_BASE_URL": "https://translate.example.com"},
                http_request=http,
            )
        http.assert_not_called()

    def test_local_studio_script_translation_api_requires_local_ui_origin(self):
        import api_server

        response = TestClient(api_server.app).post(
            "/api/local/studio/translate",
            headers={"Origin": "https://untrusted.example"},
            json={"title": "Title", "script": "Script body", "target_locale": "en-US"},
        )
        self.assertEqual(response.status_code, 403)

    def test_local_studio_script_translation_api_calls_private_ollama(self):
        import api_server

        # This endpoint is intentionally local-only. The CI job sets hosted auth
        # globally, so explicitly exercise the local-mode middleware boundary.
        with (
            patch("api_server.is_hosted_auth_enabled", return_value=False),
            patch("api_server.auth_is_required", return_value=False),
            patch(
                "local_ollama.translate_script_with_ollama",
                return_value={"title": "Translated", "script": "Translated script"},
            ) as translate,
        ):
            response = TestClient(api_server.app).post(
                "/api/local/studio/translate",
                headers={"Origin": "http://127.0.0.1:28502"},
                json={"title": "Title", "script": "Script body", "target_locale": "ja-JP"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"title": "Translated", "script": "Translated script"})
        translate.assert_called_once_with(title="Title", script="Script body", target_locale="ja-JP")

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


    def test_generation_rejects_script_matching_recent_workspace_content(self):
        http = Mock()
        response = Mock()
        previous_script = (
            "A practical explanation of how people build reliable digital habits, "
            "notice misleading patterns, and make more deliberate everyday choices. "
        ) * 3
        response.json.return_value = {
            "message": {"content": json.dumps({
                "items": [
                    {"topic": "A fresh and distinct topic angle", "title": "A new title angle", "script": previous_script[:650]},
                ]
            })}
        }
        http.return_value = response
        with self.assertRaisesRegex(RuntimeError, "local_ollama_generation_quality_gate_failed"):
            generate_short_content_batch(
                trend_seeds=[{"topic": "current technology signal"}],
                exclude_scripts=[previous_script],
                count=1,
                env={"NEXUS_OLLAMA_BASE_URL": "http://127.0.0.1:11434"},
                http_request=http,
            )
        payload = json.loads(http.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual(payload["excluded_scripts"], [previous_script[:1000].strip()])

    def test_generation_rejects_duplicate_scripts_with_distinct_topics(self):
        http = Mock()
        response = Mock()
        response.json.return_value = {
            "message": {"content": json.dumps({
                "items": [
                    {"topic": "unique angle one", "title": "First title", "script": "C" * 220},
                    {"topic": "unique angle two", "title": "Second title", "script": "C" * 220},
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
