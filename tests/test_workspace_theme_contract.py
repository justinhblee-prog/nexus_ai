from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_four_approved_visual_themes_are_selectable_from_the_header():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    design = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    assert 'id="header-theme"' in source
    for theme in ("spotify", "pinterest", "runwayml", "apple"):
        assert f'<option value="{theme}">' in source
        assert f':root[data-theme="{theme}"]' in source
    assert "theme:'spotify'" in source
    assert "themeNameFromStored=(value)=>" in source
    assert "settings.theme=$('header-theme').value" in source
    assert "Don't change the selected visual theme when navigation placement changes" in design


def test_four_visual_themes_persist_through_existing_database_enum():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    expected = "themeStorageMap={spotify:'navy',pinterest:'light',runwayml:'black',apple:'charcoal'}"
    assert expected in source
    assert "theme:themeNameFromStored(settings.theme)" in source
    assert "theme:themeStorageMap[snapshot.theme]||'navy'" in source
    assert "themeNameFromStored(result.settings.theme)" in source


def test_accent_is_customizable_independently_of_visual_theme():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert 'id="accent-color"' in source
    assert 'id="accent-preset"' in source
    assert "document.documentElement.style.setProperty('--accent',settings.accent||'#4d8dff')" in source


def test_navigation_layouts_change_dock_without_overriding_selected_theme():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    for selector in (
        ':root[data-layout="intelligence"] .app{grid-template-columns:244px minmax(0,1fr)}',
        ':root[data-layout="creator"] .app{grid-template-columns:minmax(0,1fr)}',
        ':root[data-layout="global"] .app{grid-template-columns:76px minmax(0,1fr)}',
        ':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 244px}',
    ):
        assert selector in source
    assert "document.documentElement.dataset.layout=layout" in source
    assert "document.documentElement.dataset.theme=settings.theme" in source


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


def test_all_nine_workspace_labels_have_english_and_japanese_translations():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    labels = (
        "글로벌 인텔리전스",
        "트렌드 분석",
        "콘텐츠 기획",
        "AI 콘텐츠 제작",
        "검토 및 승인",
        "게시 및 계정 관리",
        "성과 분석",
        "운영 및 자동화",
        "워크스페이스 설정",
    )
    for label in labels:
        assert label in source
        assert f'"{label}":' in i18n
    assert '"글로벌 인텔리전스":"Global Intelligence"' in i18n
    assert '"글로벌 인텔리전스":"グローバルインテリジェンス"' in i18n
    assert '"콘텐츠 기획":"Content Planning"' in i18n
    assert '"콘텐츠 기획":"コンテンツ企画"' in i18n


def test_all_four_theme_palettes_keep_nexus_design_tokens():
    source = (ROOT / "workspace.html").read_text(encoding="utf-8")
    for token in ("--accent:#1ed760", "--accent:#e60023", "--accent:#c9ccd1", "--accent:#0066cc"):
        assert token in source
    for token in ("Pretendard, Malgun Gothic, system-ui, sans-serif", "id=\"header-theme\""):
        assert token in source
