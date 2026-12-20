"""Workflow IA: sidebar and flow strip follow 발견 → 제작 → 검토·승인 → 게시 → 성과,
and the studio's advanced tools start folded without removing any element."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WorkflowIaContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "nexus-workflow-ia.css").read_text(encoding="utf-8")
        cls.fold = (ROOT / "frontend" / "nexus-studio-simplify.js").read_text(encoding="utf-8")

    def test_assets_are_loaded_after_existing_layers(self):
        self.assertLess(self.html.index("/frontend/nexus-dashboard-v4.css"), self.html.index("/frontend/nexus-workflow-ia.css"))
        self.assertLess(self.html.index("/frontend/nexus-console-v3.js"), self.html.index("/frontend/nexus-studio-simplify.js"))

    def test_flow_strip_shows_on_every_work_screen_but_not_admin(self):
        self.assertIn("['dashboard','discovery','studio','review','publishing','analytics'].includes(view)", self.html)
        self.assertIn("dataset.nexusStep=({dashboard:'01',discovery:'01',studio:'02',review:'03',publishing:'04',analytics:'05'})[name]||'admin'", self.html)

    def test_map_is_not_restyled_by_the_ia_layer(self):
        self.assertNotIn("global-intelligence-root", self.css)

    def test_studio_folds_are_display_only_and_remembered(self):
        for section in ("production-planner", "ai-studio-panel", "studio-timeline-panel", "studio-dubbing-panel", "naver-blog-link-vars"):
            self.assertIn('["' + section + '"', self.fold)
            self.assertIn('id="' + section + '"', self.html)
        self.assertIn(".is-studio-folded > :not(.studio-fold-toggle){display:none!important}", self.css)
        self.assertIn('localStorage.setItem(STORE', self.fold)
        self.assertNotIn(".remove()", self.fold)
        self.assertIn("if(name==='studio')window.NexusStudioSimplify?.apply?.();", self.html)

    def test_loading_a_project_unfolds_the_timeline_before_scrolling(self):
        self.assertIn("window.NexusStudioSimplify?.unfold?.('studio-timeline-panel');$('studio-timeline-panel').scrollIntoView", self.html)


if __name__ == "__main__":
    unittest.main()
