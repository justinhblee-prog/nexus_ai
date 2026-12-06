from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[1] / "workspace.html"


def test_workspace_uses_one_editorial_dark_theme():
    source = WORKSPACE.read_text(encoding="utf-8")
    assert "theme:'nexus',accent:'#4d8dff'" in source
    assert "document.documentElement.dataset.theme='nexus'" in source
    assert ":root,:root[data-theme],:root[data-layout]" in source
    assert "--bg:#050811;--panel:#0b101d;--inset:#060a14;--line:#202a3d" in source
    assert "--text:#f4f7fb;--muted:#91a0b8;--accent:#4d8dff" in source


def test_brand_theme_switcher_is_removed_but_accent_remains_customizable():
    source = WORKSPACE.read_text(encoding="utf-8")
    assert 'id="header-theme"' not in source
    assert 'data-visual-theme=' not in source
    assert 'id="accent-color"' in source
    assert 'id="accent-preset"' in source
    assert "settings.theme='nexus'" in source


def test_navigation_layouts_change_dock_not_visual_theme():
    source = WORKSPACE.read_text(encoding="utf-8")
    for phrase in (
        "intelligence:'A · 왼쪽 탐색 메뉴'",
        "creator:'B · 상단 탐색 메뉴'",
        "global:'C · 컴팩트 아이콘 레일'",
        "operations:'D · 오른쪽 탐색 메뉴'",
    ):
        assert phrase in source
    assert "이 설정은 탐색 메뉴 위치만 바꿉니다." in source
    assert ':root[data-layout="intelligence"] .app{grid-template-columns:244px minmax(0,1fr)}' in source
    assert ':root[data-layout="creator"] .app{grid-template-columns:minmax(0,1fr)}' in source
    assert ':root[data-layout="global"] .app{grid-template-columns:76px minmax(0,1fr)}' in source
    assert ':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 244px}' in source


def test_content_geometry_and_typography_are_locked_across_layouts():
    source = WORKSPACE.read_text(encoding="utf-8")
    assert ':root[data-layout] .card,:root[data-layout] .metric,:root[data-layout] .item' in source
    assert ':root[data-layout] body{background:radial-gradient' in source
    assert ':root[data-layout] .grid{grid-template-columns:repeat(4,minmax(0,1fr))}' in source
    assert ':root[data-layout] .two{grid-template-columns:repeat(2,minmax(0,1fr))}' in source


def test_nine_workspace_destinations_have_matching_content_views():
    source = WORKSPACE.read_text(encoding="utf-8")
    menu_keys = (
        "dashboard", "discovery", "planning", "studio", "review",
        "publishing", "analytics", "operations", "settings",
    )
    for key in menu_keys:
        assert "['" + key + "'" in source
        assert 'id="view-' + key + '"' in source
