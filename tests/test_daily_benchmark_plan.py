import unittest

from scripts.benchmark_nexus_daily_batch import build_benchmark_plan


class DailyBenchmarkPlanTests(unittest.TestCase):
    def test_five_platform_plan_allocates_thirty_outputs_and_five_minimum_each(self):
        bundle = build_benchmark_plan()
        self.assertEqual(bundle["output_count"], 30)
        self.assertEqual(bundle["per_platform"], {
            "youtube": 6, "tiktok": 6, "instagram": 6, "facebook": 6, "linkedin": 6,
        })
        self.assertEqual(bundle["plan"]["original_content_count"] + bundle["plan"]["adapted_variant_count"], 30)
        self.assertTrue(bundle["plan"]["site_minimums_satisfied"])

    def test_more_platforms_expand_daily_target_to_preserve_minimum(self):
        platforms = ("youtube", "tiktok", "instagram", "facebook", "linkedin", "x")
        bundle = build_benchmark_plan(platforms, total_target=30, minimum_per_platform=5)
        self.assertEqual(bundle["output_count"], 30)
        self.assertEqual(set(bundle["per_platform"].values()), {5})

    def test_duplicate_platforms_are_rejected_by_planner(self):
        with self.assertRaises(ValueError):
            build_benchmark_plan(("youtube", "youtube"))


if __name__ == "__main__":
    unittest.main()
