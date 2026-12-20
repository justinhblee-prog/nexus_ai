"""Contract tests for the 2026-12-20 NEXUS 02–05 Console v3 redesign.

Covers the four redesigned menus (Studio workbench, approval queue console,
performance/publish report, settings console) and keeps the legacy ids the
existing UI contracts and smoke tests rely on.
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = (ROOT / "workspace.html").read_text(encoding="utf-8")
V3_JS = (ROOT / "frontend" / "nexus-console-v3.js").read_text(encoding="utf-8")
V3_CSS = (ROOT / "frontend" / "nexus-console-v3.css").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "nexus-ui-checks.yml").read_text(encoding="utf-8")
SMOKE = (ROOT / "integration_tests" / "nexus_console_v3_smoke.mjs").read_text(encoding="utf-8")


class NexusConsoleV3ContractTests(unittest.TestCase):
    def test_v3_assets_are_shipped_and_linked(self):
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-console-v3.css">', WORKSPACE)
        self.assertIn('<script src="/frontend/nexus-console-v3.js"></script>', WORKSPACE)
        self.assertIn("window.NexusConsoleV3?.init(", WORKSPACE)

    def test_four_menu_consoles_and_legacy_containers_exist(self):
        for marker in (
            'id="studio-command"', 'id="review-command"', 'id="analytics-command"',
            'id="settings-command"', 'id="analytics-channel-matrix"', 'id="analytics-publish-report"',
            'id="settings-rules-section"', 'id="settings-layout-section"',
            'id="analytics-kpis"', 'id="analytics-status"', 'id="analytics-channels"',
            'id="social-platforms"', 'id="connections"', 'id="social-channels"',
            'id="review-list"', 'id="review-blog-queue"', 'id="refresh-analytics"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, WORKSPACE)

    def test_studio_workbench_is_format_aware(self):
        self.assertIn('data-studio-key="blog"', WORKSPACE)
        self.assertIn('data-studio-key="shorts"', WORKSPACE)
        self.assertIn('[data-studio-mode="blog"] [data-studio-key="shorts"]', V3_CSS)
        for marker in ("setStudioMode", "data-studio-format-choice", "nexus:studio-mode-changed", "studioSteps"):
            self.assertIn(marker, V3_JS)
        # hand-offs and format changes switch the workbench
        self.assertIn("window.NexusConsoleV3?.setStudioMode?.(", WORKSPACE)

    def test_review_queue_cards_carry_kind_filter_and_route(self):
        self.assertIn('data-queue-kind="video"', WORKSPACE)
        self.assertIn('data-queue-kind="blog"', WORKSPACE)
        self.assertIn('data-queue-kind="rejected"', WORKSPACE)
        self.assertIn("v3-q-route", WORKSPACE)
        self.assertIn("applyReviewFilter", V3_JS)
        self.assertIn('data-review-filter="blog"', V3_JS)

    def test_analytics_reports_collectability_and_publish_history(self):
        for marker in ("renderAnalyticsMatrix", "renderAnalyticsPublish", "YouTube Analytics API", "발행 이력", "2일 지연"):
            self.assertIn(marker, V3_JS)
        self.assertIn("analytics-kpi-note", V3_JS)

    def test_settings_console_orders_and_labels_channels(self):
        for marker in ("renderSettingsCommand", "decorateSettings", "v3-cap-badges", "v3-platform-connected"):
            self.assertIn(marker, V3_JS)
        self.assertIn("자동화 · 발행 규칙", WORKSPACE)

    def test_ci_runs_the_console_v3_smoke_and_syntax_check(self):
        self.assertIn("node integration_tests/nexus_console_v3_smoke.mjs", WORKFLOW)
        self.assertIn("node --check frontend/nexus-console-v3.js", WORKFLOW)
        for marker in ("1920", "1440", "390", "analytics-channel-matrix", "data-review-filter", "v3-cap-badges"):
            self.assertIn(marker, SMOKE)


if __name__ == "__main__":
    unittest.main()
