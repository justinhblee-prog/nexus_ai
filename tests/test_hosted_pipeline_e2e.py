import os
import tempfile
import unittest
from unittest.mock import Mock

from hosted_upload_worker import process_one_upload
from hosted_worker import process_one_job


class PipelineAdmin:
    """Small in-memory admin contract for a complete render -> review -> private upload cycle."""

    def __init__(self):
        self.job = {
            "job_id": "22222222-2222-4222-8222-222222222222",
            "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "channel_id": "33333333-3333-4333-8333-333333333333",
            "connection_id": "44444444-4444-4444-8444-444444444444",
            "provider_channel_id": "UC_NEXUS_TEST",
            "created_by": "11111111-1111-4111-8111-111111111111",
            "topic": "NEXUS end-to-end workflow",
            "title": "",
            "script": "",
            "channel_name": "NEXUS Test Channel",
            "persona": "전문가 톤",
            "stage": "queued",
            "approval_status": "pending",
            "privacy_status": "private",
            "output_storage_key": None,
            "provider_video_id": None,
            "render_lease": "render-lease",
            "upload_lease": "upload-lease",
        }
        self.storage = {}
        self.assets = []
        self.events = []

    def claim_next_shorts_job(self, worker_id, lease_seconds, max_attempts):
        if self.job["stage"] != "queued":
            return None
        self.job["stage"] = "rendering"
        return {**self.job, "lease_token": self.job["render_lease"]}

    def heartbeat_shorts_job(self, job_id, lease_token, lease_seconds):
        return (
            job_id == self.job["job_id"]
            and lease_token == self.job["render_lease"]
            and self.job["stage"] == "rendering"
        )

    def list_job_platform_variants(self, job_id, workspace_id):
        # Legacy single-channel fixtures intentionally exercise the no-derivative path.
        return []

    def upload_storage_object(self, key, content, content_type):
        self.storage[key] = bytes(content)
        self.events.append(("rendered_storage_upload", content_type))

    def get_job_creator(self, job_id, workspace_id):
        if job_id == self.job["job_id"] and workspace_id == self.job["workspace_id"]:
            return self.job["created_by"]
        return None

    def create_asset(self, payload):
        self.assets.append(dict(payload))
        return [{"asset_id": "asset-rendered-1"}]

    def finish_shorts_job(self, job_id, lease_token, success, **kwargs):
        if job_id != self.job["job_id"] or lease_token != self.job["render_lease"]:
            return "lease_lost"
        if success:
            self.job.update(
                {
                    "stage": "review_pending",
                    "approval_status": "pending",
                    "output_storage_key": kwargs["output_storage_key"],
                    "title": kwargs["title"],
                    "script": kwargs["script"],
                }
            )
            self.events.append(("rendered", "review_pending"))
            return "review_pending"
        self.job["stage"] = "failed"
        self.events.append(("render_failed", kwargs.get("error")))
        return "failed"

    def approve_for_test(self):
        if self.job["stage"] != "review_pending" or self.job["approval_status"] != "pending":
            raise AssertionError("Only a rendered review-pending job can be approved")
        self.job.update({"stage": "approved", "approval_status": "approved"})
        self.events.append(("human_approved", "approved"))

    def claim_next_approved_shorts_job(self, worker_id, lease_seconds, max_attempts, daily_limit):
        if self.job["stage"] != "approved" or self.job["approval_status"] != "approved":
            return None
        self.job["stage"] = "uploading"
        return {**self.job, "lease_token": self.job["upload_lease"]}

    def heartbeat_shorts_upload_job(self, job_id, lease_token, lease_seconds):
        return (
            job_id == self.job["job_id"]
            and lease_token == self.job["upload_lease"]
            and self.job["stage"] == "uploading"
        )

    def get_credential(self, connection_id):
        if connection_id != self.job["connection_id"]:
            return None
        return {"encrypted_refresh_token_hex": "aabb", "encryption_key_version": "v1"}

    def download_storage_object(self, key):
        return self.storage[key]

    def record_shorts_upload_video_id(self, job_id, lease_token, video_id, channel_id, privacy_status):
        if (
            job_id != self.job["job_id"]
            or lease_token != self.job["upload_lease"]
            or channel_id != self.job["provider_channel_id"]
            or privacy_status != "private"
        ):
            return False
        self.job["provider_video_id"] = video_id
        self.job["privacy_status"] = privacy_status
        self.events.append(("provider_video_recorded", video_id))
        return True

    def finish_shorts_upload(self, job_id, lease_token, success, **kwargs):
        if job_id != self.job["job_id"] or lease_token != self.job["upload_lease"]:
            return "lease_lost"
        if success:
            self.job.update(
                {
                    "stage": "published",
                    "provider_video_id": kwargs["video_id"],
                    "privacy_status": "private",
                }
            )
            self.events.append(("uploaded", "private"))
            return "published"
        self.job["stage"] = "approved"
        self.events.append(("upload_failed", kwargs.get("error")))
        return "approved"


