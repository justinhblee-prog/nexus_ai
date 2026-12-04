from pathlib import Path
import unittest


class ProductionPlanUiTests(unittest.TestCase):
    def test_dashboard_exposes_hybrid_production_plan_controls(self):
        html = Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="production-planner"', html)
        self.assertIn('id="production-platforms"', html)
        self.assertIn('id="production-share"', html)
        self.assertIn('placeholder="자동"', html)
        self.assertNotIn(
            'id="production-share" aria-label="독창 콘텐츠 비율(선택)" type="number" min="1" max="99" value="50"', html
        )
        self.assertIn("production-plan-form", html)
        self.assertIn("/production-plan", html)
        self.assertIn("PLAN ONLY", html)

    def test_studio_can_select_platform_targets_and_review_derivative_previews(self):
        html = Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="platform-targets"', html)
        self.assertIn("data-target-platform", html)
        self.assertIn("platform_ids", html)
        self.assertIn("/platform-variants", html)
        self.assertIn("data-platform-variants", html)
        self.assertIn('id="target-locale"', html)
        self.assertIn("platform_locales", html)
        self.assertIn("localization_status", html)
        self.assertIn("비공개 서명 미리보기", html)
        self.assertIn("활성 채널 중복", html)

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
