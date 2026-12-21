/* NEXUS click feedback (whole app).
   Every click on a button gets a visible answer:
   - the button shows a spinner while the requests it started are running, and a
     "처리 중…" pill appears when any API call takes longer than 300 ms (with seconds
     after 4 s);
   - a failed API call that its screen did not report shows "요청 실패" in the notice;
   - a button that changed nothing on screen and started no request within 1.2 s says
     so ("바뀐 내용이 없습니다"), so a silent button is never mistaken for a working one.
   It only observes; no request, approval or publishing behaviour changes. */
(function () {
  "use strict";
  if (window.NexusClickFeedback) return;

  var pending = 0, started = 0, pill = null, pillTimer = 0, tick = 0;
  var lastClick = { at: 0, button: null };
  var busy = [];

  function notice() { return document.getElementById("notice"); }
  function say(msg, err) {
    var node = notice();
    if (!node) return;
    node.textContent = msg;
    node.classList.toggle("error", !!err);
    node.classList.add("is-visible");
    window.clearTimeout(say.t);
    say.t = window.setTimeout(function () { node.classList.remove("is-visible"); }, err ? 7000 : 3500);
  }

  function showPill() {
    if (!pill) {
      pill = document.createElement("div");
      pill.className = "nx-busy-pill";
      pill.setAttribute("role", "status");
      pill.setAttribute("aria-live", "polite");
      document.body.appendChild(pill);
    }
    var secs = Math.floor((Date.now() - started) / 1000);
    pill.textContent = secs >= 4 ? "처리 중… " + secs + "초" : "처리 중…";
    pill.hidden = false;
  }
  function hidePill() {
    window.clearTimeout(pillTimer); window.clearInterval(tick);
    if (pill) pill.hidden = true;
  }

  function begin() {
    if (pending === 0) {
      started = Date.now();
      pillTimer = window.setTimeout(function () { showPill(); tick = window.setInterval(showPill, 1000); }, 300);
    }
    pending += 1;
    var btn = lastClick.button;
    if (btn && Date.now() - lastClick.at < 400 && btn.isConnected) {
      btn.classList.add("nx-is-busy");
      btn.setAttribute("aria-busy", "true");
      if (busy.indexOf(btn) < 0) busy.push(btn);
    }
  }
  function end() {
    pending = Math.max(0, pending - 1);
    if (pending === 0) {
      hidePill();
      busy.forEach(function (b) { b.classList.remove("nx-is-busy"); b.removeAttribute("aria-busy"); });
      busy = [];
    }
  }

  function isApi(input) {
    var url = typeof input === "string" ? input : input && input.url;
    if (!url) return false;
    try { var u = new URL(url, location.href); return u.origin === location.origin && u.pathname.indexOf("/api/") === 0; } catch (_) { return false; }
  }

  var realFetch = window.fetch;
  if (typeof realFetch === "function") {
    window.fetch = function (input, init) {
      if (!isApi(input)) return realFetch.apply(this, arguments);
      begin();
      var before = (notice() || {}).textContent;
      return realFetch.apply(this, arguments).then(function (res) {
        end();
        if (!res.ok && res.status !== 401 && res.status !== 404) {
          window.setTimeout(function () {
            var n = notice();
            /* 2026-12-21: only a failed request that followed a user click is
               reported here. Background sync calls that race a token refresh
               must not pop a toast the screen itself did not ask for. */
            if (n && n.textContent === before && Date.now() - lastClick.at < 4000) say("요청이 실패했습니다 (" + res.status + "). 잠시 후 다시 시도하세요.", true);
          }, 500);
        }
        return res;
      }, function (err) {
        end();
        window.setTimeout(function () {
          var n = notice();
          if (n && n.textContent === before) say("서버에 연결하지 못했습니다. 네트워크를 확인하세요.", true);
        }, 500);
        throw err;
      });
    };
  }

  /* A click that changed nothing and asked nothing. */
  document.addEventListener("click", function (event) {
    var btn = event.target instanceof Element ? event.target.closest("button,[role=button],a.btn") : null;
    if (!btn || btn.disabled || btn.closest(".nx-busy-pill")) return;
    if (btn.matches("[type=submit]") && btn.form) return;
    lastClick = { at: Date.now(), button: btn };
    var changed = false, reqBefore = started, y = window.scrollY, x = window.scrollX;
    var obs = new MutationObserver(function (records) {
      for (var i = 0; i < records.length; i += 1) {
        var t = records[i].target;
        if (!(t instanceof Element && (t.closest(".nx-busy-pill") || (t === btn && records[i].attributeName === "class")))) { changed = true; break; }
      }
    });
    obs.observe(document.body, { subtree: true, childList: true, attributes: true, characterData: true });
    var at = Date.now();
    window.setTimeout(function () {
      obs.disconnect();
      var asked = started !== reqBefore || pending > 0;
      var moved = window.scrollY !== y || window.scrollX !== x;
      if (!changed && !asked && !moved && !document.hidden && Date.now() - at < 5000) say("바뀐 내용이 없습니다. 이미 그 상태이거나 처리할 항목이 없어요.");
    }, 1200);
  }, true);

  window.NexusClickFeedback = { pending: function () { return pending; } };
})();
