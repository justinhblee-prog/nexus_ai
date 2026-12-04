import unittest

from platform_delivery_preflight import (
    PLANS,
    build_delivery_preflight,
    evaluate_delivery_readiness,
)


class PlatformDeliveryPreflightTests(unittest.TestCase):
    def test_instagram_reels_plan_requires_public_https_media_url(self):
        with self.assertRaisesRegex(ValueError, "instagram_requires_public_https_video_url"):
            build_delivery_preflight(
                "Instagram Reels",
                title="Title",
                caption="Caption",
                media_path="output/reel.mp4",
                destination_id="ig-user",
                api_version="v27.0",
                media_url="http://localhost/reel.mp4",
            )
        plan = build_delivery_preflight(
            "Instagram Reels",
            title="Title",
            caption="Caption",
            media_path="output/reel.mp4",
            destination_id="ig-user",
            api_version="v27.0",
            media_url="https://cdn.example/reel.mp4",
            human_approved=True,
        )
        self.assertEqual(plan["stages"], PLANS["Instagram Reels"]["stages"])
        self.assertTrue(plan["human_approval_received"])
        self.assertFalse(plan["network_request_performed"])
        self.assertFalse(plan["upload_authorized"])
        self.assertFalse(plan["publish_authorized"])

    def test_instagram_rejects_local_and_non_public_media_hosts(self):
        for url in (
            "https://localhost/reel.mp4",
            "https://127.0.0.1/reel.mp4",
            "https://192.168.1.20/reel.mp4",
            "https://reel.local/reel.mp4",
            "https://user:pass@cdn.example/reel.mp4",
        ):
            with self.subTest(url=url):
                with self.assertRaisesRegex(ValueError, "instagram_requires_public_https_video_url"):
                    build_delivery_preflight(
                        "Instagram Reels",
                        title="Title",
                        caption="Caption",
                        media_path="output/reel.mp4",
                        destination_id="ig-user",
                        api_version="v27.0",
                        media_url=url,
                    )

    def test_facebook_reels_plan_is_two_phase_and_non_executable(self):
        plan = build_delivery_preflight(
            "Facebook Reels",
            title="Title",
            caption="Caption",
            media_path="output/reel.mp4",
            destination_id="page-123",
            api_version="v27.0",
        )
        self.assertEqual(
            plan["stages"],
            ["start_video_reels_upload", "transfer_video_bytes", "finish_video_reels_upload"],
        )
        self.assertFalse(plan["network_request_performed"])
        self.assertFalse(plan["publish_authorized"])

    def test_linkedin_requires_valid_author_urn_and_version(self):
        with self.assertRaisesRegex(ValueError, "linkedin_author_must_be_member_or_organization_urn"):
            build_delivery_preflight(
                "LinkedIn",
                title="Title",
                caption="Caption",
                media_path="output/reel.mp4",
                destination_id="my-company",
                api_version="202609",
            )
        plan = build_delivery_preflight(
            "LinkedIn",
            title="Title",
            caption="Caption",
            media_path="output/reel.mp4",
            destination_id="urn:li:organization:123",
            api_version="202609",
        )
        self.assertEqual(plan["stages"][-1], "create_post")
        self.assertEqual(plan["publish_endpoint_template"], "/rest/posts")
        self.assertFalse(plan["upload_authorized"])

    def test_all_platform_plans_require_human_approval_fields_and_are_never_authorized(self):
        cases = [
            ("Instagram Reels", "ig", "v27.0", "https://cdn.example/reel.mp4"),
            ("Facebook Reels", "page", "v27.0", None),
            ("LinkedIn", "urn:li:person:123", "202609", None),
        ]
        for platform, destination, version, media_url in cases:
            with self.subTest(platform=platform):
                plan = build_delivery_preflight(
                    platform,
                    title="Title",
                    caption="Caption",
                    media_path="output/reel.mp4",
                    destination_id=destination,
                    api_version=version,
                    media_url=media_url,
                )
                self.assertFalse(plan["upload_authorized"])
                self.assertFalse(plan["publish_authorized"])
                self.assertFalse(plan["network_request_performed"])

    def test_readiness_requires_all_permissions_destination_and_owner_evidence(self):
        plan = build_delivery_preflight(
            "Instagram Reels",
            title="Title",
            caption="Caption",
            media_path="output/reel.mp4",
            destination_id="ig-user",
            api_version="v27.0",
            media_url="https://cdn.example/reel.mp4",
        )
        result = evaluate_delivery_readiness(plan)
        self.assertFalse(result["readiness_checks_passed"])
        self.assertEqual(
            result["missing_permissions"],
            sorted(PLANS["Instagram Reels"]["required_permissions"]),
        )
        self.assertEqual(len(result["blockers"]), 4)
        self.assertFalse(result["upload_authorized"])
        self.assertFalse(result["publish_authorized"])

    def test_readiness_passes_only_when_all_evidence_is_present_but_never_authorizes(self):
        plan = build_delivery_preflight(
            "LinkedIn",
            title="Title",
            caption="Caption",
            media_path="output/reel.mp4",
            destination_id="urn:li:person:123",
            api_version="202609",
        )
        result = evaluate_delivery_readiness(
            plan,
            granted_permissions=PLANS["LinkedIn"]["required_permissions"],
            destination_verified=True,
            owner_approved=True,
            approval_reference="approval-2026-001",
        )
        self.assertTrue(result["readiness_checks_passed"])
        self.assertEqual(result["blockers"], [])
        self.assertTrue(result["provider_e2e_required"])
        self.assertFalse(result["network_request_performed"])
        self.assertFalse(result["upload_authorized"])
        self.assertFalse(result["publish_authorized"])

    def test_readiness_rejects_malformed_permission_and_approval_evidence(self):
        plan = build_delivery_preflight(
            "Facebook Reels",
            title="Title",
            caption="Caption",
            media_path="output/reel.mp4",
            destination_id="page-123",
            api_version="v27.0",
        )
        with self.assertRaisesRegex(ValueError, "granted_permissions_must_be_nonempty_strings"):
            evaluate_delivery_readiness(plan, granted_permissions=["pages_manage_posts", None])
        with self.assertRaisesRegex(ValueError, "approval_reference_must_be_nonempty"):
            evaluate_delivery_readiness(plan, approval_reference="  ")

    def test_rejects_unknown_platform_and_missing_fields(self):
        with self.assertRaisesRegex(ValueError, "unsupported_delivery_platform"):
            build_delivery_preflight(
                "Unknown",
                title="Title",
                caption="Caption",
                media_path="x.mp4",
                destination_id="x",
            )
        with self.assertRaisesRegex(ValueError, "api_version_required"):
            build_delivery_preflight(
                "Facebook Reels",
                title="Title",
                caption="Caption",
                media_path="x.mp4",
                destination_id="page",
            )


if __name__ == "__main__":
    unittest.main()
