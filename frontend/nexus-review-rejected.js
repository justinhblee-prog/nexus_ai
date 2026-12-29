/* NEXUS review screen: the "반려 콘텐츠" group (past rejected items) starts folded so that what needs a decision now
   is the first thing seen. Nothing is moved or re-created: the group only gets the class "rrj-collapsed" (CSS hides its
   cards) and one toggle button is added inside the group header. The choice is remembered in this browser (optional). */
(function () {
  "use strict";

  var STORE = "nexus.reviewRejected.open";
  var GROUP = "#review-list .review-rejected-group";
  var timer = null;
  var observing = false;

  function readOpen() {
    try { return window.localStorage.getItem(STORE) === "1"; } catch (_) { return false; }
  }
  function writeOpen(v) {
    try { window.localStorage.setItem(STORE, v ? "1" : "0"); } catch (_) {}
  }

  function apply(group) {
    var open = readOpen();
    var cards = group.querySelectorAll(":scope > article").length;
    var btn = group.querySelector(":scope > .rrj-toggle");
    if (!btn) {
      btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn rrj-toggle";
      btn.addEventListener("click", function () {
        var next = !readOpen();
        writeOpen(next);
        sync(group);
      });
      var head = group.querySelector(":scope > h3");
      if (head && head.nextSibling) group.insertBefore(btn, head.nextSibling); else group.insertBefore(btn, group.firstChild);
    }
    sync(group, cards);
  }

  function sync(group, cardsKnown) {
    var open = readOpen();
    var cards = cardsKnown != null ? cardsKnown : group.querySelectorAll(":scope > article").length;
    var btn = group.querySelector(":scope > .rrj-toggle");
    var text = open ? "지난 반려 " + cards + "건 접기 ▴" : "지난 반려 " + cards + "건 보기 ▾";
    if (btn) {
      if (btn.textContent !== text) btn.textContent = text;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    }
    group.classList.toggle("rrj-collapsed", !open);
  }

  function render() {
    timer = null;
    var groups = document.querySelectorAll(GROUP);
    for (var i = 0; i < groups.length; i++) apply(groups[i]);
  }
  function schedule() {
    if (timer) return;
    timer = setTimeout(render, 150);
  }

  function init() {
    render();
    if (!observing && typeof MutationObserver === "function") {
      var list = document.getElementById("review-list");
      if (list) {
        observing = true;
        new MutationObserver(function (records) {
          for (var i = 0; i < records.length; i++) {
            var t = records[i].target;
            var el = t && (t.nodeType === 1 ? t : t.parentNode);
            if (el && el.closest && !el.closest(".rrj-toggle")) { schedule(); return; }
          }
        }).observe(list, { childList: true, subtree: true });
      } else {
        setTimeout(init, 1000);
      }
    }
    return { render: render };
  }

  window.NexusReviewRejected = { init: init };
})();
