"""Contract checks for the translation auth fix and pre-approval preview flow.

1. GET /api/hosted/workspaces/{id}/translate binds repeated ?q= query params
   through FastAPI (Query()) and legacy HS256 verification is cached/shared so a
   page-load burst does not exhaust Supabase Auth's /user quota and turn later
   requests into 401s.
2. The browser keeps the Supabase session token fresh and pushes refreshed
   tokens to the mounted intelligence dashboard (translation queue included).
3. Intelligence → Studio → Approval · Publish is one connected flow:
   - the flow bridge shows the active step and the handed-off topic
   - the Studio shows which trend/format was handed off
   - creating a job moves the flow to approval with a next-step hint
4. Approval · Publish exposes a full pre-approval preview modal:
   - pending video jobs: target channel, video/storyboard, scenes, captions,
     voice script, platform titles/descriptions/hashtags, approve / revise
     (send back to Studio) / reject
   - pending Naver/Tistory blog posts: title, formatted body (headings, tables,
     lists, quotes), images, Coupang/affiliate link + disclosure, tags, and
     approve / revise / reject
"""
from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from tests.js_probe import node_binary

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace.html"
GI_JS = ROOT / "frontend" / "global-intelligence.js"
PREVIEW_JS = ROOT / "frontend" / "approval-preview.js"
PUBLISH_JS = ROOT / "frontend" / "publish-status.js"
AUTH = ROOT / "hosted_auth.py"
API = ROOT / "api_server.py"


class TranslationAuthFixContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = API.read_text(encoding="utf-8")
        cls.auth = AUTH.read_text(encoding="utf-8")
        cls.ui = WORKSPACE.read_text(encoding="utf-8")
        cls.gi = GI_JS.read_text(encoding="utf-8")

    def test_translate_route_binds_repeated_q_as_fastapi_query_parameters(self):
        self.assertIn("from fastapi import FastAPI, BackgroundTasks, HTTPException, Query, Request", self.api)
        self.assertIn("q: list[str] | None = Query(default=None)", self.api)
        self.assertNotIn("def hosted_workspace_translate(workspace_id: str, request: Request, q: list[str] | None = None", self.api)

    def test_legacy_token_verification_is_cached_and_single_flight(self):
        self.assertIn("class HostedAuthUnavailableError(HostedAuthError)", self.auth)
        self.assertIn("_LEGACY_VERIFICATION_CACHE_TTL_SECONDS", self.auth)
        self.assertIn("def clear_verification_cache()", self.auth)
        self.assertIn("_LEGACY_VERIFICATION_IN_FLIGHT", self.auth)
        self.assertIn("in_flight.wait(timeout=_LEGACY_VERIFICATION_WAIT_SECONDS)", self.auth)
        self.assertIn("if response.status_code == 429 or response.status_code >= 500:", self.auth)
        self.assertIn("if isinstance(exp, (int, float)) and not isinstance(exp, bool) and exp <= now:", self.auth)
        self.assertIn("except HostedAuthUnavailableError:", self.api)
        self.assertIn('"Supabase Auth verification is temporarily unavailable"', self.api)

    def test_browser_session_refresh_propagates_to_api_and_translation_requests(self):
        self.assertIn("let {data:{session},error}=await sb.auth.getSession()", self.ui)
        self.assertIn("sb.auth.onAuthStateChange((_event,nextSession)=>{if(nextSession&&nextSession.access_token){session=nextSession;window.NexusGlobalIntelligence?.setAccessToken?.(nextSession.access_token)}});", self.ui)
        self.assertIn("let applyRefreshedAccessToken = null;", self.gi)
        self.assertIn("accessToken: initialAccessToken", self.gi)
        self.assertIn("let accessToken = initialAccessToken;", self.gi)
        self.assertIn("applyRefreshedAccessToken = (next) => { accessToken = next; };", self.gi)
        self.assertIn("applyRefreshedAccessToken?.(next);", self.gi)
        self.assertIn("if (translationContext) translationContext.accessToken = next;", self.gi)
        self.assertIn("const setAccessToken = (token) =>", self.gi)
        self.assertIn("window.NexusGlobalIntelligence = { mount, render, setAccessToken };", self.gi)


class ApprovalPreviewFlowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = WORKSPACE.read_text(encoding="utf-8")
        cls.preview = PREVIEW_JS.read_text(encoding="utf-8")
        cls.publish = PUBLISH_JS.read_text(encoding="utf-8")

    def test_workspace_loads_preview_module_and_exposes_flow_elements(self):
        self.assertIn('<script src="/frontend/approval-preview.js"></script>', self.ui)
        self.assertIn('id="nexus-flow-bridge" data-flow-bridge hidden', self.ui)
        self.assertIn('id="approval-preview-root"', self.ui)
        self.assertIn('id="studio-handoff-banner"', self.ui)
        self.assertIn('id="review-blog-section"', self.ui)
        self.assertIn('id="review-blog-queue"', self.ui)

    def test_intelligence_to_studio_handoff_is_announced_in_studio_and_bridge(self):
        self.assertIn("function setStudioHandoff(detail)", self.ui)
        self.assertIn("function renderStudioHandoffBanner()", self.ui)
        self.assertIn("function renderWorkflowBridge()", self.ui)
        self.assertIn("setStudioHandoff({topic,platform,format:isBlog?'blog':'video'});go('studio');", self.ui)
        self.assertIn("document.dispatchEvent(new CustomEvent('nexus:studio-draft',{detail:studioBatchDraft(items[0])}))", self.ui)
        self.assertIn("const studioBatchDraft=item=>({topic:String(item.topic).trim()", self.ui)
        self.assertIn("setStudioHandoff({topic:trend.topic,format:'video',platform:''});", self.ui)
        self.assertIn("01 발견 → 02 제작 연결됨", self.ui)
        self.assertIn("data-studio-handoff-topic", self.ui)
        self.assertIn("function renderStudioTrendContext()", self.ui)
        self.assertIn("인텔리전스에서 보낸 트렌드", self.ui)
        self.assertIn("data-flow-step", self.preview)
        self.assertIn("function flowBridgeHtml(model)", self.preview)

    def test_job_creation_links_to_approval_with_preview_hint(self):
        handler_lines = [line for line in self.ui.splitlines() if line.startswith("$('create-form').onsubmit=")]
        self.assertEqual(len(handler_lines), 1)
        handler = handler_lines[0]
        self.assertEqual(handler.count("await loadStudioProject(result.job.job_id,result.job.stage)"), 1)
        self.assertIn("workflowState={...workflowState,stage:'submitted'", handler)
        self.assertIn("renderWorkflowBridge();", handler)
        self.assertIn("승인 · 배포 화면에서 작성물을 미리 본 뒤 승인하세요.", handler)

    def test_pending_review_job_exposes_pre_approval_preview_button(self):
        self.assertIn('data-approval-preview="\'+esc(j.job_id)+\'">승인 전 미리보기</button>', self.ui)
        self.assertIn("/api/hosted/jobs/'+jobId+'/platform-variants", self.ui)
        self.assertIn("/api/hosted/jobs/'+jobId+'/preview", self.ui)
        self.assertIn("/jobs/'+jobId+'/studio-project", self.ui)
        self.assertIn("function openJobApprovalPreview(jobId)", self.ui)
        self.assertIn("aprLib.renderVideoPreview({job,variants:extras.variants,channel,project:extras.project,signed_url:extras.signedUrl})", self.ui)
        self.assertIn("data-ap-modal-approve", self.ui)
        self.assertIn("data-ap-modal-revise", self.ui)
        self.assertIn("data-ap-modal-reject", self.ui)
        self.assertIn("function sendJobToStudio(job)", self.ui)
        self.assertIn("format:'revision'", self.ui)

    def test_blog_posts_have_full_preview_and_decisions_before_publish(self):
        self.assertIn("function renderBlogPreview(input)", self.preview)
        self.assertIn("function renderMarkdown(markdown)", self.preview)
        self.assertIn("data-ap-blog-title", self.preview)
        self.assertIn("data-ap-blog-body", self.preview)
        self.assertIn("data-ap-md-table", self.preview)
        self.assertIn("data-ap-blog-image", self.preview)
        self.assertIn("data-ap-affiliate", self.preview)
        self.assertIn("data-ap-blog-tags", self.preview)
        self.assertIn("function openBlogApprovalPreview(postId)", self.ui)
        self.assertIn("function decideBlogItem(item,decision,options)", self.ui)
        self.assertIn("function sendBlogDraftToStudio(item)", self.ui)
        self.assertIn("data-blog-preview=", self.ui)
        self.assertIn("data-blog-approve=", self.ui)
        self.assertIn("data-blog-reject=", self.ui)
        self.assertIn("data-blog-revise=", self.ui)
        self.assertIn("naver-blog/drafts", self.ui)
        self.assertIn("error.status = response.status", self.publish)

    def test_video_preview_covers_channel_storyboard_captions_and_platform_metadata(self):
        self.assertIn("function renderVideoPreview(input)", self.preview)
        self.assertIn("function parseScenes(script)", self.preview)
        self.assertIn("data-ap-video-target", self.preview)
        self.assertIn("비공개 업로드", self.preview)
        self.assertIn("data-ap-video-scene", self.preview)
        self.assertIn("data-ap-video-captions", self.preview)
        self.assertIn("data-ap-video-script", self.preview)
        self.assertIn("data-ap-video-variant", self.preview)
        self.assertIn("data-ap-variant-title", self.preview)
        self.assertIn("data-ap-variant-description", self.preview)
        self.assertIn("data-ap-variant-hashtags", self.preview)

    def test_approval_preview_node_unit_suite_passes(self):
        node = node_binary()
        if not node:
            self.skipTest("Node runtime is not available")
        completed = subprocess.run(
            [node, str(ROOT / "tests" / "test_approval_preview.js")],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[:2000])
        self.assertIn("NEXUS_APPROVAL_PREVIEW: all checks passed", completed.stdout)


if __name__ == "__main__":
    unittest.main()
