from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[1] / "workspace.html"


def test_four_brand_themes_are_selectable_and_visible():
    source = WORKSPACE.read_text(encoding="utf-8")
    for theme in ("spotify", "pinterest", "runwayml", "apple"):
        assert f'data-visual-theme="{theme}"' in source
        assert f':root[data-theme="{theme}"]' in source
    assert ".appearance-customization{display:none!important;}" not in source
    assert ".visual-theme-setting,:root[data-layout] .appearance-customization{display:none!important}" not in source


def test_apply_settings_preserves_selected_theme_and_preferences():
    source = WORKSPACE.read_text(encoding="utf-8")
    start = source.index("function applySettings()")
    end = source.index("function syncSettings()", start)
    apply_settings = source[start:end]
    assert "dataset.theme=settings.theme||'spotify'" in apply_settings
    assert "dataset.card=settings.card||'rounded'" in apply_settings
    assert "dataset.density=settings.density||'comfortable'" in apply_settings
    assert "settings={...settings,theme:'nexus'" not in apply_settings
    assert "accent:'#4d8dff',card:'rounded'" not in apply_settings


def test_layouts_explain_distinct_dashboard_perspectives():
    source = WORKSPACE.read_text(encoding="utf-8")
    for phrase in ("국가별 트렌드와 기회 지표", "브리프와 제작 흐름", "국가·출처·점수·변화", "작업 큐·승인·워커"):
        assert phrase in source

def test_social_account_panels_validate_provider_payload_shapes_before_rendering():
    source = WORKSPACE.read_text(encoding="utf-8")
    start = source.index("async function loadSocialAccounts()")
    end = source.index("async function startSocialConnect(", start)
    handler = source[start:end]
    assert "const readItems=(result)=>" in handler
    assert "Array.isArray(items)" in handler
    assert "item&&typeof item==='object'&&!Array.isArray(item)" in handler
    assert "const platforms=readItems(platformResult)" in handler
    assert "const connections=readItems(connectionResult)" in handler
    assert "const channels=readItems(channelResult)" in handler
    assert "if(platforms===null)errors.push('플랫폼 상태 조회 실패')" in handler
    assert "if(connections===null)errors.push('연결 계정 조회 실패')" in handler
    assert "if(channels===null)errors.push('게시 채널 조회 실패')" in handler
