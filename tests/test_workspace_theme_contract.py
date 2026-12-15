from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[1] / "workspace.html"


def test_one_editorial_dark_intelligence_theme_is_fixed():
    source = WORKSPACE.read_text(encoding="utf-8")
    assert "dataset.theme='nexus'" in source
    assert "--bg:#050811;--panel:#0b101d;--inset:#060a14" in source
    assert "--accent:#4d8dff" in source
    assert ':root[data-layout="operations"] {' in source
    assert ':root[data-layout="operations"],\\n  color-scheme:dark' not in source
    assert "Pretendard" in source
    for palette in ("spotify", "pinterest", "runwayml", "apple"):
        assert f'id="header-theme"' not in source
        assert f'data-visual-theme="{palette}"' not in source
        assert f':root[data-theme="{palette}"]' not in source
    for legacy in ("charcoal", "navy", "light"):
        assert f':root[data-theme="{legacy}"]' not in source
    assert 'id="accent-preset"' not in source
    assert 'id="accent-color"' not in source


def test_apply_settings_locks_all_non_navigation_visual_preferences():
    source = WORKSPACE.read_text(encoding="utf-8")
    start = source.index("function applySettings()")
    end = source.index("function syncSettings()", start)
    apply_settings = source[start:end]
    for marker in (
        "dataset.theme='nexus'",
        "dataset.card='rounded'",
        "dataset.density='comfortable'",
        "dataset.chart='expanded'",
        "Pretendard, Malgun Gothic, system-ui, sans-serif",
        "style.setProperty('--accent','#4d8dff')",
    ):
        assert marker in apply_settings


def test_navigation_layouts_only_change_navigation_placement():
    source = WORKSPACE.read_text(encoding="utf-8")
    for label in (
        "A · 왼쪽 사이드바",
        "B · 상단 내비게이션",
        "C · 컴팩트 아이콘 레일",
        "D · 오른쪽 사이드바",
    ):
        assert label in source
    assert "승인된 Editorial Dark Intelligence 디자인은 고정하고 메뉴 위치만 변경합니다." in source
    assert '<p class="layout-preview-note" id="layout-preview-note" role="status" aria-live="polite">' in source
    assert ':root[data-layout="creator"] .sidebar{position:sticky' in source
    assert ':root[data-layout="global"] .app{grid-template-columns:76px' in source
    assert ':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 244px}' in source
    assert ':root[data-layout] #dashboard-main{grid-template-columns:minmax(0,1.6fr) minmax(270px,.8fr)}' in source


def test_layouts_do_not_offer_palette_or_density_variants():
    source = WORKSPACE.read_text(encoding="utf-8")
    for control in ("accent-preset", "accent-color", "card-style", "density", "font-family", "chart-style", "header-theme"):
        assert f'id="{control}"' not in source
    assert "themeAccentMap" not in source
    assert "data-visual-theme=" not in source
