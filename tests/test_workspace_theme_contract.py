from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[1] / "workspace.html"


def test_four_brand_themes_are_selectable_and_visible():
    source = WORKSPACE.read_text(encoding="utf-8")
    for theme in ("spotify", "pinterest", "runwayml", "apple"):
        assert f'data-theme="{theme}"' in source
        assert f':root[data-theme="{theme}"]' in source
    assert ".appearance-customization{display:none!important;}" not in source
    assert "data-visual-theme=" not in source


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


def test_layouts_explain_distinct_navigation_compositions():
    source = WORKSPACE.read_text(encoding="utf-8")
    for phrase in ("intelligence:'A · 왼쪽 탐색 메뉴'", "creator:'B · 상단 탐색 메뉴'", "global:'C · 컴팩트 아이콘 레일'", "operations:'D · 오른쪽 탐색 메뉴'"):
        assert phrase in source
    assert "이 설정은 탐색 메뉴 위치만 바꿉니다." in source
