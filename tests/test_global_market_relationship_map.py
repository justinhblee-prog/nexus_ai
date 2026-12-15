from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_authenticated_intelligence_api_reads_validated_market_relationships():
    api = (ROOT / "api_server.py").read_text(encoding="utf-8")
    rest = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")
    assert '"public_trend_market_relationships"' in rest
    assert 'snapshot["relationships"] = relationships' in api
    assert 'evidence_ids' in api
    assert 'parsed_evidence_url.scheme.lower() == "https"' in api
    assert '"created_at": None' in api


def test_global_map_draws_only_explicit_evidence_backed_relationships():
    js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert "data-map-propagation-routes" in js
    assert "data-map-relationship-evidence" in js
    assert "evidenceCoversBothEndpoints" in js
    assert "evidenceMatchesSelectedTrend" in js
    assert 'relationship?.status === "observed_relationship"' in js
    assert ".ngi-propagation-route" in css

def test_country_selection_keeps_world_map_mounted_and_updates_only_detail_panel():
    js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'load(code, { preserveMap: true })' in js
    assert 'if (preserveMap) {\n          updateMapDetail(data, region);\n          return data;' in js
    assert 'detail?.setAttribute("aria-busy", "true")' in js
    assert 'root.innerHTML = \'<div class="ngi-loading ngi-loading-state"' in js
    assert 'detail?.removeAttribute("aria-busy")' in js

def test_country_selection_filters_discovery_cards_without_replacing_map():
    js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'data-country="${esc(String(trend.country_code || "GLOBAL").toUpperCase())}"' in js
    assert 'card.dataset.country === region' in js
    assert 'countryFilter.value = region' in js
    assert 'load(code, { preserveMap: true })' in js

def test_global_map_accessible_region_label_is_localized_for_english_and_japanese():
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    assert 'dictionaries.en["Interactive world market map"]="Interactive world market map"' in i18n
    assert 'dictionaries.ja["Interactive world market map"]="世界市場マップ"' in i18n
    assert 'aria-label="Interactive world market map"' in (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")



def test_global_map_headings_and_regions_are_localized_for_supported_locales():
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    assert 'dictionaries.en["GLOBAL MARKET MAP"]="GLOBAL MARKET MAP"' in i18n
    assert 'dictionaries.ja["GLOBAL MARKET MAP"]="グローバル市場マップ"' in i18n
    assert 'dictionaries.en["MARKET INTELLIGENCE"]="MARKET INTELLIGENCE"' in i18n
    assert 'dictionaries.ja["MARKET INTELLIGENCE"]="市場インテリジェンス"' in i18n
    assert 'dictionaries.ja["AMERICAS"]="南北アメリカ"' in i18n
    assert 'dictionaries.ja["EUROPE / AFRICA"]="ヨーロッパ／アフリカ"' in i18n
    assert 'dictionaries.ja["ASIA PACIFIC"]="アジア太平洋"' in i18n


def test_dynamic_map_coverage_counts_keep_localizable_text_nodes():
    ui = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    assert '${number(NEXUS_WORLD_COUNTRIES.length)}<span>개 국가 경계 ·</span>' in ui
    assert '${number(mapPoints.length)}<span>개 수집 대상 시장</span>' in ui
    assert 'dictionaries.en["개 국가 경계 ·"]="country boundaries ·"' in i18n
    assert 'dictionaries.ja["개 국가 경계 ·"]="か国の国境 ·"' in i18n
    assert 'dictionaries.en["개 수집 대상 시장"]="markets monitored"' in i18n
    assert 'dictionaries.ja["개 수집 대상 시장"]="監視対象市場"' in i18n
