/* NEXUS shell (2026-12-20, UI UX Pro Max pass)
   - Sidebar glyphs (◎ ✦ ✓ ↗ ◫) become one consistent outline SVG icon set.
   - The page title follows the work flow: "02 제작 · AI 콘텐츠 스튜디오".
   Display only: ids, data-view/data-menu attributes and handlers are untouched. */
(function () {
  var ATTR = ' viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"';
  var PATHS = {
    intelligence: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    studio: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    approve: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    publish: '<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
    insights: '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    discovery: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    operations: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    settings: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>'
  };
  var TITLES = {
    dashboard: ['01', '발견', '글로벌 확산 지도'],
    discovery: ['01', '발견', '국가·트렌드 탐색'],
    studio: ['02', '제작', 'AI 콘텐츠 스튜디오'],
    review: ['03', '검토·승인', '미리보기 후 승인'],
    publishing: ['04', '게시', '채널 등록·예약'],
    analytics: ['05', '성과', '성과·발행 리포트'],
    operations: ['관리', '운영·자동화', '워커·작업 상태'],
    settings: ['관리', '워크스페이스 설정', '채널 연결·규칙']
  };

  /* Korean page headers for the screens that still carried English hero titles. */
  var HEADS = {
    discovery: ['01 · 발견', '국가·트렌드 탐색'],
    publishing: ['04 · 게시', '게시·배포 관리'],
    operations: ['관리 · 운영', '운영·자동화 현황']
  };

  function isKorean() { return !/^(en|ja)/i.test(document.documentElement.lang || 'ko'); }

  function localizeHead(view) {
    var h = HEADS[view];
    var section = document.getElementById('view-' + view);
    if (!h || !section || !isKorean()) return;
    var head = section.querySelector(':scope > .view-head');
    if (!head) return;
    var kicker = head.querySelector('.view-kicker');
    var title = head.querySelector('h2');
    if (kicker) kicker.textContent = h[0];
    if (title) title.textContent = h[1];
  }

  function svg(key) { return PATHS[key] ? '<svg class="nx-icon"' + ATTR + '>' + PATHS[key] + '</svg>' : ''; }

  function upgradeNav() {
    var nav = document.getElementById('nexus-sidebar-nav');
    if (!nav || nav.dataset.nxIcons === '1') return;
    nav.querySelectorAll('button[data-menu] .nav-icon').forEach(function (node) {
      var key = node.closest('button').dataset.menu;
      if (PATHS[key]) node.innerHTML = svg(key);
    });
    nav.querySelectorAll('.nav-sub-item[data-view]').forEach(function (node) {
      var key = node.dataset.view;
      if (PATHS[key] && !node.querySelector('.nx-icon')) node.insertAdjacentHTML('afterbegin', svg(key));
    });
    /* Collapsed sidebar shows icons only: every item keeps its name as a tooltip. */
    nav.querySelectorAll('button').forEach(function (btn) {
      if (btn.title) return;
      var label = btn.querySelector('.nav-label') || btn;
      var text = (label.textContent || '').replace(/\s+/g, ' ').trim();
      if (text) btn.title = text;
    });
    nav.dataset.nxIcons = '1';
  }

  function sync(view) {
    upgradeNav();
    localizeHead(view);
    var t = TITLES[view];
    if (!t) return;
    var heading = document.getElementById('heading');
    if (heading) heading.textContent = t[1];
    var eyebrow = document.querySelector('.top .eyebrow');
    /* 2026-12-21 first-screen tidy: the sidebar already carries the step number,
       so the eyebrow only names the current screen instead of repeating STEP n / 05. */
    if (eyebrow) eyebrow.textContent = t[2];
  }

  function activeView() {
    var node = document.querySelector('.view.active');
    return node ? node.id.replace('view-', '') : 'dashboard';
  }

  /* The workspace renders its shell after sign-in, before any go() call:
     apply once as soon as the sidebar exists. */
  function watchFirstRender() {
    if (document.getElementById('nexus-sidebar-nav')) { sync(activeView()); return; }
    var observer = new MutationObserver(function () {
      if (!document.getElementById('nexus-sidebar-nav')) return;
      observer.disconnect();
      sync(activeView());
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
  }

  window.NexusShell = { sync: sync, titles: TITLES };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchFirstRender);
  else watchFirstRender();
})();
