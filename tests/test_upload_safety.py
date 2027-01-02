import unittest

from upload_safety import (
    classify_upload_response,
    evaluate_private_upload,
    parse_upload_result,
)


class UploadSafetyTests(unittest.TestCase):
    def test_confirms_only_private_video_with_id(self):
        self.assertEqual(
            classify_upload_response({"id": "abc123", "status": {"privacyStatus": "private"}}),
            ("private", "abc123", "private"),
        )

    def test_flags_non_private_or_missing_privacy_status(self):
        self.assertEqual(
            classify_upload_response({"id": "abc123", "status": {"privacyStatus": "public"}}),
            ("privacy_unverified", "abc123", "public"),
        )
        self.assertEqual(
            classify_upload_response({"id": "abc123", "status": {}}),
            ("privacy_unverified", "abc123", None),
        )

    def test_rejects_missing_video_id_and_invalid_payload(self):
        self.assertEqual(classify_upload_response({"status": {"privacyStatus": "private"}}),
                         ("missing_video_id", None, None))
        self.assertEqual(classify_upload_response({"id": "   ", "status": {"privacyStatus": "private"}}),
                         ("missing_video_id", None, None))
        self.assertEqual(classify_upload_response(None), ("invalid_response", None, None))
        self.assertEqual(classify_upload_response(["abc123"]), ("invalid_response", None, None))

    def test_provider_video_id_is_trimmed_before_it_is_recorded(self):
        self.assertEqual(
            classify_upload_response({"id": " abc123 ", "status": {"privacyStatus": "private"}}),
            ("private", "abc123", "private"),
        )

    def test_private_status_is_case_sensitive_and_never_assumed(self):
        self.assertEqual(
            classify_upload_response({"id": "abc123", "status": {"privacyStatus": "Private"}}),
            ("privacy_unverified", "abc123", "Private"),
        )
        self.assertEqual(
            classify_upload_response({"id": "abc123", "status": {"privacyStatus": "unlisted"}}),
            ("privacy_unverified", "abc123", "unlisted"),
        )


class ParseUploadResultTests(unittest.TestCase):
    def test_reads_provider_id_and_private_state_from_success_message(self):
        parsed = parse_upload_result(
            "비공개 업로드 성공! 영상 ID: abc123 👉 https://www.youtube.com/watch?v=abc123"
        )
        self.assertEqual(parsed["video_id"], "abc123")
        self.assertEqual(parsed["privacy_status"], "private")
        self.assertFalse(parsed["privacy_unverified"])
        self.assertEqual(parsed["outcome"], "private")

    def test_success_message_without_video_id_is_not_confirmed(self):
        parsed = parse_upload_result("비공개 업로드 성공! 영상 ID: ")
        self.assertIsNone(parsed["video_id"])
        self.assertEqual(parsed["outcome"], "missing_video_id")
        # A non-ID token (such as the arrow that follows the real message) is not a provider ID.
        garbage = parse_upload_result("비공개 업로드 성공! 영상 ID: 👉 https://www.youtube.com/watch?v=")
        self.assertIsNone(garbage["video_id"])
        self.assertEqual(garbage["outcome"], "missing_video_id")
        self.assertFalse(evaluate_private_upload(True, "비공개 업로드 성공! 영상 ID: 👉")["ok"])

    def test_unverified_privacy_message_keeps_reported_state(self):
        parsed = parse_upload_result("UPLOAD_CREATED_PRIVACY_UNVERIFIED:video987:public")
        self.assertEqual(parsed["video_id"], "video987")
        self.assertEqual(parsed["privacy_status"], "public")
        self.assertTrue(parsed["privacy_unverified"])

    def test_unverified_message_with_unknown_or_odd_values_stays_unknown(self):
        for message in (
            "UPLOAD_CREATED_PRIVACY_UNVERIFIED:unknown:unknown",
            "UPLOAD_CREATED_PRIVACY_UNVERIFIED:",
            "UPLOAD_CREATED_PRIVACY_UNVERIFIED:video987:archived",
        ):
            parsed = parse_upload_result(message)
            self.assertTrue(parsed["privacy_unverified"])
            self.assertEqual(parsed["privacy_status"], "unknown")
        self.assertIsNone(parse_upload_result("UPLOAD_CREATED_PRIVACY_UNVERIFIED:unknown:unknown")["video_id"])

    def test_uncertain_and_unrecognized_messages_never_report_private(self):
        uncertain = parse_upload_result("UPLOAD_RESULT_UNCERTAIN:TimeoutError")
        self.assertEqual(uncertain["outcome"], "uncertain")
        self.assertIsNone(uncertain["video_id"])
        self.assertEqual(uncertain["privacy_status"], "unknown")
        self.assertTrue(uncertain["privacy_unverified"])
        failed = parse_upload_result("YOUTUBE_UPLOAD_FAILED: RuntimeError: boom")
        self.assertEqual(failed["outcome"], "unrecognized")
        self.assertIsNone(failed["privacy_status"])
        self.assertFalse(failed["privacy_unverified"])
        self.assertEqual(parse_upload_result(None)["outcome"], "invalid_message")


