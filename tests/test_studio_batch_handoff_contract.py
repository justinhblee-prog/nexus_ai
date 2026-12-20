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
    # After the queue writes, the studio opens whatever the per-topic outcome was.
    loop_end = handler.index("if(saved.length)await load")
    assert "openStudio();" in handler[loop_end:]
    assert "if(saved.length){" not in handler


def test_batch_handoff_counts_duplicates_and_sends_only_https_sources():
    handler = _queue_handler()
    assert "이미 저장된 주제" in handler
    assert "duplicate" in handler
    # The API rejects non-HTTPS source URLs with 422; never send them.
    assert "/^https:\\/\\//.test(String(item.sourceUrl||''))?item.sourceUrl:null" in handler
