import pathlib
import unittest


class WorkspaceProductionBatchUiTests(unittest.TestCase):
    def test_dashboard_exposes_local_ollama_auto_batch_action(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="production-auto-submit"', html)
        self.assertIn("로컬 AI 자동 배치 생성", html)
        self.assertIn("production-batches/auto", html)
        self.assertIn("http://127.0.0.1:8503", html)
        self.assertIn("http://localhost:8503", html)
        self.assertIn("Authorization:'Bearer '+session.access_token", html)
        self.assertIn("Local Ollama", html)
        self.assertIn("원본 마스터 예정", html)
        self.assertIn("재편집 변형 예정", html)
        self.assertIn("총 플랫폼 산출물 예정", html)
        self.assertIn("adaptationCount=Math.max(0,outputCount-masterCount)", html)
        self.assertIn("게시 전 최종 승인은 유지됩니다", html)

    def test_dashboard_is_market_first_and_batch_planner_lives_in_studio(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        dashboard = html.split('<section class="view active" id="view-dashboard">', 1)[1].split('<section class="view" id="view-discovery">', 1)[0]
        studio = html.split('<section class="view" id="view-studio">', 1)[1].split('<section class="view" id="view-review">', 1)[0]
        self.assertIn('id="global-intelligence-root"', dashboard)
        self.assertNotIn('class="market-hero"', dashboard)
        self.assertNotIn('class="nexus-global-banner"', dashboard)
        intelligence = pathlib.Path("frontend/global-intelligence.js").read_text(encoding="utf-8")
        self.assertIn('class="ngi-shell ngi-five-area"', intelligence)
        self.assertIn("글로벌 트렌드 인텔리전스", intelligence)
        self.assertIn("분석 신뢰도 및 데이터 품질", intelligence)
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
        intelligence = pathlib.Path("frontend/global-intelligence.js").read_text(encoding="utf-8")
        self.assertIn("scope:rawTrendData.scope||", html)
        self.assertIn("data.scope", intelligence)
        self.assertIn("fallback_scan", intelligence)
        self.assertIn("저장 + 실시간 공개 피드", intelligence)
        self.assertIn("보충 수집", intelligence)
        self.assertIn("t.source_status==='failed'", html)


if __name__ == "__main__":
    unittest.main()
