"""NEXUS TOP 5 UX simplification + 3D globe auto-rotation (2026-12-22).

1. 스튜디오 제작 → 버튼 규칙 통일 (큐 저장 + 보드 추가 + 블로그 에디터 열기, 일괄 포맷 전달)
2. 02 제작 2단(의뢰 목록 → 작업대) 재배치 + 단계 표시 1개 + 작업대 탭
3. 블로그 입구 단일화(블록 에디터 정면, SEO 패키지 보조) + 결과가 드러나는 발행 버튼명
4. 03 검토·승인 정리 (빈 상태, {{image}} 토큰 제거, 실제 상품명·쿠팡 파트너스, 초안 건수 기준)
5. 헤더 작업 제목 라벨, 새로고침 상태 복원, 쇼츠 키트 대괄호 라벨 제거 + 버튼 역할 안내
6. 지구본 자동 회전 (경도축 서→동 저속, 클릭·드래그·휠 시 정지 + 토글 동기화)
"""
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "workspace.html").read_text(encoding="utf-8")
GI = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
GICSS = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
CMAP = (ROOT / "frontend" / "nexus-command-map.js").read_text(encoding="utf-8")
BB = (ROOT / "frontend" / "nexus-blog-blocks.js").read_text(encoding="utf-8")
PB = (ROOT / "frontend" / "nexus-production-board.js").read_text(encoding="utf-8")
V3 = (ROOT / "frontend" / "nexus-console-v3.js").read_text(encoding="utf-8")
V3CSS = (ROOT / "frontend" / "nexus-console-v3.css").read_text(encoding="utf-8")
AP = (ROOT / "frontend" / "approval-preview.js").read_text(encoding="utf-8")
NLE = (ROOT / "frontend" / "studio-nle.js").read_text(encoding="utf-8")
WB = (ROOT / "frontend" / "nexus-studio-workbench.js").read_text(encoding="utf-8")
WBCSS = (ROOT / "frontend" / "nexus-studio-workbench.css").read_text(encoding="utf-8")
TRACK = (ROOT / "frontend" / "nexus-shorts-track.js").read_text(encoding="utf-8")
I18N = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")


import unittest


