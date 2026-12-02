import unittest

from tiktok_inbox_consent import (
    TIKTOK_INBOX_CONSENT_VERSION,
    TikTokInboxConsentError,
    build_tiktok_inbox_consent_snapshot,
)


BASE = {
    "variant_id": "55555555-5555-4555-8555-555555555555",
    "platform_id": "tiktok",
    "status": "approved",
    "locale": "en-US",
    "storage_key": "wsp_22222222-2222-4222-8222-222222222222/44444444-4444-4444-8444-444444444444/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.mp4",
    "metadata": {
        "content": {
            "title": "Creator workflow",
            "description": "A concise creator-first explanation.",
            "hashtags": ["AI", "#Creator"],
        }
    },
}


class TikTokInboxConsentSnapshotTests(unittest.TestCase):
    def test_snapshot_contains_editable_copy_and_media_digest(self):
        result = build_tiktok_inbox_consent_snapshot(BASE)
        self.assertEqual(result["title"], "Creator workflow")
        self.assertEqual(result["description"], "A concise creator-first explanation.")
        self.assertEqual(result["hashtags"], ["AI", "Creator"])
        self.assertEqual(result["consent_version"], TIKTOK_INBOX_CONSENT_VERSION)
        self.assertRegex(result["content_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(result["storage_key"], BASE["storage_key"])

    def test_any_content_or_media_change_changes_the_review_digest(self):
        original = build_tiktok_inbox_consent_snapshot(BASE)["content_sha256"]
        changed_copy = {
            **BASE,
            "metadata": {
                "content": {
                    **BASE["metadata"]["content"],
                    "description": "A changed description.",
                }
            },
        }
        changed_media = {**BASE, "storage_key": BASE["storage_key"].replace("a" * 32, "b" * 32)}
        self.assertNotEqual(original, build_tiktok_inbox_consent_snapshot(changed_copy)["content_sha256"])
        self.assertNotEqual(original, build_tiktok_inbox_consent_snapshot(changed_media)["content_sha256"])

    def test_destination_account_is_bound_to_consent_digest(self):
        first = build_tiktok_inbox_consent_snapshot(
            BASE, "66666666-6666-4666-8666-666666666666"
        )
        other = build_tiktok_inbox_consent_snapshot(
            BASE, "77777777-7777-4777-8777-777777777777"
        )
        self.assertNotEqual(first["content_sha256"], other["content_sha256"])
        self.assertEqual(first["destination_connection_id"], "66666666-6666-4666-8666-666666666666")

    def test_creator_edited_copy_is_bound_to_reviewed_digest(self):
        base = build_tiktok_inbox_consent_snapshot(
            BASE, "66666666-6666-4666-8666-666666666666"
        )
        edited = build_tiktok_inbox_consent_snapshot(
            BASE,
            "66666666-6666-4666-8666-666666666666",
            reviewed_copy={
                "title": "Edited creator title",
                "description": "Edited creator description.",
                "hashtags": ["NewTag"],
            },
        )
        self.assertNotEqual(base["content_sha256"], edited["content_sha256"])
        self.assertEqual(edited["title"], "Edited creator title")
        self.assertEqual(edited["hashtags"], ["NewTag"])

    def test_non_tiktok_or_unapproved_variant_is_rejected(self):
        with self.assertRaises(TikTokInboxConsentError):
            build_tiktok_inbox_consent_snapshot({**BASE, "platform_id": "youtube"})
        with self.assertRaises(TikTokInboxConsentError):
            build_tiktok_inbox_consent_snapshot({**BASE, "status": "review_pending"})

    def test_missing_title_and_malformed_hashtags_fail_closed(self):
        missing_title = {
            **BASE,
            "metadata": {"content": {"title": "", "description": "", "hashtags": []}},
        }
        malformed_tags = {
            **BASE,
            "metadata": {"content": {"title": "Title", "description": "", "hashtags": ["AI", 5]}},
        }
        with self.assertRaises(TikTokInboxConsentError):
            build_tiktok_inbox_consent_snapshot(missing_title)
        with self.assertRaises(TikTokInboxConsentError):
            build_tiktok_inbox_consent_snapshot(malformed_tags)
        empty_tag = {
            **BASE,
            "metadata": {"content": {"title": "Title", "description": "", "hashtags": ["#"]}},
        }
        with self.assertRaises(TikTokInboxConsentError):
            build_tiktok_inbox_consent_snapshot(empty_tag)


if __name__ == "__main__":
    unittest.main()
