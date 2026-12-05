import unittest

from platform_metadata import PLATFORM_DELIVERY_POLICIES, PLATFORM_LIMITS, build_platform_metadata


class PlatformMetadataTests(unittest.TestCase):
    def test_builds_bounded_metadata_for_all_destinations(self):
        for platform, limits in PLATFORM_LIMITS.items():
            with self.subTest(platform=platform):
                metadata = build_platform_metadata(platform, "  Sample   title  ", "A useful script. " * 1000)
                self.assertEqual(metadata["platform"], platform)
                self.assertLessEqual(len(metadata["title"]), limits["title"])
                self.assertLessEqual(len(metadata["caption"]), limits["caption"])
                self.assertTrue(metadata["caption"].endswith(" ".join(metadata["hashtags"])))
                self.assertTrue(metadata["review_required"])
                self.assertEqual(metadata["adapter_status"], PLATFORM_DELIVERY_POLICIES[platform]["adapter_status"])
                self.assertEqual(metadata["delivery_policy"], PLATFORM_DELIVERY_POLICIES[platform]["delivery_policy"])
                self.assertFalse(metadata["publish_authorized"])
                self.assertFalse(metadata["upload_authorized"])

    def test_rejects_unknown_platform_and_empty_content(self):
        with self.assertRaisesRegex(ValueError, "unsupported_platform"):
            build_platform_metadata("Unknown", "Title", "Script")
        with self.assertRaisesRegex(ValueError, "title_required"):
            build_platform_metadata("TikTok", " ", "Script")
        with self.assertRaisesRegex(ValueError, "script_required"):
            build_platform_metadata("TikTok", "Title", " ")


if __name__ == "__main__":
    unittest.main()
