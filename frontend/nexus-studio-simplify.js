/* NEXUS studio simplification (2026-12-20)
   The studio keeps every tool, but the advanced ones start folded so the first
   screen only shows: format choice → topic/script → the one work area for the
   chosen format. Folding is display-only: no element is removed or moved, so
   every id, form field and handler keeps working. The open/closed choice per
   section is remembered in localStorage. */
(function () {
  var STORE = "nexus-studio-folds";
  var SECTIONS = [
    ["production-planner", "고급 · 대량 생산 계획", "여러 주제를 한 번에 계획할 때만 사용합니다."],
    ["ai-studio-panel", "선택 · AI Studio 이미지 자산", "시착·화보 이미지가 필요할 때만 엽니다."],
    ["studio-timeline-panel", "선택 · 타임라인·자막 정밀 편집", "자막 시간과 미디어를 세밀하게 조정할 때 엽니다."],
    ["studio-dubbing-panel", "선택 · 다국어 AI 더빙", "다른 언어 음성 트랙이 필요할 때만 엽니다."],
    ["naver-blog-link-vars", "선택 · 상품별 제휴 링크 변수", "제휴 링크를 넣는 글에서만 필요합니다."]
  ];

  function readState() {
    try { return JSON.parse(localStorage.getItem(STORE) || "{}") || {}; } catch (_) { return {}; }
  }
  function writeState(state) {
    try { localStorage.setItem(STORE, JSON.stringify(state)); } catch (_) {}
  }

  function setOpen(section, open, remember) {
    if (!section) return;
    section.classList.toggle("is-studio-folded", !open);
    var toggle = section.querySelector(":scope > .studio-fold-toggle");
    if (toggle) {
      toggle.setAttribute("aria-expanded", String(open));
      var state = toggle.querySelector("[data-fold-state]");
      if (state) state.textContent = open ? "접기" : "펼치기";
    }
    if (remember) {
      var saved = readState();
      saved[section.id] = open;
      writeState(saved);
    }
  }

  function apply() {
    var saved = readState();
    SECTIONS.forEach(function (entry) {
      var section = document.getElementById(entry[0]);
      if (!section || section.querySelector(":scope > .studio-fold-toggle")) return;
      var toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "studio-fold-toggle";
      toggle.setAttribute("aria-controls", entry[0]);
      toggle.innerHTML = '<span class="studio-fold-copy"><b></b><small></small></span><span class="studio-fold-state" data-fold-state></span>';
      toggle.querySelector("b").textContent = entry[1];
      toggle.querySelector("small").textContent = entry[2];
      toggle.addEventListener("click", function () {
        setOpen(section, section.classList.contains("is-studio-folded"), true);
      });
      section.insertBefore(toggle, section.firstChild);
      setOpen(section, saved[entry[0]] === true, false);
    });
  }

  function unfold(id) { setOpen(document.getElementById(id), true, false); }

  window.NexusStudioSimplify = { apply: apply, unfold: unfold, sections: SECTIONS.map(function (s) { return s[0]; }) };
})();
