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


def test_shorts_track_is_loaded_before_the_board_and_keeps_safeguards():
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    track_tag = '<script src="/frontend/nexus-shorts-track.js"></script>'
    assert track_tag in html
    assert html.index(track_tag) < html.index('<script src="/frontend/nexus-production-board.js"></script>')
    js = (ROOT / "frontend" / "nexus-shorts-track.js").read_text(encoding="utf-8")
    # Approval and publishing stay on 03 / 04; the track never approves or publishes.
    assert "/approve" not in js and "/publish" not in js and "/schedule" not in js
    # The only write is the existing failed-version retry, shown to editors and above.
    assert js.count('method: "POST"') == 1
    assert 'role === "owner" || role === "admin" || role === "editor"' in js


def test_blog_block_editor_is_loaded_and_never_publishes():
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    tag = '<script src="/frontend/nexus-blog-blocks.js"></script>'
    assert tag in html
    assert html.index(tag) < html.index('<script src="/frontend/nexus-production-board.js"></script>')
    js = (ROOT / "frontend" / "nexus-blog-blocks.js").read_text(encoding="utf-8")
    # The editor reads/writes its own draft, queues Coupang keywords and hands a finished
    # post to the existing blog draft queue as "pending"; approval stays on 03.
    assert "fetch(" not in js
    assert "/publish" not in js and "/approve" not in js
    assert js.count("bridge.api(") == 5 and js.count("bridge.api(serverPath(item)") == 2
    assert '"/blog-editor/docs/"' in js and '"/coupang-link-requests"' in js and '"/naver-blog/drafts"' in js
    assert 'status: "pending"' in js and '"approved"' not in js
    assert "queueReady(doc.blocks)" in js
    # Purchase links are https-only and marked sponsored, with the partner disclosure.
    assert 'rel="noopener sponsored"' in js
    assert "쿠팡 파트너스 활동의 일환" in js


def test_coupang_link_queue_is_loaded_for_the_approval_preview():
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert '<script src="/frontend/nexus-coupang-links.js"></script>' in html
    assert "window.NexusCoupangLinks?.init(" in html
    js = (ROOT / "frontend" / "nexus-coupang-links.js").read_text(encoding="utf-8")
    assert "fetch(" not in js and "/approve" not in js and "/publish" not in js
    assert js.count("bridge.api(") == 2
    assert r"link\.coupang\.com" in js


def test_production_board_header_is_one_clickable_flow():
    js = (ROOT / "frontend" / "nexus-production-board.js").read_text(encoding="utf-8")
    # The old two-lane number table and separate filter chips are replaced by one flow.
    assert "function flowHtml(items)" in js
    assert "pb-lanes" not in js and "pb-tabs" not in js
    for hook in ["data-pb-lens", "data-pb-fresh", "data-pb-stale", "data-pb-go", "pb-ring", "pb-node"]:
        assert hook in js
    # Clicking a stage toggles that stage's filter on the list below.
    assert 'ui.filter = ui.filter === want ? "all" : want;' in js


def test_api_keys_card_is_wired_into_settings():
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert '<script src="/frontend/nexus-api-keys.js"></script>' in html
    assert "window.NexusApiKeys?.init({state:()=>({active}),api,say})" in html


def test_every_request_shows_its_next_step_and_studio_open_is_reliable():
    js = (ROOT / "frontend" / "nexus-production-board.js").read_text(encoding="utf-8")
    assert "function nextStep(it)" in js and 'class="pb-next" data-pb-open=' in js
    # Bulk type change says it does not start production.
    assert "종류만 바뀌고 제작은 시작되지 않습니다" in js
    track = (ROOT / "frontend" / "nexus-shorts-track.js").read_text(encoding="utf-8")
    # "Open in studio" no longer depends on the job being in the recent-projects list.
    assert 'new CustomEvent("nexus:studio-open-job"' in track and 'new CustomEvent("nexus:studio-open-job"' in js
    assert 'unfold("studio-timeline-panel")' in track
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert "document.addEventListener('nexus:studio-open-job'" in html
    assert "void loadStudioProject(String(d.jobId),String(d.stage||'queued'))" in html


def test_click_feedback_loads_first_and_only_observes():
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    tag = '<script src="/frontend/nexus-click-feedback.js"></script>'
    assert tag in html
    assert html.index(tag) < html.index('<script src="/frontend/i18n.js"></script>')
    js = (ROOT / "frontend" / "nexus-click-feedback.js").read_text(encoding="utf-8")
    for text in ["처리 중…", "요청이 실패했습니다", "바뀐 내용이 없습니다", "nx-is-busy"]:
        assert text in js
    # It wraps fetch only to observe API calls; it never creates requests of its own.
    assert js.count("realFetch.apply(this, arguments)") == 2
    assert "method:" not in js
