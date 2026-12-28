/* 사용 순서 안내: 화면 왼쪽 아래 '사용 순서' 버튼 -> 5단계 안내 패널.
   각 단계의 '이동' 버튼은 실제 상단 메뉴(data-goto)를 눌러 줄 뿐이며, 아무것도 실행/게시하지 않는다. */
(function () {
  "use strict";
  var STEPS = [
    { t: "1. 화제 고르기", d: "발견 > 화제에서 지금 번지는 주제를 봅니다. '▶ 원본 재생'으로 원본을 확인하고, 체크한 뒤 '제작 요청'을 누릅니다.", go: "discovery", label: "발견으로 이동" },
    { t: "2. 제작 의뢰 확인", d: "제작 > 제작 의뢰 보드에서 요청한 주제가 목록에 들어왔는지 봅니다. 필요 없는 항목은 선택해서 제외하거나 저장 주제를 삭제합니다.", go: "studio", label: "제작으로 이동" },
    { t: "3. 제작 진행 보기", d: "영상 제작이 시작되면 화면 오른쪽 아래 진행 패널에 단계가 표시됩니다. 다른 메뉴로 가도 유지되고, 끝나면 재생 화면이 열립니다.", go: "", label: "" },
    { t: "4. 재생해서 확인", d: "검토·승인에서 만들어진 영상을 직접 재생합니다. 문제가 있으면 반려, 없으면 다음 단계로 갑니다. 최종 승인은 사람만 누를 수 있습니다.", go: "review", label: "검토·승인으로 이동" },
    { t: "5. 게시", d: "최종 승인된 영상만 게시 대상이 됩니다. 유튜브는 비공개로만 올라가고, 틱톡·인스타는 승인된 파일을 받아 직접 올립니다.", go: "", label: "" }
  ];
  var OPEN_ID = "nx-guide-open";
  var PANEL_ID = "nx-guide-panel";

  function css() {
    if (document.getElementById("nx-guide-css")) return;
    var s = document.createElement("style");
    s.id = "nx-guide-css";
    s.textContent =
      "#nx-guide-open{position:fixed;left:14px;bottom:14px;z-index:9000;padding:9px 14px;border-radius:999px;border:1px solid #6d5ce8;background:#fff;color:#4b3fc4;font:700 13px/1.2 inherit;cursor:pointer;box-shadow:0 4px 14px rgba(40,30,120,.18)}" +
      "#nx-guide-panel{position:fixed;left:14px;bottom:60px;z-index:9001;width:min(360px,calc(100vw - 28px));max-height:70vh;overflow:auto;padding:14px 16px;border-radius:16px;border:1px solid #d8d9e6;background:#fff;color:#1b1840;box-shadow:0 10px 30px rgba(40,30,120,.25)}" +
      "#nx-guide-panel h3{margin:0 0 4px;font-size:16px}" +
      "#nx-guide-panel p.nxg-sub{margin:0 0 10px;font-size:12.5px;color:#555}" +
      "#nx-guide-panel ol{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:8px}" +
      "#nx-guide-panel li{padding:9px 11px;border-radius:12px;background:#f4f2ff}" +
      "#nx-guide-panel li b{display:block;font-size:13.5px;margin-bottom:2px}" +
      "#nx-guide-panel li span{display:block;font-size:12.5px;line-height:1.45}" +
      "#nx-guide-panel li button{margin-top:6px;padding:5px 10px;border-radius:8px;border:1px solid #6d5ce8;background:#fff;color:#4b3fc4;font-size:12px;font-weight:700;cursor:pointer}" +
      "#nx-guide-panel .nxg-close{margin-top:10px;padding:6px 12px;border-radius:10px;border:1px solid #bdb8ea;background:#fff;cursor:pointer;font-size:12.5px}";
    document.head.appendChild(s);
  }

  function panelHtml() {
    return "<h3>사용 순서</h3><p class=\"nxg-sub\">화제 고르기부터 게시까지 5단계입니다. 사람이 직접 누르는 것은 마지막 최종 승인뿐입니다.</p><ol>" +
      STEPS.map(function (s) {
        return "<li><b>" + s.t + "</b><span>" + s.d + "</span>" +
          (s.go ? '<button type="button" data-nxg-go="' + s.go + '">' + s.label + "</button>" : "") + "</li>";
      }).join("") + '</ol><button type="button" class="nxg-close" data-nxg-close>닫기</button>';
  }

  function toggle(force) {
    var p = document.getElementById(PANEL_ID);
    var open = typeof force === "boolean" ? force : !p;
    if (p && !open) { p.remove(); return; }
    if (!p && open) {
      p = document.createElement("div");
      p.id = PANEL_ID;
      p.setAttribute("role", "dialog");
      p.setAttribute("aria-label", "사용 순서");
      p.innerHTML = panelHtml();
      document.body.appendChild(p);
    }
  }

  function mount() {
    if (document.getElementById(OPEN_ID) || !document.body) return;
    css();
    var b = document.createElement("button");
    b.type = "button";
    b.id = OPEN_ID;
    b.textContent = "? 사용 순서";
    document.body.appendChild(b);
  }

  document.addEventListener("click", function (e) {
    var t = e.target instanceof Element ? e.target : null;
    if (!t) return;
    if (t.closest("#" + OPEN_ID)) { toggle(); return; }
    if (t.closest("[data-nxg-close]")) { toggle(false); return; }
    var go = t.closest("[data-nxg-go]");
    if (go) {
      var nav = document.querySelector('[data-goto="' + go.getAttribute("data-nxg-go") + '"]');
      if (nav) nav.click();
      toggle(false);
    }
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") toggle(false); });

  var timer = null;
  function start() {
    mount();
    new MutationObserver(function () { clearTimeout(timer); timer = setTimeout(mount, 300); }).observe(document.documentElement, { childList: true, subtree: true });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
