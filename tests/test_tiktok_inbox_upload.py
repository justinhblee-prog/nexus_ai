import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from tiktok_inbox_upload import (
    TikTokPublishError,
    TIKTOK_INBOX_INIT_URL,
    upload_video_to_inbox,
)


class TikTokInboxUploadTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.video = Path(self.folder.name) / "clip.mp4"
        self.video.write_bytes(b"nexus-video")
        self.init = Mock(return_value=Mock(status_code=200))
        self.init.return_value.json.return_value = {
            "data": {
                "publish_id": "v_inbox_file~v2.test",
                "upload_url": "https://open-upload.tiktokapis.com/video/?upload_id=1&upload_token=opaque",
            },
            "error": {"code": "ok"},
        }
        self.put = Mock(return_value=Mock(status_code=201))

    def tearDown(self):
        self.folder.cleanup()

    def test_uploads_to_inbox_and_never_claims_publication(self):
        result = upload_video_to_inbox(
            "access-token",
            str(self.video),
            granted_scopes="user.info.basic video.upload",
            http_post=self.init,
            http_put=self.put,
        )
        self.assertEqual(self.init.call_args.args[0], TIKTOK_INBOX_INIT_URL)
        self.assertEqual(self.init.call_args.kwargs["json"]["source_info"]["source"], "FILE_UPLOAD")
        self.assertEqual(self.put.call_count, 1)
        self.assertFalse(self.init.call_args.kwargs["allow_redirects"])
        self.assertFalse(self.put.call_args.kwargs["allow_redirects"])
        self.assertEqual(self.put.call_args.kwargs["headers"]["Content-Range"], "bytes 0-10/11")
        self.assertEqual(result["status"], "uploaded_to_inbox")
        self.assertTrue(result["requires_creator_action"])
        self.assertFalse(result["publicly_published"])

    def test_missing_video_upload_scope_fails_before_network(self):
        with self.assertRaisesRegex(TikTokPublishError, "video.upload scope"):
            upload_video_to_inbox(
                "access-token",
                str(self.video),
                granted_scopes="user.info.basic",
                http_post=self.init,
                http_put=self.put,
            )
        self.init.assert_not_called()
        self.put.assert_not_called()

    def test_untrusted_upload_url_is_rejected_before_put(self):
        self.init.return_value.json.return_value["data"]["upload_url"] = "https://evil.example/upload?token=x"
        with self.assertRaisesRegex(TikTokPublishError, "untrusted upload URL"):
            upload_video_to_inbox(
                "access-token",
                str(self.video),
                granted_scopes=["video.upload"],
                http_post=self.init,
                http_put=self.put,
            )
        self.put.assert_not_called()

    def test_nonstandard_upload_port_is_rejected(self):
        self.init.return_value.json.return_value["data"]["upload_url"] = (
            "https://open-upload.tiktokapis.com:444/video/?token=x"
        )
        with self.assertRaisesRegex(TikTokPublishError, "untrusted upload URL"):
            upload_video_to_inbox(
                "access-token",
                str(self.video),
                granted_scopes=["video.upload"],
                http_post=self.init,
                http_put=self.put,
            )
        self.put.assert_not_called()

    def test_provider_error_is_not_treated_as_success(self):
        self.init.return_value.json.return_value = {"error": {"code": "scope_not_authorized"}}
        with self.assertRaisesRegex(TikTokPublishError, "scope_not_authorized"):
            upload_video_to_inbox(
                "access-token",
                str(self.video),
                granted_scopes=["video.upload"],
                http_post=self.init,
                http_put=self.put,
            )
        self.put.assert_not_called()

    def test_non_mp4_file_is_rejected(self):
        other = Path(self.folder.name) / "clip.mov"
        other.write_bytes(b"video")
        with self.assertRaisesRegex(TikTokPublishError, "MP4"):
            upload_video_to_inbox(
                "access-token",
                str(other),
                granted_scopes=["video.upload"],
                http_post=self.init,
                http_put=self.put,
            )
        self.init.assert_not_called()

    def test_chunked_upload_tracks_exact_byte_ranges(self):
        size = 64 * 1024 * 1024 + 9
        with open(self.video, "wb") as handle:
            handle.truncate(size)
        self.put.side_effect = [Mock(status_code=206), Mock(status_code=201)]
        chunk = 32 * 1024 * 1024
        result = upload_video_to_inbox(
            "access-token",
            str(self.video),
            granted_scopes=["video.upload"],
            http_post=self.init,
            http_put=self.put,
            chunk_size=chunk,
        )
        calls = self.put.call_args_list
        self.assertEqual(calls[0].kwargs["headers"]["Content-Range"], f"bytes 0-{chunk - 1}/{size}")
        self.assertEqual(calls[1].kwargs["headers"]["Content-Range"], f"bytes {chunk}-{size - 1}/{size}")
        self.assertEqual(len(calls[1].kwargs["data"]), chunk + 9)
        self.assertEqual(result["uploaded_bytes"], size)

    def test_invalid_chunk_size_is_rejected(self):
        with self.assertRaisesRegex(TikTokPublishError, "positive integer"):
            upload_video_to_inbox(
                "token",
                str(self.video),
                granted_scopes=["video.upload"],
                http_post=self.init,
                http_put=self.put,
                chunk_size=0,
            )
        self.init.assert_not_called()

    def test_maximum_video_size_matches_tiktok_provider_limit(self):
        from tiktok_inbox_upload import MAX_VIDEO_BYTES

        self.assertEqual(MAX_VIDEO_BYTES, 4 * 1024 * 1024 * 1024)

    def test_empty_token_or_missing_file_is_rejected(self):
        with self.assertRaisesRegex(TikTokPublishError, "access token"):
            upload_video_to_inbox("", str(self.video), granted_scopes=["video.upload"])
        with self.assertRaisesRegex(TikTokPublishError, "file is missing"):
            upload_video_to_inbox("token", str(self.video) + ".missing", granted_scopes=["video.upload"])

    def test_hosted_media_uses_pull_from_url_under_verified_prefix(self):
        from tiktok_inbox_upload import upload_video_to_inbox_from_url

        response = Mock(status_code=200)
        response.json.return_value = {"data": {"publish_id": "v_inbox_hosted~test"}, "error": {"code": "ok"}}
        post = Mock(return_value=response)
        result = upload_video_to_inbox_from_url(
            "access-token",
            "https://media.example.test/nexus/tenant/video.mp4?sig=opaque",
            verified_url_prefix="https://media.example.test/nexus/tenant/",
            granted_scopes=["video.upload"],
            http_post=post,
        )
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["source_info"]["source"], "PULL_FROM_URL")
        self.assertEqual(
            payload["source_info"]["video_url"], "https://media.example.test/nexus/tenant/video.mp4?sig=opaque"
        )
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        self.assertEqual(result["status"], "upload_initiated")
        self.assertTrue(result["requires_creator_action"])
        self.assertFalse(result["publicly_published"])

    def test_hosted_media_rejects_unverified_host_and_path_before_network(self):
        from tiktok_inbox_upload import upload_video_to_inbox_from_url

        post = Mock()
        for url in (
            "https://evil.example/nexus/video.mp4",
            "https://media.example.test/nexus-evil/video.mp4",
            "http://media.example.test/nexus/video.mp4",
            "https://user@media.example.test/nexus/video.mp4",
            "https://media.example.test:444/nexus/video.mp4",
        ):
            with self.subTest(url=url), self.assertRaises(TikTokPublishError):
                upload_video_to_inbox_from_url(
                    "token",
                    url,
                    verified_url_prefix="https://media.example.test/nexus",
                    granted_scopes=["video.upload"],
                    http_post=post,
                )
        post.assert_not_called()

    def test_hosted_media_requires_video_upload_scope_and_verified_prefix(self):
        from tiktok_inbox_upload import upload_video_to_inbox_from_url

        post = Mock()
        with self.assertRaisesRegex(TikTokPublishError, "video.upload scope"):
            upload_video_to_inbox_from_url(
                "token",
                "https://media.example.test/nexus/v.mp4",
                verified_url_prefix="https://media.example.test/nexus",
                granted_scopes=["user.info.basic"],
                http_post=post,
            )
        with self.assertRaisesRegex(TikTokPublishError, "verified URL prefix"):
            upload_video_to_inbox_from_url(
                "token",
                "https://media.example.test/nexus/v.mp4",
                verified_url_prefix="",
                granted_scopes=["video.upload"],
                http_post=post,
            )
        post.assert_not_called()

    def test_hosted_media_missing_publish_id_fails_closed(self):
        from tiktok_inbox_upload import upload_video_to_inbox_from_url

        response = Mock(status_code=200)
        response.json.return_value = {"data": {}, "error": {"code": "ok"}}
        with self.assertRaisesRegex(TikTokPublishError, "omitted publish_id"):
            upload_video_to_inbox_from_url(
                "token",
                "https://media.example.test/nexus/v.mp4",
                verified_url_prefix="https://media.example.test/nexus",
                granted_scopes=["video.upload"],
                http_post=Mock(return_value=response),
            )

    def test_status_fetch_returns_inbox_state_without_assuming_public_post(self):
        from tiktok_inbox_upload import fetch_inbox_upload_status, TIKTOK_STATUS_FETCH_URL

        response = Mock(status_code=200)
        response.json.return_value = {
            "data": {"status": "SEND_TO_USER_INBOX", "publicaly_available_post_id": []},
            "error": {"code": "ok"},
        }
        post = Mock(return_value=response)
        result = fetch_inbox_upload_status("token", "publish-123", granted_scopes=["video.upload"], http_post=post)
        self.assertEqual(post.call_args.args[0], TIKTOK_STATUS_FETCH_URL)
        self.assertEqual(post.call_args.kwargs["json"], {"publish_id": "publish-123"})
        self.assertEqual(result["status"], "SEND_TO_USER_INBOX")
        self.assertTrue(result["creator_action_required"])
        self.assertFalse(result["publicly_published"])

    def test_status_fetch_rejects_unknown_status_and_invalid_publish_id(self):
        from tiktok_inbox_upload import fetch_inbox_upload_status

        response = Mock(status_code=200)
        response.json.return_value = {"data": {"status": "SOME_UNKNOWN_STATE"}, "error": {"code": "ok"}}
        post = Mock(return_value=response)
        with self.assertRaisesRegex(TikTokPublishError, "unknown inbox upload status"):
            fetch_inbox_upload_status("token", "publish-123", granted_scopes=["video.upload"], http_post=post)
        with self.assertRaisesRegex(TikTokPublishError, "publish_id is invalid"):
            fetch_inbox_upload_status("token", "", granted_scopes=["video.upload"], http_post=post)

    def test_status_fetch_recognizes_public_post_only_when_provider_returns_post_id(self):
        from tiktok_inbox_upload import fetch_inbox_upload_status

        response = Mock(status_code=200)
        response.json.return_value = {
            "data": {"status": "PUBLISH_COMPLETE", "publicaly_available_post_id": ["987654"]},
            "error": {"code": "ok"},
        }
        result = fetch_inbox_upload_status(
            "token", "publish-123", granted_scopes=["video.upload"], http_post=Mock(return_value=response)
        )
        self.assertTrue(result["publicly_published"])
        self.assertEqual(result["publicly_available_post_ids"], ["987654"])

    def test_status_fetch_does_not_treat_empty_post_id_as_publication(self):
        from tiktok_inbox_upload import fetch_inbox_upload_status

        response = Mock(status_code=200)
        response.json.return_value = {
            "data": {"status": "PUBLISH_COMPLETE", "publicaly_available_post_id": ["", None]},
            "error": {"code": "ok"},
        }
        result = fetch_inbox_upload_status(
            "token",
            "publish-123",
            granted_scopes=["video.upload"],
            http_post=Mock(return_value=response),
        )
        self.assertFalse(result["publicly_published"])
        self.assertEqual(result["publicly_available_post_ids"], [])

    def test_status_fetch_rejects_overlong_publish_id_before_network(self):
        from tiktok_inbox_upload import fetch_inbox_upload_status

        post = Mock()
        with self.assertRaisesRegex(TikTokPublishError, "publish_id is invalid"):
            fetch_inbox_upload_status("token", "x" * 65, granted_scopes=["video.upload"], http_post=post)
        post.assert_not_called()

    def test_status_fetch_rejects_non_object_data_payload(self):
        from tiktok_inbox_upload import fetch_inbox_upload_status

        response = Mock(status_code=200)
        response.json.return_value = {"data": ["unexpected"], "error": {"code": "ok"}}
        with self.assertRaisesRegex(TikTokPublishError, "invalid inbox status data"):
            fetch_inbox_upload_status(
                "token", "publish-123", granted_scopes=["video.upload"], http_post=Mock(return_value=response)
            )

    def test_status_fetch_requires_video_upload_scope_before_network(self):
        from tiktok_inbox_upload import fetch_inbox_upload_status

        post = Mock()
        with self.assertRaisesRegex(TikTokPublishError, "video.upload scope"):
            fetch_inbox_upload_status("token", "publish-123", granted_scopes=["user.info.basic"], http_post=post)
        post.assert_not_called()

    def test_hosted_media_rejects_non_object_data_and_error_payloads(self):
        from tiktok_inbox_upload import upload_video_to_inbox_from_url

        for payload, expected in (
            ({"data": ["invalid"], "error": {"code": "ok"}}, "invalid hosted-media inbox data"),
            (
                {"data": {"publish_id": "p"}, "error": ["invalid"]},
                "invalid hosted-media inbox initialization error data",
            ),
        ):
            response = Mock(status_code=200)
            response.json.return_value = payload
            with self.subTest(payload=payload), self.assertRaisesRegex(TikTokPublishError, expected):
                upload_video_to_inbox_from_url(
                    "token",
                    "https://media.example.test/nexus/v.mp4",
                    verified_url_prefix="https://media.example.test/nexus",
                    granted_scopes=["video.upload"],
                    http_post=Mock(return_value=response),
                )


if __name__ == "__main__":
    unittest.main()
