import unittest
from pathlib import Path
from unittest.mock import Mock

from hosted_upload_worker import (
    DEFAULT_DAILY_LIMIT, DEFAULT_MAX_ATTEMPTS, MAX_DAILY_LIMIT,
    _configured_daily_limit, process_one_upload,
)
from youtube_oauth import GoogleOAuthReauthRequired


JOB = {
    "job_id": "22222222-2222-4222-8222-222222222222",
    "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
    "channel_id": "33333333-3333-4333-8333-333333333333",
    "connection_id": "44444444-4444-4444-8444-444444444444",
    "provider_channel_id": "UC123",
    "topic": "NEXUS Shorts",
    "title": "Private upload test",
    "script": "A short script",
    "output_storage_key": "wsp_11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/" + "a" * 32 + ".mp4",
    "lease_token": "upload-lease-token",
    "provider_video_id": None,
}


class HostedUploadWorkerTests(unittest.TestCase):
    def test_example_environment_uses_the_default_daily_upload_capacity(self):
        example = Path(__file__).resolve().parents[1] / ".env.example"
        values = [
            line.split("=", 1)[1].strip()
            for line in example.read_text(encoding="utf-8").splitlines()
            if line.startswith("NEXUS_HOSTED_UPLOAD_DAILY_LIMIT=")
        ]
        self.assertEqual(values, [str(DEFAULT_DAILY_LIMIT)])

    def test_daily_capacity_is_configurable_above_legacy_three_upload_cap(self):
        self.assertEqual(DEFAULT_DAILY_LIMIT, 30)
        self.assertEqual(_configured_daily_limit("12"), 12)
        self.assertEqual(_configured_daily_limit("30"), 30)
        self.assertEqual(_configured_daily_limit(str(MAX_DAILY_LIMIT + 1)), MAX_DAILY_LIMIT)
        self.assertEqual(_configured_daily_limit("invalid"), DEFAULT_DAILY_LIMIT)

    def test_configured_daily_capacity_is_forwarded_to_both_claim_queues(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = None
        self.assertFalse(process_one_upload(admin, "upload-worker", daily_limit=17))
        admin.claim_next_due_scheduled_shorts_job.assert_called_once_with(
            "upload-worker", 600, DEFAULT_MAX_ATTEMPTS, 17
        )
        admin.claim_next_approved_shorts_job.assert_called_once_with(
            "upload-worker", 600, DEFAULT_MAX_ATTEMPTS, 17
        )

    def test_upload_heartbeat_interval_scales_down_for_short_leases(self):
        from hosted_upload_worker import _heartbeat_loop
        import threading

        class StopAfterOneHeartbeat:
            def __init__(self):
                self.waits = 0
                self.wait_seconds = []

            def wait(self, seconds):
                self.waits += 1
                self.wait_seconds.append(seconds)
                return self.waits > 1

        admin = Mock()
        admin.heartbeat_shorts_upload_job.return_value = True
        stop = StopAfterOneHeartbeat()
        lost = threading.Event()

        _heartbeat_loop(admin, JOB["job_id"], JOB["lease_token"], stop, lost, 6)

        self.assertEqual(stop.waits, 2)
        self.assertEqual(stop.wait_seconds, [2.0, 2.0])
        admin.heartbeat_shorts_upload_job.assert_called_once_with(JOB["job_id"], JOB["lease_token"], 6)
        self.assertFalse(lost.is_set())

        short_admin = Mock()
        short_admin.heartbeat_shorts_upload_job.return_value = True
        short_stop = StopAfterOneHeartbeat()
        _heartbeat_loop(short_admin, JOB["job_id"], JOB["lease_token"], short_stop, lost.__class__(), 1)
        self.assertEqual(len(short_stop.wait_seconds), 2)
        self.assertAlmostEqual(short_stop.wait_seconds[0], 1 / 3, places=6)
        self.assertAlmostEqual(short_stop.wait_seconds[1], 1 / 3, places=6)
        short_admin.heartbeat_shorts_upload_job.assert_called_once_with(JOB["job_id"], JOB["lease_token"], 1)

    def test_approved_job_uploads_private_to_exactly_connected_channel(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = JOB
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb",
            "encryption_key_version": "v1",
        }
        admin.download_storage_object.return_value = b"rendered-mp4"
        admin.record_shorts_upload_video_id.return_value = True
        admin.finish_shorts_upload.return_value = "published"
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access"
        config.upload_private_video.return_value = {
            "video_id": "video-123",
            "channel_id": "UC123",
            "privacy_status": "private",
        }
        result = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda ciphertext, version: "refresh-token",
        )
        self.assertTrue(result)
        admin.claim_next_due_scheduled_shorts_job.assert_called_once()
        config.refresh_access_token.assert_called_once_with("refresh-token")
        config.upload_private_video.assert_called_once()
        self.assertEqual(config.upload_private_video.call_args.args[4], "UC123")
        admin.record_shorts_upload_video_id.assert_called_once()
        admin.finish_shorts_upload.assert_called_once()
        self.assertTrue(admin.finish_shorts_upload.call_args.args[2])

    def test_retry_with_recorded_video_id_does_not_upload_duplicate(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = {**JOB, "provider_video_id": "video-123"}
        admin.finish_shorts_upload.return_value = "published"
        config_factory = Mock()
        result = process_one_upload(admin, "upload-worker", oauth_config_factory=config_factory)
        self.assertTrue(result)
        admin.claim_next_due_scheduled_shorts_job.assert_called_once()
        config_factory.assert_not_called()
        admin.download_storage_object.assert_not_called()
        admin.finish_shorts_upload.assert_called_once_with(
            JOB["job_id"], JOB["lease_token"], True, video_id="video-123",
            max_attempts=DEFAULT_MAX_ATTEMPTS,
        )

    def test_due_scheduled_job_is_preferred_to_immediate_queue(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = JOB
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb",
            "encryption_key_version": "v1",
        }
        admin.download_storage_object.return_value = b"rendered-mp4"
        admin.record_shorts_upload_video_id.return_value = True
        admin.finish_shorts_upload.return_value = "published"
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access"
        config.upload_private_video.return_value = {
            "video_id": "video-scheduled",
            "channel_id": "UC123",
            "privacy_status": "private",
        }
        processed = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda ciphertext, version: "refresh-token",
        )
        self.assertTrue(processed)
        admin.claim_next_due_scheduled_shorts_job.assert_called_once()
        admin.claim_next_approved_shorts_job.assert_not_called()

    def test_scheduled_claim_with_persisted_video_id_finalizes_without_reupload(self):
        admin = Mock()
        scheduled_job = {**JOB, "provider_video_id": "video-scheduled-recorded"}
        admin.claim_next_due_scheduled_shorts_job.return_value = scheduled_job
        admin.finish_shorts_upload.return_value = "published"
        config_factory = Mock()

        processed = process_one_upload(
            admin, "upload-worker", oauth_config_factory=config_factory
        )

        self.assertTrue(processed)
        admin.claim_next_due_scheduled_shorts_job.assert_called_once()
        admin.claim_next_approved_shorts_job.assert_not_called()
        admin.get_credential.assert_not_called()
        admin.download_storage_object.assert_not_called()
        config_factory.assert_not_called()
        admin.finish_shorts_upload.assert_called_once_with(
            JOB["job_id"], JOB["lease_token"], True,
            video_id="video-scheduled-recorded",
            max_attempts=DEFAULT_MAX_ATTEMPTS,
        )

    def test_no_approved_jobs_does_not_refresh_or_upload(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = None
        config_factory = Mock()
        self.assertFalse(process_one_upload(admin, "upload-worker", oauth_config_factory=config_factory))
        config_factory.assert_not_called()

    def test_upload_failure_is_recorded_without_public_fallback(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = JOB
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb",
            "encryption_key_version": "v1",
        }
        admin.download_storage_object.return_value = b"rendered-mp4"
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access"
        config.upload_private_video.side_effect = RuntimeError("private upload rejected")
        result = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda ciphertext, version: "refresh-token",
        )
        self.assertTrue(result)
        # Once the provider upload request starts, a timeout/rejection may still
        # mean YouTube created the video. Keep the lease for quarantine; do not requeue.
        admin.finish_shorts_upload.assert_not_called()


    def test_revoked_refresh_token_marks_connection_for_reauthorization(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = JOB
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb",
            "encryption_key_version": "v1",
        }
        config = Mock()
        config.refresh_access_token.side_effect = GoogleOAuthReauthRequired("revoked")
        processed = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda ciphertext, version: "refresh-token",
        )
        self.assertTrue(processed)
        admin.update_connection.assert_called_once_with(
            JOB["connection_id"], JOB["workspace_id"], {"status": "reauth_required"}
        )
        admin.delete_credential.assert_called_once_with(JOB["connection_id"])
        admin.finish_shorts_upload.assert_called_once()


    def test_uncertain_provider_response_does_not_requeue_for_duplicate_upload(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = JOB
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb",
            "encryption_key_version": "v1",
        }
        admin.download_storage_object.return_value = b"rendered-mp4"
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access"
        config.upload_private_video.return_value = {
            "video_id": "video-uncertain",
            "channel_id": "UC123",
            "privacy_status": "private",
        }
        admin.record_shorts_upload_video_id.return_value = False

        processed = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda ciphertext, version: "refresh-token",
        )

        self.assertTrue(processed)
        config.upload_private_video.assert_called_once()
        admin.record_shorts_upload_video_id.assert_called_once()
        admin.finish_shorts_upload.assert_not_called()

    def test_upload_timeout_does_not_requeue_potentially_created_video(self):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = JOB
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb",
            "encryption_key_version": "v1",
        }
        admin.download_storage_object.return_value = b"rendered-mp4"
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access"
        config.upload_private_video.side_effect = TimeoutError("response timed out")

        processed = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda ciphertext, version: "refresh-token",
        )

        self.assertTrue(processed)
        admin.finish_shorts_upload.assert_not_called()



