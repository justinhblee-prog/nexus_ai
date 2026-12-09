from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class NexusMarketIntelligenceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_country_market_panels_and_filters_are_present(self):
        for region in ("KR", "US", "JP", "GB"):
            self.assertIn("'" + region + "'", self.html)
        self.assertIn("coverageRegions=Array.isArray(result.country_coverage)", self.html)
        self.assertIn("regionCodes=[...new Set([...coverageRegions,...observedRegions]", self.html)
        self.assertNotIn('<option value="KR">대한민국</option>', self.html)
        self.assertIn("function renderMarketIntelligence()", self.html)
        self.assertIn("market.signal_count", self.html)
        self.assertIn("market.source_count", self.html)
        self.assertIn("실시간 공개 피드", self.html)
        self.assertIn("현재 시점 스냅샷만 제공", self.html)
        self.assertIn("signal_count", self.html)
        self.assertIn('id="trend-source-filter"', self.html)
        self.assertIn("source===", self.html)
        self.assertIn("growth_signal_count", self.html)
        self.assertIn("function trendSparkline(item)", self.html)
        self.assertIn("b.closest('.item')?.querySelector", self.html)
        self.assertIn("동일 출처 성장", self.html)

    def test_dashboard_discloses_worker_activation_and_missing_live_scan(self):
        self.assertIn('id="market-operational-status"', self.html)
        self.assertIn("data.overview?.worker_activation?.trends", self.html)
        self.assertIn("수집 워커 비활성", self.html)
        self.assertIn("프로세스 상태 미확인", self.html)
        self.assertIn("아직 저장된 트렌드 스캔이 없습니다.", self.html)

    def test_market_rank_is_not_misrepresented_as_cross_source_viral_rank(self):
        self.assertIn("ranking_basis", self.html) if "ranking_basis" in self.html else self.assertIn("출처 내 순위", self.html)
        self.assertIn("국가 간 종합 순위 아님", self.html)
        self.assertIn("성장률 데이터 없음", self.html)

    def test_selected_signal_moves_to_studio_and_is_submitted_with_script(self):
        self.assertIn("data-start-trend=", self.html)
        self.assertIn("go('studio')", self.html)
        self.assertIn('id="studio-script"', self.html)
        self.assertIn('id="studio-scenes"', self.html)
        self.assertIn("const studio_settings={voice_profile:", self.html)
        self.assertIn("payload={channel_id,topic,title,script,platform_ids,platform_locales,studio_settings}", self.html)

    def test_voice_preview_control_calls_tenant_scoped_api_and_plays_ephemeral_audio(self):
        self.assertIn('voice-preview-generate', self.html)
        self.assertIn('/voice-preview', self.html)
        self.assertIn('audio_base64', self.html)
        self.assertIn('player.src=', self.html)
        self.assertIn('voice_rate:', self.html)
        self.assertIn('voice_pitch:', self.html)

    def test_country_signal_can_open_creator_studio_with_selected_topic(self):
        self.assertIn('data-start-trend=', self.html)
        self.assertIn('b.dataset.startTrend', self.html)
        self.assertIn("go('studio')", self.html)

    def test_voice_caption_and_scene_settings_are_submitted_to_backend(self):
        self.assertIn('id="studio-voice"', self.html)
        self.assertIn('id="studio-voice-rate"', self.html)
        self.assertIn('id="studio-voice-pitch"', self.html)
        self.assertIn('id="studio-caption"', self.html)
        self.assertIn('id="studio-caption-language"', self.html)
        self.assertIn('scene_plan:', self.html)
        self.assertIn('id="studio-scene-timeline"', self.html)


    def test_global_coverage_and_cross_market_analytics_are_present(self):
        self.assertIn('id="global-market-kpis"', self.html)
        self.assertIn('id="country-coverage-list"', self.html)
        self.assertIn("coverageCodes=[...new Set([...Object.keys(nameMap)", self.html)
        self.assertIn("'not_observed'", self.html)
        self.assertIn('<details class="coverage-details" open>', self.html)
        self.assertIn('configured_region_codes', self.html) if 'configured_region_codes' in self.html else self.assertIn('coverageRows', self.html)
        self.assertIn('id="cross-market-topics"', self.html)
        self.assertIn('id="category-breakdown"', self.html)
        self.assertIn('category_summary', self.html)
        self.assertIn('global_summary', self.html)
        self.assertIn('configured_market_count', self.html)
        self.assertIn('cross_market_topics', self.html)
        self.assertIn('coverage_status', self.html)
        self.assertIn('미관측 시장은 트렌드가 없다는 뜻이 아닙니다', self.html)


    def test_mobile_trend_cards_keep_text_column_full_width(self):
        self.assertIn("@media(max-width:680px)", self.html)
        self.assertIn("#trends .trend{grid-template-columns:minmax(0,1fr);width:100%;min-width:0}", self.html)
        self.assertIn("#trends .trend .item-main{width:100%;min-width:0}", self.html)
        self.assertIn("#trends .trend .toolbar{display:flex;width:100%;min-width:0;flex-wrap:wrap", self.html)

    def test_discovery_filters_cover_category_momentum_freshness_and_dynamic_markets(self):
        self.assertIn('id="trend-category-filter"', self.html)
        self.assertIn('id="trend-momentum-filter"', self.html)
        self.assertIn('id="trend-freshness-filter"', self.html)
        self.assertIn("trends?limit=500", self.html)
        self.assertIn("trends?period='+period+'&limit=500", self.html)
        self.assertIn("result.inventory_truncated", self.html)
        self.assertIn("category==='ALL'||String(t.category||t.topic_category||'other').trim()===category", self.html)
        self.assertIn("momentum==='rising'&&hasGrowth&&growth>0", self.html)
        self.assertIn("momentum==='falling'&&hasGrowth&&growth<0", self.html)
        self.assertIn("isStale=Boolean(t.stale)", self.html)
        self.assertIn("freshness==='stale'&&isStale", self.html)
        self.assertIn("freshness==='failed'&&isFailed", self.html)
        self.assertIn("coverageRegions=Array.isArray(result.country_coverage)", self.html)
        self.assertIn("regionCodes=[...new Set([...coverageRegions,...observedRegions]", self.html)
        self.assertIn("new Intl.DisplayNames([settings.locale||'ko'],{type:'region'})", self.html)
        self.assertNotIn('<option value="KR">대한민국</option>', self.html)
        self.assertNotIn('<option value="US">미국</option>', self.html)
        self.assertIn("function trendSparkline(item)", self.html)
        self.assertIn("source_rank", self.html)
        self.assertIn("growth_pct", self.html)


if __name__ == "__main__":
    unittest.main()