class NexusTop5UxSimplifyContract(unittest.TestCase):
    def test_card_studio_button_follows_one_rule(self):
        # 카드별 스튜디오 제작 → 일괄 버튼과 같은 nexus:studio-queue 경로(큐 저장 + 보드 + 작업대)
        self.assertTrue('event.target.closest("[data-studio-draft]")' in GI)
        self.assertTrue('root.dispatchEvent(new CustomEvent("nexus:studio-queue", { bubbles: true, detail: {' in GI)
        self.assertTrue("format: studioDraft.dataset.studioFormat || \"\"" in GI)
        self.assertTrue('data-studio-category=' in GI and 'data-studio-source=' in GI and 'data-studio-url=' in GI)
        # 일괄 선택도 format 을 함께 전달 (카드=블로그 글 vs 일괄=쇼츠 불일치 해소)
        self.assertTrue('format: input.dataset.trendFormat || ""' in GI)
        # 큐 저장 뒤 보드에서 해당 포맷으로 열기 (블로그 → 에디터)
        self.assertTrue("window.NexusProductionBoard?.openTopic?.(String(firstItem.topic||'').trim(),String(firstItem.format||'').trim())" in HTML)
        self.assertTrue("const studioBatchDraft=item=>({topic:String(item.topic).trim(),format:item.format||''" in HTML or "const studioBatchDraft=item=>({topic:String(item.topic).trim()" in HTML)
        self.assertTrue("function openTopic(title, format)" in PB)
        self.assertTrue("function selectItem(id, options)" in PB)
        self.assertTrue('new CustomEvent("nexus:studio-board-select"' in PB)

    def test_studio_is_two_column_with_one_stage_strip_and_tabs(self):
        self.assertTrue('class="sw-layout" data-studio-layout' in HTML)
        self.assertTrue('class="sw-side"' in HTML and 'class="sw-main"' in HTML)
        self.assertTrue('id="studio-workbench-tabs"' in HTML and 'id="studio-workbench-stage"' in HTML)
        for tab in ('data-sw-tab="editor"', 'data-sw-tab="topic"', 'data-sw-tab="seo"', 'data-sw-tab="nle"', 'data-sw-tab="tools"'):
            self.assertTrue(tab in HTML)
        for panel in ('data-sw-panel="editor"', 'data-sw-panel="topic"', 'data-sw-panel="seo"', 'data-sw-panel="nle"', 'data-sw-panel="tools"'):
            self.assertTrue(panel in HTML)
        self.assertTrue('id="studio-board-flow"' in HTML)
        self.assertTrue('<script src="/frontend/nexus-studio-workbench.js"></script>' in HTML)
        self.assertTrue('<link rel="stylesheet" href="/frontend/nexus-studio-workbench.css">' in HTML)
        # 데스크톱 2단 → 좁은 화면 세로 스택
        self.assertTrue("grid-template-columns: minmax(320px, 420px) minmax(0, 1fr)" in WBCSS)
        self.assertTrue("@media (max-width: 1100px)" in WBCSS and ".sw-layout { grid-template-columns: 1fr; }" in WBCSS)
        # 3중 단계 표시 정리: 상단 5단계 스트립·4단계 스트립은 숨기고 보드 파이프라인 1개만 남긴다
        self.assertTrue("#studio-command .v3-steps { display: none !important; }" in WBCSS)
        self.assertTrue('html[data-nexus-view="studio"] #nexus-flow-bridge .flow-bridge-steps { display: none !important; }' in WBCSS)
        self.assertTrue("#view-studio.active > #studio-board-flow { order: 3; }" in WBCSS)
        # 보드 render 는 목록/파이프라인/작업대 stage 에 나눠 그린다
        self.assertTrue('var flowHost = $("studio-board-flow");' in PB)
        self.assertTrue('var stageHost = $("studio-workbench-stage");' in PB)
        self.assertTrue('document.querySelector("#studio-workbench-stage [data-pb-track]")' in PB)

    def test_blog_single_entry_and_result_named_publish_buttons(self):
        self.assertTrue('data-bb-seo' in BB and "SEO 패키지 불러오기" in BB)
        self.assertTrue("네이버로 보내기" in BB and "티스토리로 보내기" in BB)
        self.assertTrue('new CustomEvent("nexus:studio-tab", { detail: { tab: "seo" } })' in BB)
        self.assertTrue("SEO 패키지 (보조)" in HTML)
        self.assertTrue(">네이버로 보내기</button>" in HTML)
        self.assertTrue("발행 대기열 등록</button>" not in HTML and "발행 대기열 등록</button>" not in BB)
        # 기존 데이터/API 계약 유지
        self.assertTrue("/naver-blog/drafts" in BB and "/coupang-link-requests" in BB)
        self.assertTrue(BB.count("bridge.api(") == 5)

    def test_review_screen_cleanups(self):
        # 영상 전용 빈 상태는 블로그 승인 대기 건이 있으면 뜨지 않는다
        self.assertTrue('data-review-video-empty hidden' in HTML)
        self.assertTrue("+(pendingCards?'':'<div class=\"empty v3-empty-cta\" data-review-video-empty hidden>" in HTML)
        self.assertTrue(".v3-empty-cta[hidden] { display: none !important; }" in V3CSS)
        self.assertTrue('var videoEmpty = view.querySelector("[data-review-video-empty]");' in V3)
        self.assertTrue('videoEmpty.hidden = !(reviewFilter === "video" && videoCards === 0);' in V3)
        # 카드 요약줄의 {{image:...}} 원시 토큰 제거
        self.assertTrue(".replace(/\\{\\{\\s*image\\s*:[^}]*\\}\\}/gi,' ')" in HTML)
        # 블로그 에디터 CTA 의 실제 상품명 + 쿠팡 파트너스 기본값
        self.assertTrue("nexus:blog-draft-queued" in BB and "nexus:blog-draft-queued" in HTML)
        self.assertTrue("products:Array.isArray(localItem.products)?localItem.products:(item.products||null)" in HTML)
        self.assertTrue("products:workingPkg&&workingPkg.products?workingPkg.products:(item&&Array.isArray(item.products)?item.products:[])" in HTML)
        self.assertTrue("var COUPANG_AFFILIATE" in BB or 'platform: "coupang"' in BB)
        self.assertTrue("disclosure: DISCLOSURE" in BB)
        # 초안 건수 기준 통일: 보드(파이프라인·할 일) / 02 콘솔 / 03 콘솔 / 플로우 브리지 / 사이드바 배지
        self.assertTrue("function waitUnits(items)" in PB)
        self.assertTrue("if (item.blogDraft) prev.blogDrafts = (prev.blogDrafts || 0) + 1;" in PB)
        self.assertTrue("wait: waitUnits(items)" in PB)
        self.assertTrue("승인 대기 ' + perCount[4] + \"건 검토하기 →</button>\"" in PB)
        self.assertTrue("data-studio-pending-count" in V3)
        self.assertTrue("pendingStat.textContent = String(pendingJobsNow + pendingBlogsNow)" in V3)
        self.assertTrue("const badgeCount=pendingJobs+pendingBlogs+trendPending" in HTML)

    def test_header_title_restore_and_shorts_labels(self):
        # 헤더 컨텍스트: 오래된 '작성물' 라벨 → 현재 선택된 작업 제목, 없으면 숨김
        self.assertTrue("contextParts.push('작업 “' + title + '”')" in AP)
        self.assertTrue("작성물 “" not in AP)
        self.assertTrue("title:studioHandoff.title||''" in HTML)
        self.assertTrue("document.addEventListener('nexus:studio-board-select',event=>{" in HTML)
        # 새로고침 후 선택 주제·포맷·열린 에디터 복원
        self.assertTrue('localStorage.getItem(storeKey()' in WB)
        self.assertTrue('nexus-studio-wb:' in WB)
        self.assertTrue("window.history.replaceState(null, \"\", window.location.pathname + window.location.search + hash)" in WB)
        self.assertTrue("window.NexusProductionBoard?.selectItem?.(saved.selected, { quiet: true, source: \"restore\" })" in WB)
        self.assertTrue("window.NexusStudioWorkbench?.onView?.(name)" in HTML)
        # 쇼츠 키트: 대괄호 메타 라벨 제거 + 문장 단위 자막 분할 + 두 버튼 역할 안내 1줄
        self.assertTrue("function cleanNarrationLine(" in NLE and "function cleanSceneLabel(" in NLE)
        self.assertTrue("META_LABEL_LINE" in NLE and "META_DROP_LINE" in NLE)
        self.assertTrue("data-nle-action-help" in HTML)
        self.assertTrue("AI 자동 초안 생성</b> = 대본·장면으로 타임라인 전체를 바로 채웁니다" in HTML)
        self.assertTrue("장면별 대본·자막 만들기</b> = 첫 2초 후킹과 장면별 자막 문장을 먼저 잡아줍니다" in HTML)

    def test_globe_auto_rotation_axial_and_stop_on_interaction(self):
        # 자전처럼 경도축으로만, 서→동, 아주 느리게 (1~3°/s)
        self.assertTrue("const GLOBE_AUTO_ROTATE_DEG_PER_SEC = 2;" in CMAP)
        self.assertTrue("if (autoRotate && !drag && !target && dt > 0)" in CMAP)
        self.assertTrue("let lon = view.lon - dt * GLOBE_AUTO_ROTATE_DEG_PER_SEC;" in CMAP)
        self.assertTrue("let autoRotate = options.autoRotate !== false;" in CMAP)
        # 클릭·드래그·휠 즉시 정지 + 핸들 API + 토글 동기화
        self.assertTrue("const onDown = (event) => {\n      if (event.button !== undefined && event.button !== 0) return;\n      stopAutoRotate();" in CMAP)
        self.assertTrue("event.stopPropagation();\n      stopAutoRotate();" in CMAP)
        self.assertTrue("stopAutoRotate();\n      const wasDrag = drag.moved;" in CMAP)
        self.assertTrue("toggleAutoRotate() { return setAutoRotate(!autoRotate); }" in CMAP)
        self.assertTrue("autoRotateDegPerSec: GLOBE_AUTO_ROTATE_DEG_PER_SEC" in CMAP)
        self.assertTrue('data-globe-autorotate aria-pressed="true"' in GI)
        self.assertTrue("globeHandle.toggleAutoRotate()" in GI)
        self.assertTrue("onAutoRotateChange: (on) => syncGlobeAutoRotateButton(root, on)" in GI)
        self.assertTrue(".ngi-map-frame:not(.is-globe) [data-globe-autorotate]{display:none!important}" in GICSS)
        self.assertTrue('dictionaries.en["자동 회전"]' in I18N and 'dictionaries.ja["자동 회전"]' in I18N)

    def test_shorts_track_opens_nle_tab(self):
        self.assertTrue('new CustomEvent("nexus:studio-tab", { detail: { tab: "nle" } })' in TRACK)
        self.assertTrue('document.addEventListener("nexus:studio-open-job", function () { openTab("nle"); });' in WB)

    def test_top5_node_regression_suite(self):
        node = shutil.which("node")
        if not node:
            return
        result = subprocess.run([node, str(ROOT / "tests" / "test_top5_ux.js")], capture_output=True, text=True)
        self.assertTrue(result.returncode == 0, result.stdout + "\n" + result.stderr)
        self.assertTrue("TOP5 UX + globe regression tests passed" in result.stdout)

