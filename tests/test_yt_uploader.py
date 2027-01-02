import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

try:
    import yt_uploader
    from oauth_config import UPLOAD_SCOPES
except ModuleNotFoundError as exc:  # lightweight CI installs omit the Google SDKs
    raise unittest.SkipTest(f"yt_uploader runtime dependency missing: {exc}") from exc


class _FakeCreds:
    def __init__(self, scopes=None, expired=False, refresh_token="refresh-token"):
        self._scopes = list(UPLOAD_SCOPES if scopes is None else scopes)
        self.expired = expired
        self.refresh_token = refresh_token
        self.refresh_calls = 0
        self.saved = []

    def has_scopes(self, scopes):
        return all(scope in self._scopes for scope in scopes)

    def refresh(self, request):
        self.refresh_calls += 1
        self.expired = False

    def to_json(self):
        return "{}"


class _FakeRequest:
    def __init__(self, response=None, error=None):
        self._response = response
        self._error = error

    def execute(self):
        if self._error is not None:
            raise self._error
        return self._response


class _FakeInsert:
    def __init__(self, journal, response, error):
        self.journal = journal
        self.response = response
        self.error = error

    def insert(self, **kwargs):
        self.journal.append(kwargs)
        return _FakeRequest(self.response, self.error)


class _FakeYouTube:
    def __init__(self, journal, response=None, error=None):
        self._insert = _FakeInsert(journal, response, error)

    def videos(self):
        return self._insert


class YtUploaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_cwd = os.getcwd()
        os.chdir(self.temp.name)
        os.makedirs("tokens", exist_ok=True)
        os.makedirs("output", exist_ok=True)
        self.video_path = os.path.join("output", "sample.mp4")
        with open(self.video_path, "wb") as handle:
            handle.write(b"x" * 2048)
        self.journal = []
        self.creds = _FakeCreds()

    def tearDown(self):
        os.chdir(self.previous_cwd)
        self.temp.cleanup()

    def _token_file(self, channel="Future Leak"):
        path = os.path.join("tokens", f"yt_token_{channel.replace(' ', '')}.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{}")
        return path

    def _upload(self, response=None, error=None, creds=None):
        youtube = _FakeYouTube(self.journal, response=response, error=error)
        with patch.object(yt_uploader.Credentials, "from_authorized_user_file",
                          return_value=creds or self.creds), \
             patch.object(yt_uploader, "build", return_value=youtube) as build, \
             patch.object(yt_uploader, "MediaFileUpload", return_value=object()) as media:
            result = yt_uploader.upload_to_youtube("Future Leak", self.video_path, "제목")
        return result, build, media

    def test_missing_channel_token_requires_authorization(self):
        result, build, media = self._upload()
        self.assertEqual(result, (False, "NEED_AUTH"))
        build.assert_not_called()
        media.assert_not_called()

    def test_missing_video_file_is_reported_before_any_provider_call(self):
        self._token_file()
        result = yt_uploader.upload_to_youtube("Future Leak", "output/missing.mp4", "제목")
        self.assertFalse(result[0])
        self.assertTrue(result[1].startswith("VIDEO_NOT_FOUND:"))

    def test_token_without_upload_scope_requires_authorization(self):
        self._token_file()
        creds = _FakeCreds(scopes=["https://www.googleapis.com/auth/yt-analytics.readonly"])
        result, build, _ = self._upload(creds=creds)
        self.assertEqual(result, (False, "NEED_AUTH"))
        build.assert_not_called()

    def test_expired_token_without_refresh_token_requires_authorization(self):
        self._token_file()
        result, build, _ = self._upload(creds=_FakeCreds(expired=True, refresh_token=None))
        self.assertEqual(result, (False, "NEED_AUTH"))
        build.assert_not_called()

    def test_confirmed_private_upload_returns_provider_video_id(self):
        self._token_file()
        result, build, media = self._upload(
            response={"id": "abc123", "status": {"privacyStatus": "private"}}
        )
        self.assertTrue(result[0])
        self.assertIn("영상 ID: abc123", result[1])
        build.assert_called_once()
        media.assert_called_once()
        body = self.journal[0]["body"]
        self.assertEqual(body["status"]["privacyStatus"], "private")
        self.assertEqual(self.journal[0]["part"], "snippet,status")

    def test_upload_never_requests_public_visibility_and_truncates_title(self):
        self._token_file()
        self._upload(response={"id": "abc123", "status": {"privacyStatus": "private"}})
        body = self.journal[0]["body"]
        self.assertEqual(body["status"]["privacyStatus"], "private")
        self.assertNotIn("public", str(body).lower())
        youtube = _FakeYouTube(self.journal, response={"id": "abc124", "status": {"privacyStatus": "private"}})
        with patch.object(yt_uploader.Credentials, "from_authorized_user_file", return_value=self.creds), \
             patch.object(yt_uploader, "build", return_value=youtube), \
             patch.object(yt_uploader, "MediaFileUpload", return_value=object()):
            result = yt_uploader.upload_to_youtube("Future Leak", self.video_path, "가" * 250)
        self.assertTrue(result[0])
        self.assertEqual(len(self.journal[-1]["body"]["snippet"]["title"]), 100)

    def test_public_or_unstated_privacy_is_never_reported_as_success(self):
        self._token_file()
        result, _, _ = self._upload(response={"id": "abc123", "status": {"privacyStatus": "public"}})
        self.assertFalse(result[0])
        self.assertEqual(result[1], "UPLOAD_CREATED_PRIVACY_UNVERIFIED:abc123:public")
        result, _, _ = self._upload(response={"id": "abc123", "status": {}})
        self.assertFalse(result[0])
        self.assertEqual(result[1], "UPLOAD_CREATED_PRIVACY_UNVERIFIED:abc123:privacy_unverified")

    def test_response_without_video_id_is_not_trusted(self):
        self._token_file()
        result, _, _ = self._upload(response={"status": {"privacyStatus": "private"}})
        self.assertFalse(result[0])
        self.assertEqual(result[1], "UPLOAD_CREATED_PRIVACY_UNVERIFIED:unknown:missing_video_id")

    def test_non_dict_provider_response_is_quarantined(self):
        self._token_file()
        result, _, _ = self._upload(response=None)
        self.assertFalse(result[0])
        self.assertEqual(result[1], "UPLOAD_CREATED_PRIVACY_UNVERIFIED:unknown:invalid_response")

    def test_transport_failure_after_transfer_is_reported_as_uncertain(self):
        self._token_file()
        result, _, _ = self._upload(error=TimeoutError("socket timeout"))
        self.assertFalse(result[0])
        self.assertEqual(result[1], "UPLOAD_RESULT_UNCERTAIN:TimeoutError")

    def test_failure_before_transfer_is_retryable(self):
        self._token_file()
        with patch.object(yt_uploader.Credentials, "from_authorized_user_file", return_value=self.creds), \
             patch.object(yt_uploader, "build", side_effect=RuntimeError("discovery failed")):
            result = yt_uploader.upload_to_youtube("Future Leak", self.video_path, "제목")
        self.assertFalse(result[0])
        self.assertTrue(result[1].startswith("YOUTUBE_UPLOAD_FAILED: RuntimeError:"))



class UnlistedLocalUploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_cwd = os.getcwd()
        os.chdir(self.temp.name)
        os.makedirs("tokens", exist_ok=True)
        os.makedirs("output", exist_ok=True)
        self.video_path = os.path.join("output", "sample.mp4")
        with open(self.video_path, "wb") as handle:
            handle.write(b"x" * 2048)
        self.journal = []
        self.creds = _FakeCreds()
        path = os.path.join("tokens", "yt_token_FutureLeak.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{}")

    def tearDown(self):
        os.chdir(self.previous_cwd)
        self.temp.cleanup()

    def _upload(self, privacy_status, returned):
        youtube = _FakeYouTube(
            self.journal,
            response={"id": "abc123", "status": {"privacyStatus": returned}})
        with patch.object(yt_uploader.Credentials, "from_authorized_user_file",
                          return_value=self.creds), \
             patch.object(yt_uploader, "build", return_value=youtube) as build, \
             patch.object(yt_uploader, "MediaFileUpload", return_value=object()):
            result = yt_uploader.upload_to_youtube(
                "Future Leak", self.video_path, "제목",
                privacy_status=privacy_status)
        return result, build

    def test_unlisted_local_upload(self):
        result, _build = self._upload("unlisted", "unlisted")
        self.assertTrue(result[0])
        self.assertIn("일부 공개 업로드 성공!", result[1])
        self.assertEqual(self.journal[0]["body"]["status"]["privacyStatus"], "unlisted")

    def test_public_local_upload_is_rejected_before_provider(self):
        result, build = self._upload("public", "public")
        self.assertFalse(result[0])
        self.assertTrue(result[1].startswith("INVALID_PRIVACY_STATUS:"))
        build.assert_not_called()

    def test_unlisted_request_with_private_response_is_unverified(self):
        result, _build = self._upload("unlisted", "private")
        self.assertFalse(result[0])
        self.assertEqual(
            result[1], "UPLOAD_CREATED_PRIVACY_UNVERIFIED:abc123:private")

if __name__ == "__main__":
    unittest.main()
