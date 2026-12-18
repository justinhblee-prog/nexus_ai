"""Contract checks for the 2026-12-18 refresh loading feedback and timeout resilience."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from unittest_compat import load_tests_for  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def test_global_intelligence_refresh_shows_non_blocking_loading_feedback():
    source = _read("frontend/global-intelligence.js")

    # Visible header controls: the one-screen layout hides .ngi-header, so the refresh
    # cluster lives in the map section header (.ngi-section-actions) beside the map.
    assert 'ngi-section-actions"><span>${countLabel(NEXUS_WORLD_COUNTRIES.length, "개 국가 경계")} · ${countLabel(mapPoints.length, "개 수집 대상 시장")}</span><span class="ngi-refresh-status" data-refresh-status role="status" aria-live="polite" hidden></span><button type="button" class="ngi-refresh" data-intelligence-refresh aria-label="${esc(tr("데이터 새로고침"))}" title="${esc(tr("데이터 새로고침"))}"><span class="ngi-refresh-icon" aria-hidden="true">⟳</span></button>' in source
    assert 'data-refresh-status role="status" aria-live="polite" hidden' in source
    assert '<span class="ngi-refresh-icon" aria-hidden="true">⟳</span>' in source
    assert 'data-intelligence-refresh aria-label=' in source
    # Loading state on the button and status chip, plus completion and delay copy.
    assert 'const applyRefreshFeedback = (state, info = {}) => {' in source
    assert 'button.classList.toggle("is-loading", loading);' in source
    assert 'button.setAttribute("aria-busy", loading ? "true" : "false");' in source
    assert 'root.querySelectorAll("[data-intelligence-refresh]").forEach((button) => {' in source
    assert 'root.querySelectorAll("[data-refresh-status]").forEach((status) => {' in source
    assert '"불러오는 중…"' in source
    assert '"동기화 완료"' in source
    assert '"동기화 지연 · 표시 중인 화면 유지"' in source
    assert 'applyRefreshFeedback("loading")' in source
    assert 'applyRefreshFeedback("done", { asOf: data.as_of || "" })' in source
    assert 'applyRefreshFeedback("warn")' in source
    assert 'root.__nexusSetRefreshState = (state, info) => applyRefreshFeedback(state, info || {});' in source
    # Inline map loading strip is toggled with the same state (non-blocking, in flow).
    assert 'inline.classList.toggle("is-refreshing", loading);' in source
    # Manual refresh no longer renders the whole dashboard blank before the answer.
    assert 'keepPainted: true' in source
    assert 'load(currentRegion, { initial: false })' not in source
    assert 'load(currentRegion, { initial: true, skipCache: true, keepPainted: true, refresh: true })' in source
    assert '/* A manual refresh keeps the painted dashboard and map on screen; only the' in source
    # Locale changes re-apply the current feedback copy.
    assert 'applyRefreshFeedback(refreshFeedback.state, { asOf: refreshFeedback.asOf });' in source


def test_global_intelligence_fetch_has_longer_deadline_and_single_retry():
    source = _read("frontend/global-intelligence.js")
    assert "const INTELLIGENCE_TIMEOUT_MS = 20000;" in source
    assert 'response = await fetchWithDeadline(url.toString(), { credentials: "include", headers: { Accept: "application/json", Authorization: "Bearer " + accessToken } });' in source
    assert "for (let attempt = 0; attempt < 2; attempt += 1) {" in source
    assert 'if (attempt === 0 && transient) { await new Promise((resolve) => window.setTimeout(resolve, 400)); continue; }' in source


def test_refresh_loading_styles_spin_and_never_cover_dashboard():
    styles = _read("frontend/global-intelligence.css")
    assert ".ngi-refresh.is-loading .ngi-refresh-icon{animation:ngi-refresh-spin .8s linear infinite}" in styles
    assert "@keyframes ngi-refresh-spin{to{transform:rotate(360deg)}}" in styles
    assert '.ngi-refresh-status[data-state="loading"]' in styles
    assert 'data-inline-loading].is-refreshing{position:static!important' in styles
    assert "position:fixed" not in styles[styles.index("2026-12-18 refresh loading feedback"):]
    assert "@media(prefers-reduced-motion:reduce){" in styles
    assert "#global-intelligence-root .ngi-refresh.is-loading .ngi-refresh-icon{animation:none}" in styles


def test_refresh_feedback_copy_is_translated_in_all_locales():
    locale = _read("frontend/i18n.js")
    for copy in ("불러오는 중…", "동기화 완료", "동기화 지연 · 표시 중인 화면 유지", "동기화 지연 · 자동 재시도", "동기화 재시도 중…"):
        assert f'dictionaries.en["{copy}"]' in locale, copy
        assert f'dictionaries.ja["{copy}"]' in locale, copy


def test_workspace_requests_allow_cold_start_with_single_retry_and_background_recovery():
    html = _read("workspace.html")
    assert "const REQUEST_TIMEOUT_MS=20000;" in html
    assert "const {timeoutMs=REQUEST_TIMEOUT_MS,retries,...requestOptions}=opts||{};" in html
    assert "const maxRetries=Number.isInteger(retries)?retries:(method==='GET'?1:0);" in html
    assert "const transient=timedOut||error instanceof TypeError;" in html
    assert "if(transient&&attempt<maxRetries){await new Promise(resolve=>window.setTimeout(resolve,450*(attempt+1)));continue}" in html
    assert "const scheduleLoadRecovery=(requestId,workspaceId)=>" in html
    assert "void load({silent:true,force:true,recovery:true})" in html
    assert "scheduleLoadRecovery(requestId,workspaceId)" in html
    assert "if(!recovery){setSyncBadge('동기화 지연 · 자동 재시도','warn');scheduleLoadRecovery(requestId,workspaceId)}" in html
    # Duplicate trailing period in the core sync error copy is removed.
    assert "replace(/[.。]+$/,'')" in html
    assert "+e.message+'.'+freshness" not in html


def test_top_refresh_button_and_header_controls_share_loading_feedback():
    html = _read("workspace.html")
    assert "$('refresh').onclick=load;" in html
    assert "const setTopRefreshBusy=busy=>" in html
    assert "button.classList.add('is-loading')" in html
    assert "button.textContent=window.NEXUS_I18N?.translate?.('불러오는 중…')||'불러오는 중…'" in html
    assert "if(userInitiated){setTopRefreshBusy(true);$('global-intelligence-root')?.__nexusSetRefreshState?.('loading')}" in html
    assert "finally{if(userInitiated&&requestId===loadRequestId)setTopRefreshBusy(false)}" in html
    assert "#refresh.is-loading:before{content:\"⟳\";display:inline-block;margin-right:5px;animation:nexus-refresh-spin .8s linear infinite}" in html
    assert "@media(prefers-reduced-motion:reduce){#refresh.is-loading:before{animation:none}}" in html


def test_refresh_timeout_and_retry_behavior_executes_against_a_slow_endpoint():
    """Execute the shipped api() retry loop in Node against a slow/failing fetch stub."""
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("no Node runtime available")
    html = _read("workspace.html")
    start = html.index("const $=id=>document.getElementById(id),api=async(path,opts={})=>{")
    end = html.index("const localAgentApi=", start)
    api_source = html[start:end]
    script = r"""
