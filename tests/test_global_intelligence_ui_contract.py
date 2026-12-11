"""Regression checks for the Global Intelligence loading experience."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_global_intelligence_loading_state_is_accessible():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'class="ngi-loading ngi-loading-state"' in source
    assert 'role="status"' in source
    assert 'aria-live="polite"' in source
    assert 'aria-busy="true"' in source
    assert 'class="ngi-loading-skeleton" aria-hidden="true"' in source


def test_global_intelligence_loading_animation_respects_reduced_motion():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    assert "@keyframes ngi-loading-sheen" in styles
    assert "animation:ngi-loading-sheen" in styles
    assert "@media(prefers-reduced-motion:reduce)" in styles
    assert "#global-intelligence-root .ngi-loading-skeleton span{animation:none" in styles
