from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_production_board_is_wired_into_studio():
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="/frontend/nexus-production-board.css">' in html
    assert '<script src="/frontend/nexus-production-board.js"></script>' in html
    assert 'id="production-board"' in html
    assert "window.NexusProductionBoard?.init(" in html
    assert "window.NexusProductionBoard?.render?.()" in html


def test_production_board_numbers_stages_and_lanes():
    js = (ROOT / "frontend" / "nexus-production-board.js").read_text(encoding="utf-8")
    for label in ["대본", "영상 제작", "영상 편집", "개요", "원고", "글 편집", "승인 대기", "배포", "발행"]:
        assert label in js
    for hook in ["data-pb-item", "data-pb-exclude", "data-pb-lane", "data-pb-step", "data-pb-bulk", "data-pb-open"]:
        assert hook in js
    assert "nexus-production-board:" in js


def test_production_board_does_not_publish_on_its_own():
    js = (ROOT / "frontend" / "nexus-production-board.js").read_text(encoding="utf-8")
    # The board only navigates; approval and publishing stay on their own screens.
    assert "bridge.api" not in js
    assert "fetch(" not in js
