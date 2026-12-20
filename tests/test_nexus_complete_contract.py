"""Contract checks for the 2026-12-18 NEXUS completion pass.

Two product axes:
1. The Jarvis-style command-centre map: HTML5 canvas dot-matrix world map,
   glowing bezier arcs with moving pulses, hub ripples, selected-market spread
   arcs and KPI sparklines — without breaking the theme/command-centre contracts.
2. The Studio NLE: multi-track timeline (Video/Audio/Caption), program monitor,
   inspector/export panel and the deterministic AI draft timeline.

The JS modules are exercised in Node via their standalone test scripts; the
markup/wiring contract is asserted against the shipped files.
"""
from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from tests.js_probe import node_binary

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace.html"
GI_JS = ROOT / "frontend" / "global-intelligence.js"
GI_CSS = ROOT / "frontend" / "global-intelligence.css"
MAP_JS = ROOT / "frontend" / "nexus-command-map.js"
NLE_JS = ROOT / "frontend" / "studio-nle.js"
NLE_CSS = ROOT / "frontend" / "studio-nle.css"


class NexusCompleteContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = WORKSPACE.read_text(encoding="utf-8")
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.css = GI_CSS.read_text(encoding="utf-8")
        cls.map_js = MAP_JS.read_text(encoding="utf-8")
        cls.nle_js = NLE_JS.read_text(encoding="utf-8")
        cls.nle_css = NLE_CSS.read_text(encoding="utf-8")

    # ---------------------------------------------------- JS unit suites ----
    def _run_node_test(self, name: str):
        node = node_binary()
        if not node:
            self.skipTest("Node runtime is not available")
        completed = subprocess.run([node, str(ROOT / "tests" / name)], capture_output=True, text=True, timeout=180)
        self.assertEqual(completed.returncode, 0, f"{name} failed: {completed.stderr.strip()[:2000]}")
        return completed.stdout

    def test_command_map_helper_suite_passes(self):
        output = self._run_node_test("test_nexus_command_map.js")
        self.assertIn("NEXUS_COMMAND_MAP: all checks passed", output)

    def test_studio_nle_helper_suite_passes(self):
        output = self._run_node_test("test_studio_nle.js")
        self.assertIn("NEXUS_STUDIO_NLE: all checks passed", output)

    # ------------------------------------------------ dot / arc map layer ----
    def test_modules_are_loaded_in_the_required_order(self):
        self.assertIn('<link rel="stylesheet" href="/frontend/studio-nle.css">', self.html)
        self.assertIn('<script src="/frontend/nexus-command-map.js"></script>', self.html)
        self.assertIn('<script src="/frontend/studio-nle.js"></script>', self.html)
        self.assertLess(self.html.index("nexus-command-map.js"), self.html.index("/frontend/global-intelligence.js"))
        self.assertLess(self.html.index("/frontend/naver-blog-package.js"), self.html.index("studio-nle.js"))

    def test_map_frame_hosts_a_canvas_stage_before_the_svg_hit_layer(self):
        self.assertIn('<div class="ngi-map-stage"><canvas class="ngi-dot-map" data-dot-map aria-hidden="true"></canvas><svg class="ngi-world-map"', self.js)
        # the replay overlay stays directly after the SVG so the earlier contract keeps working
        self.assertIn('</svg><div class="ngi-map-replay-overlay"', self.js)
        # the SVG ocean fill is handed to the canvas (no opaque rect hiding the dot matrix)
        self.assertIn('<rect width="1000" height="500" fill="none"/><rect width="1000" height="500" fill="url(#ngi-map-grid)"/>', self.js)

    def test_canvas_mounts_with_the_observed_arc_network_and_selection(self):
        self.assertIn('window.NEXUS_COMMAND_MAP?.mountCanvas', self.js)
        self.assertIn('commandMap.buildArcs({ points: mapPoints, crossMarket, trends, selectedRegion: selectedRegion || "", extraPoints: centers, platformByTopic: dominantPlatformByTopic(trends) })', self.js)
        self.assertIn('commandMap.countryCenters(NEXUS_WORLD_COUNTRIES)', self.js)
        # both selection paths (configured market load + non-configured country branch) update the focus arcs
        self.assertIn('root.querySelector("[data-dot-map]")?.__nexusMapHandle?.select?.(normalizedRegion);', self.js)
        self.assertIn('root.querySelector("[data-dot-map]")?.__nexusMapHandle?.select?.(code);', self.js)

    def test_map_module_draws_dots_arcs_pulses_and_hub_ripples(self):
        for marker in (
            "rasterLandDots", "buildLandDots", "quadraticArc", "pointOnQuadratic",
            "function strokeArc(arc, time, focus)", "function drawHub(point, time)",
            "function buildStatic()", "prefers-reduced-motion", "requestAnimationFrame(frame)",
            "ctx.createRadialGradient", "ctx.shadowBlur", "getState()",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.map_js)

    def test_kpi_cards_carry_mini_svg_sparklines(self):
        for marker in (
            "const kpiSparkSeries = (() => {",
            "const kpiSparklineMarkup = (values, tone) => {",
            'class="ngi-kpi-sparkline tone-',
            'class="ngi-kpi-sparkline is-empty"',
            "kpiSparklineMarkup(kpiSparkSeries.signals, \"cyan\")",
            "kpiSparklineMarkup(kpiSparkSeries.markets, \"violet\")",
            "kpiSparklineMarkup(kpiSparkSeries.sources, \"mint\")",
            "kpiSparklineMarkup(kpiSparkSeries.coverage, \"amber\")",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        # the KPI strip keeps its literal container for the command-centre order contract
        self.assertIn('<div class="ngi-kpis">', self.js)
        self.assertIn('<button type="button" class="ngi-kpi-card tone-cyan" data-kpi-detail="signals"', self.js)

    def test_dot_map_and_sparkline_styles_exist(self):
        for marker in (
            ".ngi-map-stage{position:relative",
            ".ngi-dot-map{position:absolute",
            ".ngi-kpi-sparkline{position:absolute",
            ".ngi-kpi-sparkline .ngi-kpi-spark-line{fill:none;stroke:#5fd0ff",
            ".ngi-kpi-sparkline.tone-violet .ngi-kpi-spark-line{stroke:#a78bfa}",
            ".ngi-kpi-sparkline.is-empty .ngi-kpi-spark-baseline",
            "#global-intelligence-root .ngi-market-map .ngi-world-map .ngi-country-shape.is-selected",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.css)
        # the 2026-12-17 contract rules stay present in the tail (not weakened)
        tail = self.css[self.css.index("2026-12-17 command-centre pass"):]
        self.assertIn("#global-intelligence-root .ngi-country-shape{fill:#1b4468;stroke:#5f9dc7;stroke-opacity:.62}", tail)
        self.assertIn("#global-intelligence-root .ngi-country-shape.is-observed{fill:#176367;stroke:#6ff0dd;stroke-opacity:.9;stroke-width:1.1}", tail)

    # ------------------------------------------------------- Studio NLE -----
    def test_workspace_carries_the_nle_editor_markup(self):
        for marker in (
            'id="studio-nle-editor"',
            'id="nle-ai-draft"', 'id="nle-duration"', 'id="nle-ai-assets"', 'id="nle-project-media"',
            'id="nle-add-shot"', 'id="nle-add-audio"', 'id="nle-add-caption"', 'id="nle-keywords"',
            'id="nle-preview-canvas"', 'id="nle-ratio-group"', 'aria-keyshortcuts="Space Delete S Control+Z Shift+Control+Z"', 'data-nle-ratio="9:16"', 'data-nle-ratio="16:9"',
            'id="nle-play"', 'id="nle-stop"', 'id="nle-timecode"', 'id="nle-scrubber"', 'id="nle-transition-preview"',
            'id="nle-inspector"', 'id="nle-export-srt"', 'id="nle-export-json"', 'id="nle-render-png"', 'id="nle-render-webm"',
            'id="nle-naver-package"', 'id="nle-open-publishing"', 'id="nle-json-view"',
            'id="nle-split"', 'id="nle-delete-clip"', 'id="nle-snap-toggle"', 'id="nle-undo"', 'id="nle-redo"',
            'id="nle-zoom"', 'id="nle-zoom-in"', 'id="nle-zoom-out"', 'id="nle-tl-inner"', 'id="nle-tl-ruler"',
            'id="nle-tl-tracks"', 'id="nle-playhead"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)
        # the editor is the first Studio surface, before the legacy panels that still host their ids
        self.assertIn('id="view-studio"', self.html)
        self.assertLess(self.html.index('id="studio-nle-editor"'), self.html.index('id="production-planner"'))
        self.assertLess(self.html.index('id="view-studio"'), self.html.index('id="studio-nle-editor"'))
        for legacy in ('id="studio-timeline-panel"', 'id="studio-timeline-visual"', 'id="studio-media-upload"', 'id="studio-cue-rows"'):
            self.assertIn(legacy, self.html)

    def test_nle_module_supports_tracks_monitor_operations_and_exports(self):
        for marker in (
            "function buildAiDraftTimeline(input = {})",
            "function moveClip(timeline, clipId, startMs, options = {})",
            "function trimClip(timeline, clipId, edge, deltaMs, options = {})",
            "function splitClip(timeline, clipId, atMs)",
            "function deleteClip(timeline, clipId)",
            "function timelineToSrt(timeline)",
            "function timelineToJson(timeline)",
            "function parseTimeline(text)",
            "function projectToTimeline(project, context = {})",
            "function drawShot(ctx, W, H, clip, timeline, timeMs)",
            "function drawCaption(ctx, W, H, caption, timeline)",
            "function drawAudioStrip(ctx, W, H, audio, elapsed)",
            "canvas.captureStream(FPS)",
            "MediaRecorder",
            "requestAnimationFrame(tick)",
            "data-nle-ratio",
            "data-nle-trim",
            "data-nle-clip",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.nle_js)

    def test_nle_stylesheet_covers_the_monitor_tracks_and_responsive_breakpoints(self):
        for marker in (
            "#studio-nle-editor .nle-body{display:grid;grid-template-columns:minmax(200px,232px) minmax(0,1fr) minmax(212px,250px)",
            "#nle-preview-canvas{",
            "#nle-preview-canvas[data-ratio=\"16:9\"]",
            ".nle-tl-ruler{position:relative;height:26px;margin-left:84px",
            ".nle-lane-head{position:sticky;left:0",
            ".nle-clip.kind-video",
            ".nle-clip.kind-audio",
            ".nle-clip.kind-caption",
            ".nle-trim-start",
            ".nle-trim-end",
            ".nle-playhead{",
            "@media(max-width:1100px)",
            "@media(max-width:720px)",
            "@media(prefers-reduced-motion:reduce)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.nle_css)

    def test_workspace_wires_the_nle_to_the_existing_studio_surfaces(self):
        for marker in (
            "const nleEditor=window.NEXUS_STUDIO_NLE?.mount({",
            "window.__nexusNle=nleEditor;",
            "getSource:nleSourceSummary",
            "getAssets:()=>(aiStudioState.assets||[]).map(",
            "getProject:()=>activeStudioProject",
            "onLoadAssets:()=>void loadAiStudioAssets()",
            "onRequestNaver:()=>{const ok=typeof generateNaverBlogPackage==='function'?generateNaverBlogPackage():false;",
            "onOpenPublishing:()=>go('publishing')",
            "onScriptChange:(value)=>{const node=$('studio-script');",
            "window.__nexusNle?.syncAssets?.(aiStudioState.assets||[]);",
            "window.__nexusNle?.syncSource?.();",
            "window.__nexusNle?.syncProject?.(activeStudioProject)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_nle_never_publishes_automatically(self):
        self.assertIn("자동 게시하지 않습니다", self.html[self.html.index('id="studio-nle-editor"'):self.html.index('id="production-planner"')])
        self.assertIn("buildAiDraftTimeline", self.nle_js)
        # no fetch / publishing request is issued by the NLE module itself
        self.assertNotIn("fetch(", self.nle_js)
        self.assertNotIn("XMLHttpRequest", self.nle_js)


if __name__ == "__main__":
    unittest.main()
