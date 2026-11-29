from pathlib import Path
import unittest


class ProductionPlanUiTests(unittest.TestCase):
    def test_dashboard_exposes_hybrid_production_plan_controls(self):
        html = Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="production-planner"', html)
        self.assertIn('id="production-platforms"', html)
        self.assertIn('id="production-share"', html)
        self.assertIn("production-plan-form", html)
        self.assertIn("/production-plan", html)
        self.assertIn("PLAN ONLY", html)

    def test_planner_does_not_submit_jobs_or_publish_content(self):
        html = Path("workspace.html").read_text(encoding="utf-8")
        start = html.index("$('production-plan-form').onsubmit")
        end = html.index("$('refresh').onclick=load", start)
        planner_handler = html[start:end]
        self.assertIn("method:'POST'", planner_handler)
        self.assertIn("/production-plan", planner_handler)
        self.assertNotIn("'/jobs'", planner_handler)
        self.assertNotIn("'/publish'", planner_handler)
        self.assertIn("실제 작업은 생성하지 않았습니다", planner_handler)


if __name__ == "__main__":
    unittest.main()
