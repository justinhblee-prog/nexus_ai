"""Publish-report producer wiring: executors record outcomes (no live DB)."""
from __future__ import annotations

import pathlib
import unittest
from unittest.mock import Mock

from publish_reporting import (
    PublishReportError,
    assert_no_unresolved_placeholders,
    build_publish_report,
    extract_coupang_links,
    record_safely,
    resolve_coupang_placeholders,
    substitute_coupang_placeholders,
    unresolved_coupang_slots,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
WORKER = (ROOT / "hosted_upload_worker.py").read_text(encoding="utf-8")
MIGRATION = (
    ROOT / "supabase/migrations/20261226130000_nexus_publish_report_producers.sql"
).read_text(encoding="utf-8")
UI = (ROOT / "frontend/publish-status.js").read_text(encoding="utf-8")


class BuildPublishReportTests(unittest.TestCase):
    def test_published_requires_url(self):
        with self.assertRaises(PublishReportError):
            build_publish_report(post_id="p1", platform="instagram", status="published")
        report = build_publish_report(
            post_id="p1", platform="instagram", status="published",
            url="https://www.instagram.com/reel/x/", title="제목",
        )
        self.assertEqual(report["platform"], "instagram")
        self.assertEqual(report["url"], report["editor_url"])
        self.assertTrue(report["published_at"])

    def test_youtube_private_is_not_published(self):
        report = build_publish_report(
            post_id="job-1", platform="youtube", status="uploaded_private",
            url="https://www.youtube.com/watch?v=abc", category="꿀템",
        )
        self.assertEqual(report["status"], "uploaded_private")
        with self.assertRaises(PublishReportError):
            build_publish_report(post_id="job-1", platform="youtube",
                                 status="uploaded_private")

    def test_tiktok_inbox_needs_no_url_and_channel_whitelist(self):
        report = build_publish_report(
            post_id="v1", platform="tiktok", status="inbox_delivered")
        self.assertEqual(report["url"], "")
        with self.assertRaises(PublishReportError):
            build_publish_report(post_id="v1", platform="myspace", status="failed")
        with self.assertRaises(PublishReportError):
            build_publish_report(post_id="v1", platform="tiktok", status="live")

    def test_record_safely_never_raises(self):
        def boom(_report):
            raise RuntimeError("db down")

        self.assertFalse(record_safely(boom, {"platform": "youtube", "status": "failed"}))
        self.assertTrue(record_safely(lambda _r: True, {"platform": "youtube"}))


class CoupangPlaceholderTests(unittest.TestCase):
    def test_both_placeholder_spellings_detected_and_substituted(self):
        text = "구매 {{LINK_1}} / {{ COUPANG_LINK_2 }} / {{LINK_1}}"
        self.assertEqual(unresolved_coupang_slots(text), [1, 2])
        filled = substitute_coupang_placeholders(
            text, {1: "https://link.coupang.com/a/one",
                   2: "https://link.coupang.com/a/two"})
        self.assertNotIn("{{", filled)
        self.assertEqual(filled.count("https://link.coupang.com/a/one"), 2)

    def test_unresolved_placeholder_blocks_publish(self):
        with self.assertRaises(PublishReportError):
            resolve_coupang_placeholders("구매 {{COUPANG_LINK_3}}", {1: "https://x"})
        with self.assertRaises(PublishReportError):
            assert_no_unresolved_placeholders("캡션 {{LINK_1}}")
        self.assertEqual(
            resolve_coupang_placeholders("링크 없음", {}), "링크 없음")

    def test_extract_done_links_from_content(self):
        links = extract_coupang_links(
            "설명 https://link.coupang.com/a/abc. 끝",
            ["https://link.coupang.com/a/abc", "https://example.com/no"],
        )
        self.assertEqual(links, ["https://link.coupang.com/a/abc"])


class ProducerWiringContractTests(unittest.TestCase):
    def test_all_three_executors_record_outcomes(self):
        # YouTube hosted worker + local approve upload.
        self.assertIn('"uploaded_private"', WORKER)
        self.assertIn("record_publish_report", WORKER)
        self.assertIn('platform="youtube", status="uploaded_private"', API)
        # TikTok inbox + reconcile, Instagram publish + advance.
        self.assertIn('platform="tiktok", status="inbox_delivered"', API)
        self.assertIn('platform="instagram", status=report_status', API)
        self.assertIn('platform="instagram", status="failed"', API)
        self.assertIn('platform="tiktok", status="failed"', API)

    def test_placeholder_block_is_on_execute_not_preview(self):
        preview = API.index("def hosted_tiktok_inbox_preview")
        delivery = API.index("def hosted_tiktok_inbox_delivery(")
        block = API.index("_assert_no_unresolved_coupang(snapshot[\"title\"]")
        self.assertLess(preview, delivery)
        self.assertLess(delivery, block)

    def test_server_validation_and_coupang_propagation(self):
        self.assertIn("_validate_publish_report(status, editor_url)", API)
        self.assertIn("channel not in PUBLISH_CHANNELS", API)
        self.assertIn("_done_coupang_link_list_hosted", API)
        self.assertIn("_done_coupang_link_list_local", API)
        # Both placeholder spellings are substituted server-side.
        self.assertIn(r"(?:COUPANG_)?LINK_", API)

    def test_migration_enforces_status_channel_and_url(self):
        for token in ("uploaded_private", "inbox_delivered",
                      "publish_reports_published_url_check",
                      "publish_reports_channel_check",
                      "coupang_link_requests"):
            self.assertIn(token, MIGRATION)

    def test_dashboard_labels_new_statuses(self):
        self.assertIn("비공개 업로드", UI)
        self.assertIn("인박스 전달", UI)
        self.assertIn("uploaded_private", UI)


class HostedWorkerReportTests(unittest.TestCase):
    def _admin_and_config(self, job):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = job
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb", "encryption_key_version": "v1"}
        admin.download_storage_object.return_value = b"rendered-mp4"
        admin.record_shorts_upload_video_id.return_value = True
        admin.finish_shorts_upload.return_value = "published"
        admin.list_done_coupang_links.return_value = {}
        admin.record_publish_report.return_value = True
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access"
        config.upload_private_video.return_value = {
            "video_id": "video-123", "channel_id": "UC123",
            "privacy_status": "private"}
        return admin, config

    def _job(self, script="설명 https://link.coupang.com/a/done"):
        return {
            "job_id": "22222222-2222-4222-8222-222222222222",
            "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "channel_id": "33333333-3333-4333-8333-333333333333",
            "connection_id": "44444444-4444-4444-8444-444444444444",
            "provider_channel_id": "UC123", "topic": "꿀템 비교",
            "title": "제목", "script": script,
            "output_storage_key": "wsp_11111111-1111-4111-8111-111111111111/"
            "22222222-2222-4222-8222-222222222222/" + "a" * 32 + ".mp4",
            "lease_token": "lease", "provider_video_id": None,
        }

    def test_private_upload_records_uploaded_private_with_coupang_link(self):
        from hosted_upload_worker import process_one_upload

        admin, config = self._admin_and_config(self._job())
        result = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda *_a: "refresh-token")
        self.assertTrue(result)
        admin.record_publish_report.assert_called_once()
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["platform"], "youtube")
        self.assertEqual(report["status"], "uploaded_private")
        self.assertEqual(report["url"], "https://www.youtube.com/watch?v=video-123")
        self.assertEqual(report["category"], "꿀템 비교")
        self.assertEqual(report["coupang_links"], ["https://link.coupang.com/a/done"])

    def test_unresolved_placeholder_blocks_upload_and_records_failure(self):
        from hosted_upload_worker import process_one_upload

        admin, config = self._admin_and_config(self._job("구매 {{COUPANG_LINK_1}}"))
        result = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda *_a: "refresh-token")
        self.assertTrue(result)
        config.upload_private_video.assert_not_called()
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["status"], "failed")
        self.assertIn("LINK_1", report["error"])



class UploadedUnlistedReportTests(unittest.TestCase):
    def test_uploaded_unlisted_requires_url_and_is_not_published(self):
        report = build_publish_report(
            post_id="job-2", platform="youtube", status="uploaded_unlisted",
            url="https://www.youtube.com/watch?v=abc")
        self.assertEqual(report["status"], "uploaded_unlisted")
        with self.assertRaises(PublishReportError):
            build_publish_report(post_id="job-2", platform="youtube",
                                 status="uploaded_unlisted")

    def test_worker_records_explicit_public_as_published(self):
        self.assertIn('"public": "published"', WORKER)
        self.assertIn('"unlisted": "uploaded_unlisted"', WORKER)
        report = build_publish_report(
            post_id="job-3", platform="youtube", status="published",
            url="https://www.youtube.com/watch?v=abc")
        self.assertEqual(report["status"], "published")

    def test_worker_and_ui_distinguish_unlisted(self):
        self.assertIn('"uploaded_unlisted"', WORKER)
        self.assertIn("uploaded_unlisted", UI)
        self.assertIn("일부 공개 업로드", UI)
        self.assertIn('"uploaded_unlisted"', API)

if __name__ == "__main__":
    unittest.main()
