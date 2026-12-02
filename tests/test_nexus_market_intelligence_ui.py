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
            self.assertIn('value="' + region + '"', self.html)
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

    def test_dashboard_distinguishes_live_public_feed_fallback_from_persisted_signals(self):
        self.assertIn("실시간 공개 피드에서 확인한 신호를 표시 중입니다.", self.html)
        self.assertIn("저장된 신호와 실시간 공개 피드 보충 데이터를 함께 표시 중입니다.", self.html)
        self.assertIn("저장 수집 워커 상태:", self.html)

    def test_dashboard_creation_copy_is_platform_neutral(self):
        self.assertIn("새 콘텐츠 제작", self.html)
        self.assertIn("첫 콘텐츠를 제작할 수 있습니다.", self.html)
        self.assertNotIn("새 Shorts 제작", self.html)
        self.assertNotIn("첫 Shorts를 제작할 수 있습니다.", self.html)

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
        self.assertIn('external-tts-consent', self.html)
        self.assertIn('external_tts_consent:true', self.html)
        self.assertIn('외부 TTS 전송은 기본 차단됩니다', self.html)
        self.assertIn('대본 텍스트가 Microsoft Edge TTS로 전송되며 실패하면 Google TTS로 전송될 수 있습니다', self.html)
        self.assertIn('/voice-preview', self.html)
        self.assertIn('audio_base64', self.html)
        self.assertIn('player.src=', self.html)
        self.assertIn('voice_rate:', self.html)
        self.assertIn('voice_pitch:', self.html)

    def test_country_signal_can_open_creator_studio_with_selected_topic(self):
        self.assertIn('data-start-trend=', self.html)
        self.assertIn('b.dataset.startTrend', self.html)
        self.assertIn("go('studio')", self.html)

    def test_dashboard_hot_signal_has_direct_studio_creation_action(self):
        self.assertIn('data-start-hot-trend=', self.html)
        self.assertIn('이 트렌드로 제작', self.html)
        self.assertIn('document.querySelectorAll(\'[data-start-hot-trend]\')', self.html)
        self.assertIn('openStudioForTrend(trend)', self.html)
        self.assertIn('function openStudioForTrend(trend)', self.html)
        self.assertIn('selectedTrendContext={', self.html)

    def test_trend_source_links_require_absolute_credential_free_https(self):
        self.assertIn('function safeExternalUrl(value)', self.html)
        self.assertIn("if(!/^https:\\/\\//i.test(raw))return null", self.html)
        self.assertIn("url.username||url.password", self.html)
        self.assertIn("safeExternalUrl(t.source_url)", self.html)
        self.assertIn("safeExternalUrl(ctx.source_url)", self.html)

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

    def test_core_workspaces_share_theme_identity_but_change_context_and_surface(self):
        for view, phrases in {
            "discovery": ("YOUR DAILY MIX · MARKET SIGNALS", "IDEA BOARD · DISCOVER & SAVE", "SIGNAL EXPLORER · SOURCE TRACE", "MARKET DISCOVERY"),
            "studio": ("CREATE YOUR NEXT HIT", "STORYBOARD YOUR IDEA", "PRODUCTION CANVAS", "CONTENT WORKSPACE"),
            "review": ("RELEASE CHECK · HUMAN APPROVAL", "CURATE BEFORE PUBLISH", "QUALITY CONTROL · REVIEW GATE", "REVIEW & APPROVAL"),
            "publishing": ("DELIVERY QUEUE · PRIVATE BY DEFAULT", "DESTINATION COLLECTIONS", "DISTRIBUTION PIPELINE", "PUBLISHING OVERVIEW"),
        }.items():
            self.assertIn('data-workspace-intro="' + view + '"', self.html)
            for phrase in phrases:
                self.assertIn(phrase, self.html)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(':root[data-theme="' + theme + '"] .theme-workspace-intro', self.html)
        self.assertIn(':root[data-theme="runwayml"] #view-studio .studio-editor', self.html)
        self.assertIn(':root[data-theme="pinterest"] #view-discovery #trends .trend', self.html)

    def test_every_theme_keeps_trend_signals_actionable_on_dashboard(self):
        for prefix in (
            "spotify:['market','signals'",
            "pinterest:['market','crossmarket','category','signals'",
            "runwayml:['market','coverage','timeline','comparison','signals'",
            "apple:['market','signals'",
        ):
            self.assertIn(prefix, self.html)
        self.assertIn('data-start-hot-trend=', self.html)
        self.assertIn('이 트렌드로 제작', self.html)

    def test_each_layout_has_its_own_dashboard_content_focus_and_panel_composition(self):
        for theme, copy in (
            ("spotify", "NOW PLAYING · TREND SIGNALS"),
            ("pinterest", "DISCOVER · GLOBAL INTEREST BOARD"),
            ("runwayml", "INTELLIGENCE CANVAS · SOURCE DATA"),
            ("apple", "GLOBAL MARKET OVERVIEW"),
        ):
            self.assertIn('data-theme-copy="' + theme + '"', self.html)
            self.assertIn(copy, self.html)
            self.assertIn(':root[data-theme="' + theme + '"] .theme-dashboard-context', self.html)
            self.assertIn(':root[data-theme="' + theme + '"] #view-dashboard>.theme-dashboard-context{grid-row:2}', self.html)
        self.assertIn(':root[data-theme="pinterest"] #market-hot-signals{display:grid;grid-template-columns:repeat(2', self.html)
        self.assertIn(':root[data-theme="runwayml"] .global-analysis-grid .card', self.html)
        self.assertIn(':root[data-theme="apple"] .theme-dashboard-context span{font-size:16px', self.html)
        self.assertIn('Shared grid defaults; each product theme below overrides dashboard hierarchy and content emphasis.', self.html)

    def test_named_theme_palettes_override_legacy_layout_colors(self):
        expected = {
            "spotify": ("--accent:#1ed760", "--bg:#080d0b", "--panel:#121a16"),
            "pinterest": ("--accent:#e60023", "--bg:#fffaf7", "--panel:#fff"),
            "runwayml": ("--accent:#c9ccd1", "--bg:#08090a", "--panel:#111315"),
            "apple": ("--accent:#0066cc", "--bg:#f5f6f8", "--panel:#fff"),
        }
        for theme, tokens in expected.items():
            self.assertIn(':root[data-theme="' + theme + '"]{color-scheme:', self.html)
            for token in tokens:
                self.assertIn(token, self.html)
        self.assertIn(':root[data-theme="apple"] .sidebar{background:#fff', self.html)
        self.assertIn(':root[data-theme="runwayml"] .sidebar{background:#0a0b0c', self.html)

    def test_custom_accent_is_preserved_when_settings_are_applied_and_saved(self):
        self.assertIn("accent:$('accent-color').value", self.html)
        self.assertIn("accent:settings.accent||themeAccentMap[selectedTheme]", self.html)
        self.assertIn("$('accent-color').oninput", self.html)
        self.assertIn("const selectLayout=next=>", self.html)
        self.assertIn("followsThemeDefault=currentAccent===String(themeAccentMap[previousTheme]", self.html)
        self.assertIn("if(followsThemeDefault||!settings.accent)settings.accent=themeAccentMap[nextTheme]", self.html)
        self.assertIn("settings.accent=themeAccentMap[settings.theme]", self.html)

    def test_four_layouts_apply_distinct_product_themes_and_dashboard_content(self):
        self.assertIn("layoutThemeMap={intelligence:'spotify',creator:'pinterest',global:'runwayml',operations:'apple'}", self.html)
        self.assertIn("document.documentElement.dataset.theme=settings.theme", self.html)
        self.assertIn("A · Spotify", self.html)
        self.assertIn("B · Pinterest", self.html)
        self.assertIn("C · RunwayML", self.html)
        self.assertIn("D · Apple", self.html)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(':root[data-layout][data-theme="' + theme + '"]', self.html)
        self.assertIn(':root[data-layout][data-theme="pinterest"] #trends{display:block;columns:2', self.html)
        self.assertIn(':root[data-layout="creator"] .app{grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr);align-content:stretch}', self.html)
        self.assertIn(':root[data-layout][data-theme="runwayml"] .global-analysis-grid{grid-template-columns:repeat(3', self.html)
        self.assertIn(':root[data-layout][data-theme="apple"] .global-analysis-grid{grid-template-columns:repeat(2', self.html)
        self.assertIn("NEXUS의 데이터와 제작 기능은 동일하게 유지됩니다.", self.html)
        self.assertNotIn("settings={...settings,theme:'nexus',accent:'#4d8dff'", self.html)

if __name__ == "__main__":
    unittest.main()

