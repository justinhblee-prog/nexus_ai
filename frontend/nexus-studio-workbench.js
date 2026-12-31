/* NEXUS 02 제작 workbench tabs + state restore (2026-12-22).
   The studio is a two-column screen: the request list stays on the left and one
   workbench opens on the right. Tabs swap the workbench in place (작업대 · 주제·원고 ·
   SEO 패키지 / 쇼츠 작업대 · 도구·최근) instead of stacking every panel into a
   six-screen page. The active tab, format, selected request and topic are kept in
   localStorage (and mirrored in the URL hash) so a reload returns to the same
   workbench. Display only: every panel keeps its own ids and handlers. */
(function () {
  "use strict";

  var bridge = null;
  var bound = false;
  var restoring = false;
  var currentTab = "topic";
  var currentMode = "blog";
  var selection = null;

  var TABS = {
    blog: ["editor", "topic", "seo", "tools"],
    shorts: ["editor", "topic", "nle", "tools"]
  };

  function $(id) { return document.getElementById(id); }
  function view() { return $("view-studio"); }
  function st() {
    try { return bridge && typeof bridge.state === "function" ? bridge.state() || {} : {}; } catch (_) { return {}; }
  }
  function studioMode() {
    var v = view();
    var mode = v && v.dataset ? String(v.dataset.studioMode || "") : "";
    return mode === "shorts" ? "shorts" : "blog";
  }
  function validTabs(mode) { return TABS[mode] || TABS.blog; }

  function storeKey() {
    var s = st();
    var ws = s.active && s.active.workspace_id ? s.active.workspace_id : "demo";
    return "nexus-studio-wb:" + ws;
  }
  function readState() {
    try { return JSON.parse(window.localStorage.getItem(storeKey()) || "{}") || {}; } catch (_) { return {}; }
  }
  function writeState(patch) {
    try {
      var next = readState();
      Object.keys(patch).forEach(function (key) { next[key] = patch[key]; });
      window.localStorage.setItem(storeKey(), JSON.stringify(next));
    } catch (_) {}
  }
  function readHashTab() {
    try {
      var match = /(?:^#|&)studio=([a-z]+)(?::([a-z]+))?/i.exec(String(window.location.hash || ""));
      if (!match) return "";
      return String(match[2] || match[1] || "");
    } catch (_) { return ""; }
  }
  function writeHash() {
    try {
      var activeView = (document.querySelector(".view.active") || {}).id || "";
      if (activeView !== "view-studio") return;
      var hash = "#studio=" + encodeURIComponent(currentMode) + ":" + encodeURIComponent(currentTab);
      if (window.location.hash !== hash) window.history.replaceState(null, "", window.location.pathname + window.location.search + hash);
    } catch (_) {}
  }
  function clearHash() {
    try {
      if (!/(?:^#|&)studio=/.test(String(window.location.hash || ""))) return;
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    } catch (_) {}
  }

  function paintTabs() {
    var v = view();
    if (!v) return;
    v.querySelectorAll("[data-sw-tab]").forEach(function (button) {
      var on = button.dataset.swTab === currentTab;
      button.classList.toggle("is-active", on);
      button.setAttribute("aria-selected", String(on));
    });
    v.querySelectorAll("[data-sw-panel]").forEach(function (panel) {
      panel.hidden = panel.dataset.swPanel !== currentTab;
    });
  }

  function defaultTab() {
    if (currentMode === "shorts") return "nle";
    return selection && selection.kind === "blog" ? "editor" : "topic";
  }

  function openTab(tab, options) {
    var opts = options || {};
    var v = view();
    if (!v) return currentTab;
    currentMode = studioMode();
    var next = String(tab || "");
    if (validTabs(currentMode).indexOf(next) < 0) next = defaultTab();
    currentTab = next;
    paintTabs();
    if (opts.remember !== false) writeState({ tab: currentTab, mode: currentMode });
    if (opts.hash !== false) writeHash();
    if (!opts.silent) {
      try { document.dispatchEvent(new CustomEvent("nexus:studio-tab-change", { detail: { tab: currentTab, mode: currentMode } })); } catch (_) {}
    }
    return currentTab;
  }

  function tabForSelection(detail) {
    var d = detail || {};
    if (d.kind === "blog") return "editor";
    if (d.jobId) return "editor";
    return "nle";
  }

  /* Restores format, topic, selected request and tab after a reload. */
  function restore() {
    var v = view();
    if (!v) return;
    var saved = readState();
    restoring = true;
    try {
      var wantedMode = saved.mode === "shorts" || saved.mode === "blog" ? saved.mode : "";
      if (wantedMode) {
        try { window.NexusConsoleV3?.setStudioMode?.(wantedMode, { scroll: false, announce: false }); } catch (_) {}
      }
      currentMode = studioMode();
      if (saved.topic && $("topic") && !String($("topic").value || "").trim()) $("topic").value = saved.topic;
      if (saved.title && $("studio-title") && !String($("studio-title").value || "").trim()) {
        $("studio-title").value = saved.title;
        $("studio-title").dataset.autoTitle = "true";
      }
      if (saved.selectedKind === "blog" || saved.selectedKind === "shorts") {
        selection = { kind: saved.selectedKind, title: saved.selectedTitle || "", jobId: saved.selectedJobId || "" };
      }
      if (saved.selected) {
        try { window.NexusProductionBoard?.selectItem?.(saved.selected, { quiet: true, source: "restore" }); } catch (_) {}
      }
      var hashTab = readHashTab();
      var wantTab = String(saved.tab || hashTab || "");
      if (validTabs(currentMode).indexOf(wantTab) < 0) wantTab = defaultTab();
      currentTab = wantTab;
      paintTabs();
    } finally {
      restoring = false;
    }
  }

  function apply() {
    var v = view();
    if (!v) return;
    currentMode = studioMode();
    paintTabs();
    writeHash();
  }

  function rememberTopic() {
    if (restoring) return;
    var topic = ($("topic") && $("topic").value || "").trim();
    var title = ($("studio-title") && $("studio-title").value || "").trim();
    writeState({ topic: topic, title: title, mode: studioMode() });
  }

  function onModeChanged(event) {
    var mode = event.detail && event.detail.mode === "shorts" ? "shorts" : "blog";
    currentMode = mode;
    if (restoring) { paintTabs(); return; }
    var wanted = validTabs(mode).indexOf(currentTab) >= 0 ? currentTab : "";
    if (mode === "shorts") {
      /* Choosing the shorts format opens the shorts workbench (or the selected job). */
      wanted = selection && selection.jobId ? "editor" : "nle";
    } else if (!wanted || wanted === "nle") {
      wanted = selection && selection.kind === "blog" ? "editor" : "topic";
    }
    openTab(wanted);
  }

  function onBoardSelect(event) {
    var d = event.detail || {};
    selection = { id: d.id || "", kind: d.kind === "blog" ? "blog" : "shorts", jobId: d.jobId || "", title: d.title || "" };
    writeState({ selected: selection.id, selectedKind: selection.kind, selectedJobId: selection.jobId, selectedTitle: selection.title });
    if (restoring || d.source === "restore") return;
    openTab(tabForSelection(d));
  }

  function bind() {
    if (bound) return;
    bound = true;
    document.addEventListener("click", function (event) {
      var node = event.target instanceof Element ? event.target.closest("[data-sw-tab]") : null;
      if (!node) return;
      var v = view();
      if (!v || !v.contains(node)) return;
      event.preventDefault();
      openTab(node.dataset.swTab);
    });
    document.addEventListener("nexus:studio-tab", function (event) {
      var tab = event.detail && event.detail.tab;
      if (tab) openTab(String(tab));
    });
    document.addEventListener("nexus:studio-mode-changed", onModeChanged);
    document.addEventListener("nexus:studio-board-select", onBoardSelect);
    ["topic", "studio-title"].forEach(function (id) {
      var input = $(id);
      if (input) {
        input.addEventListener("input", rememberTopic);
        input.addEventListener("change", rememberTopic);
      }
    });
    /* A job opened in the studio timeline lives in the shorts workbench tab. */
    document.addEventListener("nexus:studio-open-job", function () { openTab("nle"); });
    /* Trend hand-offs fill #topic / #studio-title programmatically: remember them too. */
    document.addEventListener("nexus:studio-draft", function () { window.setTimeout(rememberTopic, 0); });
  }

  function onView(name) {
    if (name === "studio") { apply(); return; }
    clearHash();
  }

  function init(nextBridge) {
    bridge = nextBridge || bridge;
    bind();
    var v = view();
    if (v) {
      currentMode = studioMode();
      /* A reload on the studio screen keeps the URL hash (#studio=<mode>:<tab>)
         and returns to the same workbench. */
      if (/(?:^#|&)studio=/.test(String(window.location.hash || ""))) {
        try { if (bridge && typeof bridge.go === "function") bridge.go("studio"); } catch (_) {}
      }
      restore();
      writeHash();
    }
  }

  window.NexusStudioWorkbench = {
    init: init,
    apply: apply,
    onView: onView,
    openTab: openTab,
    currentTab: function () { return currentTab; },
    tabsForMode: validTabs,
    restore: restore
  };
})();

/* OpenReel 정밀 편집: 편집기는 이 PC(127.0.0.1:5599)에서 돈다. 휴대폰에서는 숨긴다. */
(function () {
  if (typeof navigator === "undefined" || /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent || "")) return;
  document.addEventListener("toggle", function (event) {
    var d = event.target;
    if (d?.id !== "studio-openreel" || !d.open) return;
    var f = d.querySelector("iframe");
    if (f && !f.src) f.src = f.dataset.src;
  }, true);
  document.addEventListener("change", function (event) {
    if (event.target?.id !== "studio-openreel-files") return;
    var frame = document.querySelector("#studio-openreel iframe");
    var files = Array.from(event.target.files || []);
    if (frame?.src && files.length) frame.contentWindow.postMessage({ type: "nexus:import", files: files }, new URL(frame.src).origin);
    event.target.value = "";
  });
  window.addEventListener("message", function (event) {
    if (event.data?.type !== "nexus:status") return;
    var frame = document.querySelector("#studio-openreel iframe");
    var status = document.getElementById("studio-openreel-status");
    if (frame && event.source === frame.contentWindow && status) status.textContent = String(event.data.text);
  });
  var timer = setInterval(function () {
    var d = document.getElementById("studio-openreel");
    if (d) { d.hidden = false; clearInterval(timer); }
  }, 500);
})();
