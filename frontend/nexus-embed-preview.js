/* Official-player preview for trend links (display only).
   Adds a "원본 재생" button next to a trend's source link when that link is a YouTube
   video / Short, and plays it in YouTube's own embedded player (youtube-nocookie).
   Nothing is saved, copied or re-hosted: the original creator's player, views and
   embed settings stay in charge. Other hosts keep the plain "원본 보기" link. */
(function () {
  "use strict";
  var SELECTOR = "a.ngd-tm-open, a.ngd-hero-open, a.ngi-src-link";
  var BTN = "nx-embed-btn";
  var LABEL = "\u25B6 \uC6D0\uBCF8 \uC7AC\uC0DD";
  var CLOSE = "\u25A0 \uC811\uAE30";

  function cleanId(id) { return /^[A-Za-z0-9_-]{6,20}$/.test(id || "") ? id : ""; }

  function parse(href) {
    try {
      var u = new URL(href, location.href);
      var h = u.hostname.replace(/^www\.|^m\./, "");
      if (h === "youtu.be") { var s = cleanId(u.pathname.slice(1)); return s ? { id: s, shorts: false } : null; }
      if (h === "youtube.com") {
        if (u.pathname === "/watch") { var v = cleanId(u.searchParams.get("v")); return v ? { id: v, shorts: false } : null; }
        var m = u.pathname.match(/^\/(shorts|embed|live)\/([^/?#]+)/);
        if (m && cleanId(m[2])) return { id: m[2], shorts: m[1] === "shorts" };
      }
    } catch (e) { /* not a URL */ }
    return null;
  }

  function hostOf(el) { return el.closest("li.ngd-post, article.ngd-hero, li.ngi-trending-item, li") || el.parentElement; }

  function css() {
    if (document.getElementById("nx-embed-css")) return;
    var st = document.createElement("style");
    st.id = "nx-embed-css";
    st.textContent =
      ".nx-embed-btn{margin-left:6px;padding:3px 9px;border:1px solid #6d5ce8;border-radius:999px;background:#fff;color:#4b3fc4;font:700 12px/1.4 inherit;cursor:pointer}" +
      ".nx-embed-btn:hover{background:#efeaff}" +
      ".nx-embed-box{flex-basis:100%;grid-column:1/-1;width:100%;margin:8px 0 2px;padding:8px;border:1px solid #d8d9e6;border-radius:12px;background:#0f1020;color:#d9dbf0}" +
      ".nx-embed-box iframe{display:block;width:100%;border:0;border-radius:8px;background:#000}" +
      ".nx-embed-box.is-short iframe{aspect-ratio:9/16;max-width:300px;margin:0 auto}" +
      ".nx-embed-box:not(.is-short) iframe{aspect-ratio:16/9}" +
      ".nx-embed-box p{margin:6px 2px 0;font-size:11.5px;color:#aeb1d6}" +
      ".nx-embed-box a{color:#c9c2ff}";
    document.head.appendChild(st);
  }

  function decorate(root) {
    root.querySelectorAll(SELECTOR).forEach(function (a) {
      if (a.dataset.nxEmbed) return;
      a.dataset.nxEmbed = "1";
      var info = parse(a.getAttribute("href"));
      if (!info) return;
      var b = document.createElement("button");
      b.type = "button";
      b.className = BTN;
      b.dataset.embedId = info.id;
      b.dataset.embedShort = info.shorts ? "1" : "";
      b.dataset.embedHref = a.getAttribute("href");
      b.textContent = LABEL;
      a.insertAdjacentElement("afterend", b);
    });
  }

  function toggle(b) {
    var host = hostOf(b);
    if (!host) return;
    var open = host.querySelector(":scope > .nx-embed-box");
    if (open) { open.remove(); b.textContent = LABEL; return; }
    var box = document.createElement("div");
    box.className = "nx-embed-box" + (b.dataset.embedShort ? " is-short" : "");
    var f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(b.dataset.embedId) + "?rel=0&playsinline=1";
    f.title = "YouTube";
    f.loading = "lazy";
    f.allow = "encrypted-media; picture-in-picture; fullscreen";
    f.referrerPolicy = "strict-origin-when-cross-origin";
    f.allowFullscreen = true;
    box.appendChild(f);
    var p = document.createElement("p");
    p.appendChild(document.createTextNode("\uC6D0\uC791\uC790\uC758 \uACF5\uC2DD \uD50C\uB808\uC774\uC5B4\uB85C \uC7AC\uC0DD\uD569\uB2C8\uB2E4. \uC7AC\uC0DD\uC774 \uC548 \uB418\uBA74 "));
    var link = document.createElement("a");
    link.href = b.dataset.embedHref;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "\uC6D0\uBCF8 \uC5F4\uAE30 \u2197";
    p.appendChild(link);
    p.appendChild(document.createTextNode(" (\uC0BD\uC785 \uD5C8\uC6A9\uC744 \uB048 \uC601\uC0C1\uC77C \uC218 \uC788\uC2B5\uB2C8\uB2E4)"));
    box.appendChild(p);
    host.appendChild(box);
    b.textContent = CLOSE;
  }

  document.addEventListener("click", function (e) {
    var b = e.target instanceof Element ? e.target.closest("." + BTN) : null;
    if (!b) return;
    e.preventDefault();
    e.stopPropagation();
    toggle(b);
  }, true);

  var timer = null;
  function schedule() { clearTimeout(timer); timer = setTimeout(function () { decorate(document); }, 250); }
  function start() {
    css();
    decorate(document);
    new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
