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

    def test_design_system_layer_is_token_driven_and_accessible(self):
        css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")
        self.assertLess(self.html.index("/frontend/nexus-workflow-ia.css"), self.html.index("/frontend/nexus-design-pro.css"))
        self.assertIn(":focus-visible{", css)
        self.assertIn("prefers-reduced-motion:reduce", css)
        self.assertIn("min-height:44px", css)
        self.assertNotIn("global-intelligence-root", css)

    def test_shell_uses_vector_icons_and_step_titles(self):
        shell = (ROOT / "frontend" / "nexus-shell.js").read_text(encoding="utf-8")
        console = (ROOT / "frontend" / "nexus-console-v3.js").read_text(encoding="utf-8")
        self.assertIn("window.NexusShell?.sync?.(name);", self.html)
        for key in ("intelligence", "studio", "approve", "publish", "insights", "operations", "settings"):
            self.assertIn(key + ":", shell)
        self.assertIn("studio: ['02', '제작'", shell)
        for emoji in ("🎬", "📝"):
            self.assertNotIn(emoji, console)


    def test_default_theme_is_the_analytics_light_palette(self):
        css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")
        self.assertIn('theme="clean-light"', self.html)
        self.assertIn('ls.getItem("nexus-theme-default-v2")!=="clean-light"', self.html)
        self.assertIn(':root[data-layout][data-nexus-theme="clean-light"]{', css)
        self.assertIn("--accent:#6c4cf1", css)
        self.assertIn(".studio-editor-main{background:var(--inset)!important", css)

    def test_light_theme_uses_the_lavender_map_and_a_one_row_flow_bar(self):
        css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")
        self.assertIn(':root[data-layout][data-nexus-theme="clean-light"] .ngi-map-frame,', css)
        self.assertIn("--ngi-map-ocean-1:#fafaff", css)
        self.assertIn(".ngi-loading-state{background:var(--inset)!important", css)
        self.assertIn("text-overflow:ellipsis", css)


if __name__ == "__main__":
    unittest.main()
