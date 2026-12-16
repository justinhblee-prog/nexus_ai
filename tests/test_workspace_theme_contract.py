"""Workspace theme/layout contracts.

The release was locked to the approved NEXUS dark theme in
``5cdaed69 feat: enforce approved NEXUS dark theme and four product layouts``:
settings-driven theme selection was replaced by a fixed approved theme, the
appearance-customisation block was hidden, and the four brand palettes stay in
the stylesheet as approved design tokens. These contracts guard that approved
state instead of the superseded selectable-theme state.
"""
from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[1] / "workspace.html"


def test_approved_nexus_theme_is_locked_while_four_brand_palettes_stay_defined():
    source = WORKSPACE.read_text(encoding="utf-8")
    for theme in ("spotify", "pinterest", "runwayml", "apple"):
        assert f':root[data-theme="{theme}"]' in source
    # The approved release theme is applied unconditionally by applySettings.
    assert "document.documentElement.dataset.theme='nexus'" in source
    # Settings-driven theme switching and its accent presets stay retired.
    assert "data-visual-theme=" not in source
    assert "document.documentElement.dataset.theme=settings.theme" not in source
    assert '<div class="settings-grid appearance-customization" hidden>' in source
    assert ".appearance-customization[hidden]{display:none!important}" in source
    assert ".appearance-customization{display:none!important;}" not in source
    assert ".visual-theme-setting,:root[data-layout] .appearance-customization{display:none!important}" not in source


def test_apply_settings_keeps_the_approved_baseline_and_ignores_stored_overrides():
    source = WORKSPACE.read_text(encoding="utf-8")
    start = source.index("function applySettings()")
    end = source.index("function syncSettings()", start)
    apply_settings = source[start:end]
    assert "document.documentElement.dataset.theme='nexus'" in apply_settings
    assert "document.documentElement.dataset.card='rounded'" in apply_settings
    assert "document.documentElement.dataset.density='comfortable'" in apply_settings
    assert "document.documentElement.dataset.chart='expanded'" in apply_settings
    assert "document.documentElement.style.setProperty('--accent',themeAccent(currentThemeName()))" in apply_settings
    assert "'deep-blue':'#4d8dff'" in source
    # Stored workspace settings must not reintroduce a personal theme override.
    assert "settings.theme" not in apply_settings
    assert "settings.accent" not in apply_settings
    assert "settings={...settings,theme:'nexus'" not in apply_settings
    assert "accent:'#4d8dff',card:'rounded'" not in apply_settings


def test_layouts_explain_distinct_dashboard_perspectives():
    source = WORKSPACE.read_text(encoding="utf-8")
    for phrase in ("국가별 트렌드와 기회 지표", "시장 기회와 핵심 지표 중심", "콘텐츠 제작 흐름과 큐 중심",
                   "국가·출처·시장 비교 중심", "큐·승인·워커 상태 중심"):
        assert phrase in source
    for layout in ("intelligence", "creator", "global", "operations"):
        assert f'data-layout-choice="{layout}"' in source


# pytest-style module contracts: register the plain ``test_*`` functions with
# ``unittest discover`` so they actually execute in CI.
try:
    from unittest_compat import load_tests_for
except ImportError:
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
