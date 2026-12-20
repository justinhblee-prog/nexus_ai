"""Selecting trends and pressing the batch studio button must always open the studio."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _queue_handler() -> str:
    workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
    start = workspace.index("document.addEventListener('nexus:studio-queue'")
    end = workspace.index("document.addEventListener('nexus:intelligence-sync'", start)
    return workspace[start:end]


def test_batch_handoff_opens_studio_even_without_queue_write():
    handler = _queue_handler()
    # Demo preview and members without queue rights still get the first trend in the studio.
    demo = handler.index("if(samplePreview)")
    rights = handler.index("if(!['owner','admin','editor'].includes(active.member_role))")
    assert handler.index("openStudio()", demo) < handler.index("return;}", demo)
    assert handler.index("openStudio()", rights) < handler.index("return;}", rights)
    # With queue rights the studio opens first, before any queue write or refresh,
    # so pressing the button never leaves the person waiting on the dashboard.
    rights_end = handler.index("return;}", rights)
    open_now = handler.index("openStudio();", rights_end)
    assert open_now < handler.index("/topic-queue'")
    assert open_now < handler.index("setStudioQueueBusy(true")
    # The writes run in parallel and the slow list/map refresh is not awaited.
    assert "Promise.allSettled(items.map(" in handler
    assert "await load" not in handler
    assert "void load({silent:true})" in handler
    assert "if(saved.length){" not in handler


def test_batch_handoff_shows_a_saving_state_and_blocks_double_press():
    workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
    handler = _queue_handler()
    assert 'id="studio-queue-status"' in workspace
    assert 'role="status" aria-live="polite" hidden' in workspace
    assert "if(!items.length||studioQueueBusy)return;" in handler
    assert "}finally{setStudioQueueBusy(false" in handler
    css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")
    assert ".studio-queue-status{" in css
    assert ".ngi-trend-batch.is-busy" in css


def test_batch_handoff_counts_duplicates_and_sends_only_https_sources():
    handler = _queue_handler()
    assert "이미 저장된 주제" in handler
    assert "duplicate" in handler
    # The API rejects non-HTTPS source URLs with 422; never send them.
    assert "/^https:\\/\\//.test(String(item.sourceUrl||''))?item.sourceUrl:null" in handler


def test_studio_topic_line_follows_the_handed_over_trend():
    console = (ROOT / "frontend" / "nexus-console-v3.js").read_text(encoding="utf-8")
    assert "function studioContextLine(topic, handoff)" in console
    sync = console[console.index("function syncStudioCommandState()"):]
    sync = sync[: sync.index("\n  }\n")]
    assert "studioContextLine(topicNow, handoffNow)" in sync
    assert "line.dataset.topicKey !== key" in sync


def test_every_handed_over_trend_stays_visible_in_the_studio():
    workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
    handler = _queue_handler()
    assert 'id="studio-batch-picks"' in workspace
    assert "studioBatchItems=items.slice()" in handler
    assert "renderStudioBatchPicks()" in handler
    assert "data-studio-batch-pick" in workspace
    assert "esc(String(item.topic).trim())" in workspace
