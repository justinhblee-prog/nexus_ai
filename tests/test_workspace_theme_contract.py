from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_workspace_uses_one_fixed_editorial_dark_theme():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    assert "theme:'editorial_dark'" in source
    assert "themeStorageMap={editorial_dark:'navy'}" in source
    assert "data-visual-theme=" not in source
    assert "visual-theme-options" not in source
    assert ":root[data-layout]{color-scheme:dark;--bg:#050811;--panel:#0b101d;--inset:#060a14" in source
    assert "Editorial Dark Intelligence" in design
    assert "Don't introduce alternate color themes" in design


def test_accent_is_customizable_without_brand_theme_presets():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert 'id="accent-color"' in source
    assert 'id="accent-preset"' in source
    for forbidden in ("Spotify Green</option>", "Pinterest Red</option>", "Runway Silver</option>", "Apple Blue</option>"):
        assert forbidden not in source
    assert "document.documentElement.style.setProperty('--accent',settings.accent||'#4d8dff')" in source


def test_navigation_layouts_change_dock_without_changing_theme():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    for selector in (
        ':root[data-layout="intelligence"] .app{grid-template-columns:244px minmax(0,1fr)}',
        ':root[data-layout="creator"] .app{grid-template-columns:minmax(0,1fr)}',
        ':root[data-layout="global"] .app{grid-template-columns:76px minmax(0,1fr)}',
        ':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 244px}',
    ):
        assert selector in source
    assert ":root[data-layout]{color-scheme:dark;--bg:#050811;--panel:#0b101d;--inset:#060a14" in source
    assert ":root[data-layout] .card{background:var(--panel);border-color:var(--line);border-radius:16px;box-shadow:none" in source
    assert ":root[data-layout] #metrics{grid-template-columns:repeat(4,minmax(0,1fr))!important}" in source
    assert ":root[data-layout] .main{max-width:1680px!important" in source


def test_workspace_exposes_all_nine_approved_workspaces():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    expected = {
        "dashboard": "글로벌 인텔리전스",
        "discovery": "트렌드 분석",
        "planning": "콘텐츠 기획",
        "studio": "AI 콘텐츠 제작",
        "review": "검토 및 승인",
        "publishing": "게시 및 계정 관리",
        "analytics": "성과 분석",
        "operations": "운영 및 자동화",
        "settings": "워크스페이스 설정",
    }
    for view, label in expected.items():
        assert f"['{view}'" in source
        assert f'id="view-{view}"' in source
        assert label in source


def test_fixed_theme_uses_the_approved_design_tokens():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    for token in ("--bg:#050811", "--panel:#0b101d", "--inset:#060a14", "--line:#202a3d", "--text:#f4f7fb", "--muted:#91a0b8", "--accent:#4d8dff", "--green:#39d6a0", "--amber:#f4c16b", "--rose:#fb8295"):
        assert token in source
