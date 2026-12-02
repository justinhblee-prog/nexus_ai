import unittest

from production_plan import allocate_platform_targets, build_daily_production_plan


class DailyProductionPlanTests(unittest.TestCase):
    def test_six_sites_meet_five_each_with_thirty_hybrid_outputs(self):
        plan = build_daily_production_plan([f"site-{n}" for n in range(1, 7)])
        self.assertEqual(plan["daily_target"], 30)
        self.assertEqual(plan["original_content_count"], 12)
        self.assertEqual(plan["adapted_variant_count"], 18)
        self.assertEqual(plan["mix_strategy"], "dynamic_destination_count")
        self.assertEqual(set(plan["site_targets"].values()), {5})
        self.assertTrue(plan["site_minimums_satisfied"])
        self.assertEqual(plan["execution_status"], "plan_only")
        self.assertEqual(plan["publishing_status"], "requires_human_approval")

    def test_single_output_is_supported_for_one_platform(self):
        plan = build_daily_production_plan(["youtube"], total_target=1, minimum_per_site=1)
        self.assertEqual(plan["configured_target"], 1)
        self.assertEqual(plan["daily_target"], 1)
        self.assertEqual(plan["original_content_count"], 1)
        self.assertEqual(plan["adapted_variant_count"], 0)

    def test_small_targets_are_supported_when_platform_minimum_is_configured(self):
        plan = build_daily_production_plan(["youtube", "tiktok"], total_target=2, minimum_per_site=1)
        self.assertEqual(plan["configured_target"], 2)
        self.assertEqual(plan["daily_target"], 2)
        self.assertEqual(plan["original_content_count"], 1)
        self.assertEqual(plan["adapted_variant_count"], 1)
        self.assertEqual(plan["site_targets"], {"youtube": 1, "tiktok": 1})

    def test_target_expands_when_site_minimum_requires_more_than_thirty(self):
        plan = build_daily_production_plan([f"site-{n}" for n in range(1, 8)])
        self.assertEqual(plan["daily_target"], 35)
        self.assertEqual(plan["original_content_count"], 13)
        self.assertEqual(plan["adapted_variant_count"], 22)
        self.assertEqual(sum(plan["site_targets"].values()), 35)
        self.assertTrue(all(count >= 5 for count in plan["site_targets"].values()))

    def test_site_allocations_are_balanced_when_target_does_not_divide_evenly(self):
        plan = build_daily_production_plan(["a", "b", "c", "d"])
        self.assertEqual(plan["daily_target"], 30)
        self.assertEqual(sorted(plan["site_targets"].values()), [7, 7, 8, 8])

    def test_mix_is_configurable(self):
        plan = build_daily_production_plan(["a", "b"], original_share=0.7)
        self.assertEqual(plan["original_content_count"], 21)
        self.assertEqual(plan["adapted_variant_count"], 9)

    def test_rejects_duplicate_or_empty_sites(self):
        with self.assertRaises(ValueError):
            build_daily_production_plan(["youtube", "youtube"])
        with self.assertRaises(ValueError):
            build_daily_production_plan(["youtube", " "])

    def test_rejects_invalid_targets_and_mix(self):
        for kwargs in (
            {"total_target": 0},
            {"minimum_per_site": 0},
            {"original_share": 0},
            {"original_share": 1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                build_daily_production_plan(["youtube"], **kwargs)

    def test_atomic_partition_does_not_reapply_global_platform_minimum_per_chunk(self):
        from production_plan import partition_production_plan

        plan = build_daily_production_plan(
            ["youtube", "tiktok"], total_target=300, minimum_per_site=100
        )
        sizes, targets = partition_production_plan(plan, platform_count=2)
        self.assertEqual(sum(sizes), plan["original_content_count"])
        self.assertEqual(sum(targets), 300)
        self.assertEqual(len(sizes), 3)
        self.assertTrue(all(1 <= size <= 100 for size in sizes))
        self.assertTrue(all(size < target <= size * 2 for size, target in zip(sizes, targets)))
        self.assertEqual(plan["site_targets"], {"youtube": 150, "tiktok": 150})

    def test_atomic_partition_supports_five_thousand_outputs_without_thirty_per_chunk_floor(self):
        from production_plan import partition_production_plan

        plan = build_daily_production_plan(["youtube", "tiktok"], total_target=5000)
        sizes, targets = partition_production_plan(plan, platform_count=2)
        self.assertEqual(sum(sizes), plan["original_content_count"])
        self.assertEqual(sum(targets), 5000)
        self.assertTrue(all(1 <= size <= 100 for size in sizes))
        self.assertTrue(all(size < target <= size * 2 for size, target in zip(sizes, targets)))

    def test_atomic_partition_rejects_original_heavy_plan_without_one_adaptation_per_chunk(self):
        from production_plan import partition_production_plan

        plan = build_daily_production_plan(
            ["youtube", "tiktok"], total_target=300, original_share=0.9999
        )
        with self.assertRaisesRegex(ValueError, "one adapted variant per atomic chunk"):
            partition_production_plan(plan, platform_count=2)

    def test_platform_allocator_matches_balanced_targets_for_two_to_six_sites(self):
        for site_count in range(2, 7):
            with self.subTest(site_count=site_count):
                sites = [f"site-{index}" for index in range(site_count)]
                plan = build_daily_production_plan(sites)
                allocation = allocate_platform_targets(
                    plan["site_targets"], plan["original_content_count"]
                )
                self.assertEqual(len(allocation), plan["original_content_count"])
                self.assertTrue(all(1 <= len(targets) <= site_count for targets in allocation))
                self.assertEqual(
                    {site: sum(site in targets for targets in allocation) for site in sites},
                    plan["site_targets"],
                )
                self.assertTrue(all(len(targets) == len(set(targets)) for targets in allocation))

    def test_low_explicit_original_share_is_raised_to_feasible_master_count(self):
        plan = build_daily_production_plan(["youtube", "tiktok"], original_share=0.2)
        self.assertEqual(plan["requested_original_share"], 0.2)
        self.assertEqual(plan["original_content_count"], 15)
        self.assertEqual(plan["original_share"], 0.5)
        self.assertEqual(plan["mix_strategy"], "explicit_share_adjusted_to_feasible_minimum")
        allocation = allocate_platform_targets(plan["site_targets"], plan["original_content_count"])
        self.assertEqual(len(allocation), 15)

    def test_single_destination_uses_original_outputs_without_fake_adaptations(self):
        plan = build_daily_production_plan(["youtube"])
        self.assertEqual(plan["daily_target"], 30)
        self.assertEqual(plan["original_content_count"], 30)
        self.assertEqual(plan["adapted_variant_count"], 0)
        self.assertEqual(plan["original_share"], 1.0)
        self.assertEqual(plan["mix_strategy"], "single_destination_original_only")

    def test_default_mix_changes_with_destination_count(self):
        two_sites = build_daily_production_plan(["youtube", "tiktok"])
        six_sites = build_daily_production_plan([f"site-{n}" for n in range(6)])
        self.assertGreater(two_sites["original_share"], six_sites["original_share"])
        self.assertEqual(two_sites["original_content_count"], 21)
        self.assertEqual(six_sites["original_content_count"], 12)


if __name__ == "__main__":
    unittest.main()
