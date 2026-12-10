import pathlib
import unittest


class WorkspaceProductionBatchUiTests(unittest.TestCase):
    def test_dashboard_exposes_local_ollama_auto_batch_action(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="production-auto-submit"', html)
        self.assertIn("로컬 AI 자동 배치 생성", html)
        self.assertIn("production-batches/auto", html)
        self.assertIn('id="production-approved-trends"', html)
        self.assertIn("trend_approval_ids:trendApprovalIds", html)
        self.assertIn("approved_trend_approvals:'1차 승인 완료 트렌드'", html)
        self.assertIn("production_approval_status", html)
        self.assertIn("esc(approvalLabel)", html)
        self.assertIn("esc(payload.execution_status||batch.status||'queued_for_render')", html)
        self.assertIn("rejected:'최종 제작 승인 거절'", html)
        self.assertIn("approved:'최종 제작 승인 완료'", html)
        self.assertIn("not_required:'관리자 생성'", html)
        self.assertIn("최종 제작 승인 대기", html)
        self.assertIn("최종 제작 승인 거절", html)
        self.assertIn("status==='approved'", html)
        self.assertIn("if(!trendApprovalIds.length)", html)
        self.assertIn("approvals.filter(item=>item.status==='approved'&&item.approval_id)", html)
        self.assertNotIn('multiple size="4" required', html)
        self.assertIn("http://127.0.0.1:28503", html)
        self.assertIn("http://localhost:28503", html)
        self.assertNotIn("228503", html)
        self.assertIn("Authorization:'Bearer '+session.access_token", html)
        self.assertIn("Local Ollama", html)
        self.assertIn("원본 마스터 예정", html)
        self.assertIn("재편집 변형 예정", html)
        self.assertIn("총 플랫폼 산출물 예정", html)
        self.assertIn("adaptationCount=Math.max(0,outputCount-masterCount)", html)
        self.assertIn("게시 전 최종 승인은 유지됩니다", html)


    def test_dashboard_is_market_first_and_batch_planner_lives_in_studio(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        dashboard = html.split('<section class="view active" id="view-dashboard">', 1)[1].split(
            '<section class="view" id="view-discovery">', 1
        )[0]
        studio = html.split('<section class="view" id="view-studio">', 1)[1].split(
            '<section class="view" id="view-review">', 1
        )[0]
        self.assertIn('class="market-hero"', dashboard)
        self.assertNotIn('id="production-planner"', dashboard)
        self.assertIn('id="production-planner"', studio)
        self.assertIn('id="studio-script"', studio)
        self.assertIn('id="studio-voice"', studio)
        self.assertIn('id="studio-caption"', studio)
        self.assertIn('id="studio-scene-timeline"', studio)
        self.assertIn('id="voice-preview-generate"', studio)
        self.assertIn('id="voice-preview-audio"', studio)
        self.assertIn('id="studio-preview-title"', studio)
        self.assertIn('id="studio-preview-caption"', studio)
        self.assertIn("'/voice-preview'", html)
        self.assertIn("LIVE STORYBOARD PREVIEW", studio)

    def test_production_plan_distinguishes_account_connection_from_publishing(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn("계정 연결 가능", html)
        self.assertIn("게시 어댑터 미완료", html)
        self.assertIn("비공개 게시 어댑터 준비", html)

    def test_docker_api_service_receives_local_ollama_generation_settings(self):
        compose = pathlib.Path("docker-compose.yml").read_text(encoding="utf-8")
        api_service = compose.split("  hosted-render-worker:", 1)[0]
        self.assertIn("NEXUS_OLLAMA_BASE_URL: ${NEXUS_OLLAMA_BASE_URL:-}", api_service)
        self.assertIn("NEXUS_OLLAMA_MODEL: ${NEXUS_OLLAMA_MODEL:-qwen2.5:7b}", api_service)
        self.assertIn("NEXUS_OLLAMA_TIMEOUT_SECONDS: ${NEXUS_OLLAMA_TIMEOUT_SECONDS:-180}", api_service)


    def test_market_freshness_identifies_mixed_shared_and_fallback_feeds(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn("저장 + 실시간 공개 피드", html)
        self.assertIn("result.fallback_scan?.status", html)
        self.assertIn("보충 ", html)
        self.assertIn("출처 상태 미확인", html)
        self.assertIn("t.source_status==='failed'", html)

if __name__ == "__main__":
    unittest.main()