class UnlistedHostedUploadTests(unittest.TestCase):
    def _run(self, job, returned_privacy="unlisted"):
        admin = Mock()
        admin.claim_next_due_scheduled_shorts_job.return_value = None
        admin.claim_next_approved_shorts_job.return_value = job
        admin.get_credential.return_value = {
            "encrypted_refresh_token_hex": "aabb", "encryption_key_version": "v1"}
        admin.download_storage_object.return_value = b"rendered-mp4"
        admin.record_shorts_upload_video_id.return_value = True
        admin.finish_shorts_upload.return_value = "published"
        admin.record_publish_report.return_value = True
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access"
        config.upload_private_video.return_value = {
            "video_id": "video-123", "channel_id": "UC123",
            "privacy_status": returned_privacy}
        result = process_one_upload(
            admin, "upload-worker", oauth_config_factory=lambda: config,
            decrypt_token=lambda *_a: "refresh-token")
        return result, admin, config

    def test_unlisted_job_uploads_unlisted_and_records_uploaded_unlisted(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS", None)
            result, admin, config = self._run({**JOB, "privacy_status": "unlisted"})
        self.assertTrue(result)
        self.assertEqual(
            config.upload_private_video.call_args.kwargs["privacy_status"], "unlisted")
        self.assertEqual(admin.record_shorts_upload_video_id.call_args.args[4], "unlisted")
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["status"], "uploaded_unlisted")

    def test_worker_setting_overrides_job_privacy(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {"NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS": "unlisted"}):
            result, admin, config = self._run({**JOB, "privacy_status": "private"})
        self.assertTrue(result)
        self.assertEqual(
            config.upload_private_video.call_args.kwargs["privacy_status"], "unlisted")
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["status"], "uploaded_unlisted")

    def test_public_job_uploads_public_and_records_published(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS", None)
            result, admin, config = self._run(
                {**JOB, "privacy_status": "public"}, returned_privacy="public")
        self.assertTrue(result)
        self.assertEqual(
            config.upload_private_video.call_args.kwargs["privacy_status"], "public")
        self.assertEqual(admin.record_shorts_upload_video_id.call_args.args[4], "public")
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["status"], "published")
        self.assertTrue(report["url"])

    def test_worker_setting_public_overrides_job_privacy(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {"NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS": "public"}):
            result, admin, config = self._run(
                {**JOB, "privacy_status": "private"}, returned_privacy="public")
        self.assertTrue(result)
        self.assertEqual(
            config.upload_private_video.call_args.kwargs["privacy_status"], "public")
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["status"], "published")

    def test_no_explicit_public_selection_stays_private(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS", None)
            result, admin, config = self._run(
                dict(JOB), returned_privacy="private")
        self.assertTrue(result)
        self.assertEqual(
            config.upload_private_video.call_args.kwargs["privacy_status"], "private")
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["status"], "uploaded_private")

    def test_invalid_job_privacy_fails_before_upload(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS", None)
            result, admin, config = self._run({**JOB, "privacy_status": "everyone"})
        self.assertTrue(result)
        config.upload_private_video.assert_not_called()
        config.refresh_access_token.assert_not_called()
        # Definite pre-upload failure: job is finished as failed, not quarantined.
        self.assertFalse(admin.finish_shorts_upload.call_args.args[2])
        report = admin.record_publish_report.call_args.args[1]
        self.assertEqual(report["status"], "failed")

    def test_public_request_with_private_response_is_not_finalized(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS", None)
            result, admin, config = self._run(
                {**JOB, "privacy_status": "public"}, returned_privacy="private")
        self.assertTrue(result)
        admin.finish_shorts_upload.assert_not_called()

    def test_privacy_mismatch_is_not_finalized(self):
        import os
        from unittest.mock import patch as mock_patch
        with mock_patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NEXUS_HOSTED_UPLOAD_PRIVACY_STATUS", None)
            result, admin, config = self._run(
                {**JOB, "privacy_status": "unlisted"}, returned_privacy="private")
        self.assertTrue(result)
        admin.finish_shorts_upload.assert_not_called()

if __name__ == "__main__":
    unittest.main()
