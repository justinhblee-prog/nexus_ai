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
    # The map is only replaced on the first load; later market selections keep the
    # mounted world map and refresh the live detail panel in place.
    assert 'const initialLoad = Boolean(options.initial) || !existingDetail;' in js
    assert 'existingDetail.setAttribute("aria-busy", "true")' in js
    # A local DEMO payload paints as-is; otherwise the cached snapshot or the empty
    # complete layout is painted first. Both keep the map mounted on later selections.
    assert 'paint(samplePayload || (cachedSnapshot ? cachedSnapshot.payload : emptyIntelligenceSnapshot(pipeline)), normalizedRegion);' in js
    assert 'const cachedSnapshot = options.skipCache || normalizedRegion || samplePayload ? null : readIntelligenceCache(workspaceId);' in js
    assert 'detail.removeAttribute("aria-busy")' in js
    assert 'nextDetail.removeAttribute("aria-busy")' in js
    assert 'liveDetail.replaceWith(nextDetail)' in js

def test_country_selection_filters_discovery_cards_without_replacing_map():
    js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    # Discovery cards carry their trend index; the shared filter hides cards whose
    # trend country does not match, so map selection never re-renders the map.
    assert 'const item = trends[Number(card.dataset.index)];' in js
    assert 'country && item.country_code !== country' in js
    assert 'countryFilter.value = [...countryFilter.options].some((option) => option.value === normalizedRegion)' in js
    assert 'root.__nexusApplyTrendFilters?.();' in js

def test_global_map_accessible_region_label_is_localized_for_english_and_japanese():
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'dictionaries.en["세계 시장 지도"]="World market map"' in i18n
    assert 'dictionaries.ja["세계 시장 지도"]="世界市場マップ"' in i18n
    assert 'aria-label="${esc(tr("세계 시장 지도"))}"' in js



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
    # countLabel keeps the number and the unit separate so the unit stays a
    # dictionary lookup in every locale (" · " joins the two counts).
    assert 'countLabel(NEXUS_WORLD_COUNTRIES.length, "개 국가 경계")' in ui
    assert 'countLabel(mapPoints.length, "개 수집 대상 시장")' in ui
    assert 'const countLabel = (value, unitKey) => `${number(value)}${activeLocale() === "en" ? " " : ""}${tr(unitKey)}`;' in ui
    assert 'dictionaries.en["개 국가 경계"]="country borders"' in i18n
    assert 'dictionaries.ja["개 국가 경계"]="か国の境界"' in i18n
    assert 'dictionaries.en["개 수집 대상 시장"]="markets monitored"' in i18n
    assert 'dictionaries.ja["개 수집 대상 시장"]="監視対象市場"' in i18n


# pytest-style module contracts: register the plain ``test_*`` functions with
# ``unittest discover`` so they actually execute in CI.
try:
    from unittest_compat import load_tests_for
except ImportError:
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