class HostedPipelineEndToEndTests(unittest.TestCase):
    def test_job_moves_through_render_qa_human_approval_and_private_upload(self):
        admin = PipelineAdmin()
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 4096)
            rendered_path = handle.name
        renderer = Mock(return_value=(rendered_path, "NEXUS generated title", "NEXUS generated script"))
        validator = Mock(return_value={"ok": True, "errors": []})

        try:
            rendered = process_one_job(
                admin,
                "pipeline-render-test",
                renderer=renderer,
                validator=validator,
                lease_seconds=60,
            )
        finally:
            if os.path.exists(rendered_path):
                os.remove(rendered_path)

        self.assertTrue(rendered)
        self.assertEqual(admin.job["stage"], "review_pending")
        self.assertEqual(admin.job["approval_status"], "pending")
        self.assertEqual(admin.job["privacy_status"], "private")
        self.assertIsNotNone(admin.job["output_storage_key"])
        self.assertEqual(len(admin.assets), 1)
        self.assertGreater(len(admin.storage[admin.job["output_storage_key"]]), 1024)
        renderer.assert_called_once()
        self.assertEqual(renderer.call_args.kwargs["openai_key"], "")

        oauth_factory = Mock()
        self.assertFalse(process_one_upload(admin, "pipeline-upload-test", oauth_config_factory=oauth_factory))
        oauth_factory.assert_not_called()
        self.assertEqual(admin.job["stage"], "review_pending")

        admin.approve_for_test()
        config = Mock()
        config.refresh_access_token.return_value = "fresh-access-token"
        config.upload_private_video.return_value = {
            "video_id": "youtube-private-video-1",
            "channel_id": "UC_NEXUS_TEST",
            "privacy_status": "private",
        }
        uploaded = process_one_upload(
            admin,
            "pipeline-upload-test",
            oauth_config_factory=lambda: config,
            decrypt_token=lambda ciphertext, version: "decrypted-refresh-token",
            lease_seconds=60,
        )

        self.assertTrue(uploaded)
        self.assertEqual(admin.job["stage"], "published")
        self.assertEqual(admin.job["approval_status"], "approved")
        self.assertEqual(admin.job["privacy_status"], "private")
        self.assertEqual(admin.job["provider_video_id"], "youtube-private-video-1")
        config.refresh_access_token.assert_called_once_with("decrypted-refresh-token")
        config.upload_private_video.assert_called_once()
        self.assertEqual(config.upload_private_video.call_args.args[4], "UC_NEXUS_TEST")
        self.assertEqual(
            admin.events,
            [
                ("rendered_storage_upload", "video/mp4"),
                ("rendered", "review_pending"),
                ("human_approved", "approved"),
                ("provider_video_recorded", "youtube-private-video-1"),
                ("uploaded", "private"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