const buffer = [];
const fakeFetch = async (input, init) => {
  const seq = fakeFetch.calls = (fakeFetch.calls || 0) + 1;
  if (seq === 1) throw new TypeError("Failed to fetch");
  return { ok: true, json: async () => ({ ok: true, seq }) };
};
const window = {
  setTimeout,
  fetchWithTimeout: (input, init, timeoutMs) => {
    fakeFetch.lastTimeout = timeoutMs;
    return fakeFetch(input, init);
  }
};
const headers = {};
const fetchWithTimeout = window.fetchWithTimeout;
const REQUEST_TIMEOUT_MS = 50;
""" + api_source + r"""
(async () => {
  const first = await api("/api/x");
  const post = await api("/api/y", { method: "POST" });
  process.stdout.write(JSON.stringify({ first, post, calls: fakeFetch.calls, timeout: fakeFetch.lastTimeout }));
})().catch(error => { process.stderr.write(String(error && error.stack || error)); process.exit(1); });
"""
    completed = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert completed.returncode == 0, completed.stderr
    data = json.loads(completed.stdout)
    assert data["first"] == {"ok": True, "seq": 2}, data
    assert data["post"] == {"ok": True, "seq": 3}, data
    assert data["calls"] == 3 and data["timeout"] == 50, data


load_tests = load_tests_for(globals())
