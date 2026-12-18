"""Contract checks for the 2026-12-18 map pan UX, channel split and honest facts pass.

1. Map gestures: touch-action none on the stage and descendants, pointer capture once a
   draw starts, two-finger pinch, cursor grab/grabbing, elastic bounds and immediate reset.
2. Arc honesty: buildArcs only emits observed shared-topic links (no synthetic hub
   network or observation-order focus arcs); estimated dotted routes are off by default.
3. Channel split: 전체 / 영상(유튜브·틱톡) / 블로그(검색·쇼핑) filter, video vs blog badges,
   data-studio-format=video|blog, and the shorts script / blog outline hand-off.
4. Honest growth: unverified growth_pct (Google Trends RSS / curated fallback) is
   neutralised before display; factual tags and the measured-API note replace it.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GI_JS = ROOT / "frontend" / "global-intelligence.js"
GI_CSS = ROOT / "frontend" / "global-intelligence.css"
MAP_JS = ROOT / "frontend" / "nexus-command-map.js"
I18N_JS = ROOT / "frontend" / "i18n.js"
WORKSPACE = ROOT / "workspace.html"
WORKFLOW = ROOT / ".github" / "workflows" / "nexus-ui-checks.yml"
SMOKE = ROOT / "integration_tests" / "nexus_map_pan_shorts_smoke.mjs"


class MapPanShortsContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.css = GI_CSS.read_text(encoding="utf-8")
        cls.map_js = MAP_JS.read_text(encoding="utf-8")
        cls.i18n = I18N_JS.read_text(encoding="utf-8")
        cls.workspace = WORKSPACE.read_text(encoding="utf-8")

    def test_map_pointer_pinch_and_touch_action_contract(self):
        for marker in (
            'zoomStage.addEventListener("wheel", onStageWheel, { passive: false });',
            'zoomStage.addEventListener("pointerdown", onStagePointerDownPan);',
            'window.addEventListener("pointermove", onStagePointerMovePan, { passive: false });',
            'window.addEventListener("pointerup", onStagePointerUpPan);',
            "setPointerCapture(",
            "const beginPinch = () => {",
            "pinchState = { baseK: view.k, baseTx: view.tx, baseTy: view.ty, startDist: pair.dist, startMid: pair.mid };",
            "const OVERSCROLL = 56;",
            "function zoomReset() {",
            "requestStaticRebuild",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.map_js)
        self.assertNotIn('stage.addEventListener("pointerdown", onStagePointerDown, true)', self.map_js)
        for selector in (
            "#global-intelligence-root .ngi-map-stage,\n#global-intelligence-root .ngi-map-stage *{touch-action:none}",
            "user-select:none;-webkit-user-select:none;",
            "cursor:grab",
            "is-panning{cursor:grabbing}",
        ):
            with self.subTest(selector=selector[:40]):
                self.assertIn(selector, self.css)

    def test_arcs_are_shared_observation_only_and_estimated_routes_are_off(self):
        self.assertIn("Only observed multi-market co-occurrence produces ambient arcs.", self.map_js)
        self.assertNotIn('kind: "network"', self.map_js)
        self.assertNotIn("focus-observed:", self.map_js)
        self.assertIn("const estimatedRoutesVisible = false;", self.js)
        self.assertIn("다국가 동시 포착 연결", self.js)
        self.assertIn("전파 인과 아님", self.js)
        self.assertNotIn('${esc(tr("추정 경로"))}', self.js)

    def test_channel_purpose_filter_and_shortform_blog_badges(self):
        for marker in (
            'data-channel-filter role="tablist"',
            'data-channel-purpose="video"',
            'data-channel-purpose="blog"',
            'data-channel-purpose=""',
            "const channelPurposeOf = (trend) => {",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        for marker in (
            'data-channel-badge="video"',
            'data-channel-badge="blog"',
            'data-studio-format="blog"',
            'data-studio-format="video"',
            "ngi-channel-chip[data-channel-purpose]",
            "root.__nexusChannelPurpose = (purpose) => {",
            "get channelPurpose() { return revenueFilterState.channelPurpose; }",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        # Short-form video rows are surfaced first-class in the KR spread list and Trending.
        self.assertIn("channelPurposeOf(row.trend) === \"video\"", self.js)
        self.assertIn("videoQueue", self.js)
        self.assertIn("channelPurposeOf(row.trend) === purpose", self.js)

    def test_studio_video_format_script_and_blog_outline(self):
        for marker in (
            "const isBlog=String(detail.format||'').trim()==='blog';",
            "studioView.dataset.studioFormat=isBlog?'blog':'video'",
            "[후킹 · 0~2초]",
            "[장면 1 · 0~3초 | 후킹 컷]",
            "장면 4 · 15~20초 CTA",
            "검색·쇼핑 트렌드 글감",
            "data-studio-format-badge",
            "네이버·티스토리 블로그 글감으로 스튜디오에 불러왔습니다.",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)

    def test_unverified_growth_is_neutralised_and_facts_replace_it(self):
        for marker in (
            "const VERIFIED_VELOCITY_LABEL = /(youtube public video views|naver datalab|search interest index|measured views|실측 조회수)/i;",
            "const hasVerifiedVelocityMetric = (trend) => {",
            "velocity_pct: null, velocity_unverified_pct: next.velocity_pct, velocity_unverified: true",
            "const factTagsMarkup = (trend, crossMarketList, extra = {}) => {",
            'data-fact-tag="shared"',
            'data-fact-tag="rank"',
            'data-fact-tag="live"',
            'data-fact-tag="metric"',
            "data-map-honesty-note",
            "function trendVerifiedGrowth(t){",
            "' · 실측 API 미연동'",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js if marker != "function trendVerifiedGrowth(t){" and marker != "' · 실측 API 미연동'" else self.workspace)

    def test_new_smoke_is_wired_into_ci(self):
        self.assertTrue(SMOKE.is_file(), "pan/shorts smoke script is missing")
        smoke = SMOKE.read_text(encoding="utf-8")
        for marker in ("mouse-drag-1to1", "hub-start-drag-pan", "touch-pinch-zoom", "studio-video-format",
                       "honest-no-unverified-growth", "channel-filter"):
            with self.subTest(marker=marker):
                self.assertIn(marker, smoke)
        self.assertIn("node integration_tests/nexus_map_pan_shorts_smoke.mjs", WORKFLOW.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
