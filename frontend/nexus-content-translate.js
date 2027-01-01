/* NEXUS content translation (2026-12-21)
   Trend titles arrive in their market's language (Spanish, Hindi, English …).
   - Automatic: every trend card whose title is not in the chosen language gets a
     translated line under the title (batched, cached, via the workspace
     /translate endpoint — Google gtx, free, fail-open).
   - Manual: every trend card has a "번역" button on the right. It translates on
     demand when the automatic pass could not, and toggles 원문/번역 afterwards.
   - Setting: ⚙ 화면 설정 › "콘텐츠 번역" picks the target language
     (화면 언어 따라가기 / 한국어 / English / 日本語 / 번역 안 함), stored per browser.
   shortcut: the setting lives in localStorage only, upgrade to workspace settings
   sync if users ask for it across devices. */
(function () {
  "use strict";
  var STORE_KEY = "nexus-content-translate-target";
  var CACHE_KEY = "nexus-content-translate-cache-v1";
  var BATCH = 25;
  var bridge = null;
  var cache = {};
  var pending = {};
  var failed = {};
  var timer = 0;
  var busy = false;

  try { cache = JSON.parse(window.sessionStorage.getItem(CACHE_KEY) || "{}") || {}; } catch (_) { cache = {}; }
  function saveCache() {
    try {
      var keys = Object.keys(cache);
      if (keys.length > 1500) keys.slice(0, keys.length - 1500).forEach(function (k) { delete cache[k]; });
      window.sessionStorage.setItem(CACHE_KEY, JSON.stringify(cache));
    } catch (_) {}
  }

  function uiLocale() { return (window.NEXUS_I18N && window.NEXUS_I18N.getLocale && window.NEXUS_I18N.getLocale()) || "ko"; }
  function tr(text) { return (window.NEXUS_I18N && window.NEXUS_I18N.translate && window.NEXUS_I18N.translate(text)) || text; }
  function setting() {
    var v = "auto";
    try { v = window.localStorage.getItem(STORE_KEY) || "auto"; } catch (_) {}
    return ["auto", "ko", "en", "ja", "off"].indexOf(v) >= 0 ? v : "auto";
  }
  function target() { var v = setting(); return v === "auto" ? uiLocale() : v; }
  var LANG_NAME = { ko: "한국어", en: "English", ja: "日本語" };

  /* Is the text already in the target language? Heuristic only; the manual
     button still asks the server, which auto-detects. */
  function inTarget(text, lang) {
    if (!/\p{L}/u.test(text)) return true; /* any script counts: \w knows Latin letters only, so Thai or Japanese titles were skipped */
    if (lang === "ko") return /[\uac00-\ud7a3]/.test(text);
    if (lang === "ja") return /[\u3040-\u30ff]/.test(text);
    if (lang === "en") return /^[\x00-\x7f\u2000-\u206f\u00a0-\u00bf]*$/.test(text) && !/[ñáéíóúãõçàèìòùâêîôûäëïöüß]/i.test(text);
    return false;
  }
  function key(lang, text) { return lang + "|" + text; }

  /* ---------------- cards ---------------- */
  var CARD_RULES = [
    { card: ".item.trend", title: ".item-main > b", actions: ".toolbar" },
    { card: ".ngi-collected-row", title: ".ngi-collected-title strong", actions: null },
    { card: ".ngi-trending-item", title: "strong", actions: null },
    { card: ".ngd-post", title: ".ngd-post-main > strong", actions: null },
    { card: ".ngd-hero", title: ".ngd-hero-title", actions: ".ngd-hero-actions", append: true }
  ];
  function titleText(el) {
    if (!el) return "";
    /* global-intelligence keeps the untranslated title in title="" or data-ko-original */
    var original = el.dataset.koOriginal || el.getAttribute("data-nx-tr-source") || "";
    if (!original) {
      var clone = el.cloneNode(true);
      clone.querySelectorAll(".trend-rank,.nx-tr-line,.nx-tr-btn").forEach(function (n) { n.remove(); });
      original = clone.textContent || "";
      if (el.closest(".ngi-collected-row,.ngi-trending-item") && el.getAttribute("title")) original = el.getAttribute("title");
    }
    return original.replace(/\s+/g, " ").trim().slice(0, 240);
  }
  function cards(root) {
    var out = [];
    CARD_RULES.forEach(function (rule) {
      (root || document).querySelectorAll(rule.card).forEach(function (card) {
        var title = card.querySelector(rule.title);
        if (title) out.push({ card: card, title: title, rule: rule });
      });
    });
    return out;
  }
  function ensureButton(c) {
    var btn = c.card.querySelector(":scope .nx-tr-btn");
    if (btn) return btn;
    btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn nx-tr-btn";
    btn.setAttribute("data-nx-translate", "");
    btn.setAttribute("data-no-translate", "");
    var host = c.rule.actions ? c.card.querySelector(c.rule.actions) : null;
    var studio = host ? null : c.card.querySelector("[data-studio-draft], .ngi-collected-studio, .ngi-trending-actions button, .ngi-trend-actions button, .ngd-post > .ngd-make");
    if (host && c.rule.append) host.appendChild(btn);
    else if (host) host.insertBefore(btn, host.firstChild);
    else if (studio && studio.parentElement) studio.parentElement.insertBefore(btn, studio);
    else c.card.appendChild(btn);
    return btn;
  }
  function lineFor(c) {
    var line = c.card.querySelector(":scope .nx-tr-line");
    if (!line) {
      line = document.createElement("div");
      line.className = "nx-tr-line";
      line.setAttribute("data-no-translate", "");
      c.title.insertAdjacentElement("afterend", line);
    }
    return line;
  }
  function paintCard(c) {
    var lang = target();
    var text = titleText(c.title);
    if (!text) return;
    c.title.setAttribute("data-nx-tr-source", text);
    var btn = ensureButton(c);
    var line = c.card.querySelector(":scope .nx-tr-line");
    var k = key(lang, text);
    var value = cache[k];
    var hidden = c.card.getAttribute("data-nx-tr-hidden") === "true";
    if (setting() === "off" && !c.card.hasAttribute("data-nx-tr-manual")) {
      if (line) line.remove();
      setBtn(btn, "번역", "idle");
      return;
    }
    if (value && value.toLowerCase() !== text.toLowerCase()) {
      line = lineFor(c);
      line.textContent = (lang === "ko" ? "🌐 " : "🌐 ") + value;
      line.setAttribute("lang", lang);
      line.hidden = hidden;
      setBtn(btn, hidden ? "번역 보기" : "번역 숨기기", "done");
      return;
    }
    if (line) line.remove();
    if (pending[k]) { setBtn(btn, "번역 중…", "busy"); return; }
    if (value !== undefined || inTarget(text, lang)) { setBtn(btn, "번역", "same"); return; }
    if (failed[k]) { setBtn(btn, "다시 번역", "failed"); return; }
    setBtn(btn, "번역", "idle");
  }
  function setBtn(btn, label, state) {
    var text = tr(label);
    if (btn.textContent !== text) btn.textContent = text;
    btn.dataset.state = state;
    btn.setAttribute("aria-busy", state === "busy" ? "true" : "false");
    btn.title = tr("제목을 " + (LANG_NAME[target()] || target()) + "(으)로 번역");
  }

  /* ---------------- requests ---------------- */
  function ctx() {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    return { ws: s.active && s.active.workspace_id };
  }
  function request(texts, lang) {
    var c = ctx();
    if (!c.ws || !bridge || typeof bridge.api !== "function") return Promise.reject(new Error("no-workspace"));
    var qs = texts.map(function (t) { return "q=" + encodeURIComponent(t); }).join("&") + "&target=" + encodeURIComponent(lang);
    return bridge.api("/api/hosted/workspaces/" + encodeURIComponent(c.ws) + "/translate?" + qs);
  }
  function run(texts, lang) {
    texts.forEach(function (t) { pending[key(lang, t)] = true; });
    refresh();
    return request(texts, lang).then(function (res) {
      var items = (res && Array.isArray(res.items)) ? res.items : [];
      var seen = {};
      items.forEach(function (item) {
        if (!item || !item.source) return;
        var k = key(lang, String(item.source));
        seen[k] = true;
        if (item.translated && item.text) { cache[k] = String(item.text); delete failed[k]; }
        else if (item.reason === "already_localized") cache[k] = String(item.source);
        else failed[k] = item.reason || "unavailable";
      });
      texts.forEach(function (t) { var k = key(lang, t); if (!seen[k] && cache[k] === undefined) failed[k] = "no-result"; });
      saveCache();
    }).catch(function (err) {
      texts.forEach(function (t) { failed[key(lang, t)] = (err && err.message) || "error"; });
    }).then(function () {
      texts.forEach(function (t) { delete pending[key(lang, t)]; });
      refresh();
    });
  }
  function autoPass() {
    timer = 0;
    if (busy || setting() === "off" || !ctx().ws) return;
    var lang = target();
    var todo = [];
    cards().forEach(function (c) {
      if (!c.card.offsetParent) return;
      var text = titleText(c.title);
      var k = key(lang, text);
      if (!text || cache[k] !== undefined || pending[k] || failed[k] || inTarget(text, lang)) return;
      if (todo.indexOf(text) < 0) todo.push(text);
    });
    if (!todo.length) return;
    busy = true;
    run(todo.slice(0, BATCH), lang).then(function () { busy = false; if (todo.length > BATCH) schedule(); });
  }
  function schedule() { if (!timer) timer = window.setTimeout(autoPass, 450); }
  function refresh() { cards().forEach(paintCard); }

  /* ---------------- clicks ---------------- */
  function say(msg) { if (bridge && typeof bridge.say === "function") bridge.say(tr(msg)); }
  function onClick(event) {
    var btn = event.target instanceof Element ? event.target.closest("button[data-nx-translate]") : null;
    if (!btn) return;
    event.preventDefault();
    event.stopPropagation();
    var c = cards().filter(function (x) { return x.card.contains(btn); })[0];
    if (!c) return;
    var lang = target();
    var text = titleText(c.title);
    var k = key(lang, text);
    c.card.setAttribute("data-nx-tr-manual", "");
    if (pending[k]) return;
    var value = cache[k];
    if (value && value.toLowerCase() !== text.toLowerCase()) {
      var hidden = c.card.getAttribute("data-nx-tr-hidden") === "true";
      c.card.setAttribute("data-nx-tr-hidden", hidden ? "false" : "true");
      paintCard(c);
      return;
    }
    if (value !== undefined) {
      setBtn(btn, "이미 " + (LANG_NAME[lang] || lang), "same");
      window.setTimeout(function () { paintCard(c); }, 1600);
      return;
    }
    if (!ctx().ws) { setBtn(btn, "번역 불가", "failed"); say("워크스페이스에 로그인해야 번역할 수 있습니다."); return; }
    delete failed[k];
    run([text], lang).then(function () {
      if (failed[key(lang, text)]) say("번역 결과를 받지 못했습니다. 잠시 후 다시 눌러 주세요.");
      else if (cache[key(lang, text)] && cache[key(lang, text)].toLowerCase() === text.toLowerCase()) {
        setBtn(btn, "이미 " + (LANG_NAME[lang] || lang), "same");
        window.setTimeout(function () { paintCard(c); }, 1600);
      }
    });
  }
  function onChange(event) {
    var sel = event.target;
    if (!sel || sel.id !== "header-content-translate") return;
    try { window.localStorage.setItem(STORE_KEY, sel.value); } catch (_) {}
    failed = {};
    document.querySelectorAll("[data-nx-tr-hidden],[data-nx-tr-manual]").forEach(function (n) { n.removeAttribute("data-nx-tr-hidden"); n.removeAttribute("data-nx-tr-manual"); });
    refresh();
    schedule();
    say(sel.value === "off" ? "콘텐츠 자동 번역을 껐습니다. 카드의 번역 버튼으로 필요할 때만 번역할 수 있습니다." : "콘텐츠 번역 언어를 바꿨습니다.");
  }
  function syncSelect() {
    var sel = document.getElementById("header-content-translate");
    if (sel && sel.value !== setting()) sel.value = setting();
  }

  var bound = false;
  function init(nextBridge) {
    bridge = nextBridge || bridge;
    syncSelect();
    if (bound) { refresh(); schedule(); return; }
    bound = true;
    document.addEventListener("click", onClick, true);
    document.addEventListener("change", onChange);
    document.addEventListener("nexus:localechange", function () { syncSelect(); refresh(); schedule(); });
    var queued = false;
    var observer = new MutationObserver(function (records) {
      var relevant = records.some(function (r) {
        var t = r.target;
        if (!(t instanceof Element)) t = t && t.parentElement;
        return !(t && t.closest && t.closest(".nx-tr-line,.nx-tr-btn"));
      });
      if (!relevant || queued) return;
      queued = true;
      window.requestAnimationFrame(function () { queued = false; syncSelect(); refresh(); schedule(); });
    });
    observer.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden", "open", "aria-selected"] });
    refresh();
    schedule();
  }

  /* ---------------- titles drawn by other screens (map, simulation) ----------------
     want(titles) asks for what is missing and fires nexus:titles-translated; text(title) is the reading or "".
     The request is a GET, so a batch is cut by its address length: one Thai letter takes nine characters there. */
  var wanted = [], tries = {}, wantTimer = 0, wanting = false;
  function clean(t) { return String(t || "").replace(/\s+/g, " ").trim().slice(0, 240); }
  function text(t) { var s = clean(t), v = setting() === "off" ? "" : cache[key(target(), s)]; return v && v.toLowerCase() !== s.toLowerCase() ? v : ""; }
  function missing(t, lang) { var k = key(lang, t); return !!t && cache[k] === undefined && !pending[k] && !failed[k] && !inTarget(t, lang); }
  function drain() {
    wantTimer = 0; if (wanting || setting() === "off" || !ctx().ws) return;
    var lang = target(), batch = [], size = 0; wanted = wanted.filter(function (t) { return missing(t, lang); });
    while (wanted.length && batch.length < 12 && (size += encodeURIComponent(wanted[0]).length) < 6000) batch.push(wanted.shift());
    if (!batch.length) return;
    wanting = true;
    run(batch, lang).then(function () {
      wanting = false;
      batch.forEach(function (t) { var k = key(lang, t); if (!failed[k] || (tries[k] = (tries[k] || 0) + 1) > 3) return;
        if (failed[k] === "budget_exhausted") { delete failed[k]; wanted.push(t); return; }
        window.setTimeout(function () { delete failed[k]; want([t]); }, 25000 * tries[k]); /* the service did not answer: ask again shortly */
      });
      document.dispatchEvent(new CustomEvent("nexus:titles-translated")); if (wanted.length) drain();
    });
  }
  function want(titles, first) {
    var lang = target(), list = (titles || []).map(clean); if (first) list.forEach(function (t) { delete failed[key(lang, t)]; });
    list = list.filter(function (t, i) { return list.indexOf(t) === i && missing(t, lang); }); if (!list.length) return;
    wanted = first ? list.concat(wanted.filter(function (t) { return list.indexOf(t) < 0; })) : wanted.concat(list.filter(function (t) { return wanted.indexOf(t) < 0; })).slice(-120);
    clearTimeout(wantTimer); wantTimer = window.setTimeout(drain, first ? 0 : 400);
  }

  window.NexusContentTranslate = { text: text, want: want, init: init, target: target, setting: setting, inTarget: inTarget, refresh: refresh };
})();