class EvaluatePrivateUploadTests(unittest.TestCase):
    def test_confirmed_private_upload_is_complete(self):
        verdict = evaluate_private_upload(
            True, "비공개 업로드 성공! 영상 ID: abc123 👉 https://www.youtube.com/watch?v=abc123"
        )
        self.assertTrue(verdict["ok"])
        self.assertEqual(verdict["video_id"], "abc123")
        self.assertEqual(verdict["privacy_status"], "private")
        self.assertFalse(verdict["privacy_unverified"])

    def test_success_without_confirmed_private_state_is_downgraded_and_quarantined(self):
        verdict = evaluate_private_upload(True, "upload succeeded")
        self.assertFalse(verdict["ok"])
        self.assertTrue(verdict["privacy_unverified"])
        self.assertEqual(verdict["privacy_status"], "unknown")
        self.assertIsNone(verdict["video_id"])
        self.assertEqual(verdict["message"], "UPLOAD_CREATED_PRIVACY_UNVERIFIED:unknown:unknown")

    def test_hard_failure_stays_retryable(self):
        verdict = evaluate_private_upload(False, "YOUTUBE_UPLOAD_FAILED: RuntimeError: boom")
        self.assertFalse(verdict["ok"])
        self.assertFalse(verdict["privacy_unverified"])
        self.assertIsNone(verdict["video_id"])
        self.assertEqual(verdict["message"], "YOUTUBE_UPLOAD_FAILED: RuntimeError: boom")

    def test_uncertain_provider_response_is_quarantined(self):
        verdict = evaluate_private_upload(False, "UPLOAD_RESULT_UNCERTAIN:TimeoutError")
        self.assertFalse(verdict["ok"])
        self.assertTrue(verdict["privacy_unverified"])
        self.assertEqual(verdict["privacy_status"], "unknown")



class UnlistedUploadSafetyTests(unittest.TestCase):
    def test_unlisted_confirmed_only_when_expected(self):
        response = {"id": "abc123", "status": {"privacyStatus": "unlisted"}}
        self.assertEqual(classify_upload_response(response, expected_privacy="unlisted"),
                         ("unlisted", "abc123", "unlisted"))
        self.assertEqual(classify_upload_response(response),
                         ("privacy_unverified", "abc123", "unlisted"))
        private = {"id": "abc123", "status": {"privacyStatus": "private"}}
        self.assertEqual(classify_upload_response(private, expected_privacy="unlisted"),
                         ("privacy_unverified", "abc123", "private"))

    def test_public_expectation_is_rejected(self):
        with self.assertRaises(ValueError):
            classify_upload_response(
                {"id": "abc123", "status": {"privacyStatus": "public"}},
                expected_privacy="public")

    def test_unlisted_success_message_parses_and_evaluates(self):
        message = "일부 공개 업로드 성공! 영상 ID: abc123 👉 https://www.youtube.com/watch?v=abc123"
        parsed = parse_upload_result(message)
        self.assertEqual(parsed["privacy_status"], "unlisted")
        self.assertEqual(parsed["outcome"], "unlisted")
        self.assertTrue(evaluate_private_upload(True, message, expected_privacy="unlisted")["ok"])
        self.assertFalse(evaluate_private_upload(True, message)["ok"])

if __name__ == "__main__":
    unittest.main()
