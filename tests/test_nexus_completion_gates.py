import unittest

from scripts import nexus_autopilot as autopilot


class NexusCompletionGateTests(unittest.TestCase):
    def test_l2_and_l3_wait_for_all_six_l1_tracks(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        l1 = {
            "l1-frontend-track",
            "l1-backend-track",
            "l1-engine-track",
            "l1-automation-track",
            "l1-platform-track",
            "l1-quality-track",
        }
        self.assertTrue(l1.issubset(tasks))
        self.assertIn("quality-preflight", tasks)
        self.assertEqual(
            tasks["quality-preflight"]["depends_on"], ["baseline-validation"]
        )
        self.assertEqual(tasks["quality-preflight"]["kind"], "command")
        self.assertEqual(
            tasks["quality-preflight"]["command"][:3], ["python", "-m", "unittest"]
        )
        self.assertIn("quality-preflight", tasks["l1-quality-track"]["depends_on"])
        self.assertIn("analytics-localization", tasks["l1-backend-track"]["depends_on"])
        self.assertEqual(set(tasks["l2-process-integration"]["depends_on"]), l1)
        self.assertEqual(
            tasks["l3-activity-task-validation"]["depends_on"],
            ["l2-process-integration"],
        )
        self.assertEqual(
            tasks["integration-regression"]["depends_on"],
            ["l3-activity-task-validation"],
        )

    def test_l0_final_acceptance_waits_for_every_track_and_regression(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        required = {
            "l1-frontend-track",
            "l1-backend-track",
            "l1-engine-track",
            "l1-automation-track",
            "l1-platform-track",
            "l1-quality-track",
            "l2-process-integration",
            "l3-activity-task-validation",
            "integration-regression",
        }
        self.assertEqual(
            set(tasks["l0-nexus-product-completion"]["depends_on"]), required
        )

    def test_every_engineering_workstream_belongs_to_an_l1_track(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        expected = {
            "l1-frontend-track": {"frontend-world-map", "product-localization"},
            "l1-backend-track": {
                "backend-trend-integration",
                "global-trend-ingestion",
                "analytics-localization",
            },
            "l1-engine-track": {"studio-editor-completion", "tts-local-acceptance"},
            "l1-automation-track": {
                "automation-runner-completion",
                "daily-throughput",
            },
            "l1-platform-track": {
                "oauth-account-flows",
                "review-publishing-safety",
            },
            "l1-quality-track": {
                "quality-preflight",
                "l1-frontend-track",
                "l1-backend-track",
                "l1-engine-track",
                "l1-automation-track",
                "l1-platform-track",
            },
        }
        for gate, dependencies in expected.items():
            with self.subTest(track=gate):
                self.assertTrue(dependencies.issubset(set(tasks[gate]["depends_on"])))

    def test_every_completion_gate_has_acceptance_criteria(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        required = {
            "l1-frontend-track",
            "l1-backend-track",
            "l1-engine-track",
            "l1-automation-track",
            "l1-platform-track",
            "l1-quality-track",
            "l2-process-integration",
            "l3-activity-task-validation",
            "integration-regression",
            "l0-nexus-product-completion",
        }
        for task_id in required:
            with self.subTest(task=task_id):
                acceptance = tasks[task_id].get("acceptance")
                self.assertTrue(acceptance)
                self.assertTrue(
                    all(
                        isinstance(item, str) and item.strip()
                        for item in acceptance
                    )
                )


if __name__ == "__main__":
    unittest.main()
