from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_analytics_only_shows_provider_backed_metrics_and_discloses_missing_geography():
    workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
    analytics = workspace.split('<section class="view" id="view-analytics">', 1)[1].split('<section class="view" id="view-operations">', 1)[0]
    assert 'id="analytics-kpis"' in analytics
    assert 'id="analytics-status"' in analytics
    assert 'id="analytics-channels"' in analytics
    assert 'id="refresh-analytics"' in analytics
    assert 'id="analytics-geography-status"' in analytics
    assert "현재 NEXUS Analytics에는 국가별 시청자 데이터 연결이 완료되지 않았습니다. 실제 데이터 연결 후 이 영역에 표시합니다." in analytics
    assert "대한민국 · KR" not in analytics
    assert "미국 · US" not in analytics
    assert "성과 데이터 연결 대기" not in analytics


def test_analytics_geography_availability_copy_is_localized():
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    assert '"시청자 지역 분석":"Audience geography"' in i18n
    assert '"시청자 지역 분석":"視聴者の地域分析"' in i18n
    assert "Country-level audience data is not yet integrated" in i18n
    assert "NEXUS Analyticsには国別視聴者データがまだ統合されていません。" in i18n
