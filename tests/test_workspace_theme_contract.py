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
