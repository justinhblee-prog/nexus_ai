/* NEXUS blog block editor (02 제작, 블로그 의뢰 상세).
   A block editor for blog requests that writes posts in the house style of the user's
   Tistory blog (jtrends): two templates, "비교 가이드형" (comparison guide) and
   "AI 시착 룩북형" (AI try-on lookbook). Blocks: hero image, AI image notice, intro,
   3-line summary box, price date, H2 section, comparison table, situational picks,
   product review, look figure, cautions, checklist, lowest-price CTA card and the
   affiliate disclosure. Output is inline-styled HTML that pastes into Tistory's HTML mode.
   Drafts are kept per request in this browser and, for signed-in editors, on the server
   (blog_editor_docs, blocks only) so they can be continued on another PC. The newer of
   the two wins when the editor opens.
   Purchase buttons carry a {{LINK_n}} slot and a Coupang search keyword: "쿠팡 링크 대기열 등록"
   queues the keywords for the home-PC Coupang bot, and issued link.coupang.com links are
   filled back in. "네이버 발행 큐로 보내기" / "티스토리 발행 대기열 등록" hand a post that meets
   the JTRENDS spec to the existing blog draft queue (pending), where 03 review still applies. */
(function () {
  "use strict";

  var C = {
    coral: "#f25555", pink: "#e02d6a", orange: "#ff7a3d", soft: "#fff4ef", softLine: "#ffd2c4",
    cell: "#fffaf8", text: "#222", sub: "#666", grey: "#f5f3f2", greyLine: "#e7e3e0", note: "#f7f5f2"
  };
  var FONT = "font-size:16.5px;line-height:1.85;color:" + C.text + ";";
  var CIRCLED = ["①", "②", "③", "④", "⑤", "⑥"];
  var TYPES = {
    hero: "대표 이미지", ai_notice: "AI 이미지 고지", intro: "도입", summary: "3줄 결론 요약", price_date: "가격 기준일",
    section: "소제목 + 본문", table: "비교표", picks: "상황별 추천", product: "제품 리뷰", look: "룩 이미지",
    caution: "주의할 점", checklist: "체크리스트", cta: "최저가 확인 버튼", disclosure: "파트너스 고지"
  };
  var TEMPLATES = { compare: "비교 가이드형", lookbook: "AI 시착 룩북형" };
  /* 2026-12-31 쿠팡 파트너스 1·2차 반려 + 공정위 지침으로 확정한 필수 문구.
     - 대가성 문구는 쿠팡 링크가 있는 글의 본문 최상단 첫 요소(대표 이미지보다 위)에 확정형으로.
     - AI 생성 가상인물 이미지가 1장이라도 있으면 글 최상단 고지 + 사진 좌상단 라벨.
     규칙 원문/근거: docs/BLOG_AFFILIATE_AI_DISCLOSURE_RULES.md */
  var DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
  var DISCLOSURE_STYLE = "margin:0 0 18px;padding:12px 16px;border:1.5px solid #C0392B;border-radius:10px;background:#fff4ef;color:#C0392B;font-size:19px;font-weight:bold;line-height:1.55;";
  var AI_NOTICE = "광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.";
  var AI_NOTICE_STYLE = "margin:0 0 18px;padding:12px 16px;border:1.5px solid #C0392B;border-radius:10px;background:#fff;color:#C0392B;font-size:16px;font-weight:bold;line-height:1.55;";
  var AI_PERSON_LABEL = "광고, 가상 인물";
  var AI_PERSON_LABEL_STYLE = "position:absolute;top:8px;left:8px;z-index:2;display:inline-block;padding:4px 10px;border-radius:999px;background:#111;color:#fff;border:1.5px solid #fff;font-size:13px;font-weight:800;line-height:1.2;letter-spacing:-0.2px;";
  var CONDITIONAL_DISCLOSURE = /(?:받을|제공받을)\s*수\s*(?:있|도)|수\s*있(?:습니다|음)|될\s*수\s*있/;
  var COUPANG_AFFILIATE = { platform: "coupang", disclosure: DISCLOSURE, active: true };

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function clean(v) { return String(v == null ? "" : v).replace(/\s+/g, " ").trim(); }
  function lines(v) { return String(v == null ? "" : v).split(/\n+/).map(clean).filter(Boolean); }
  function safeUrl(v) {
    var s = clean(v);
    return /^https:\/\/[^\s"'<>]+$/i.test(s) ? s : "";
  }
  function today() {
    var d = new Date();
    return d.getFullYear() + "." + String(d.getMonth() + 1).padStart(2, "0") + "." + String(d.getDate()).padStart(2, "0");
  }
  function paras(text) {
    return lines(text).map(function (p) { return '<p style="margin:0 0 14px;">' + esc(p) + "</p>"; }).join("");
  }
  function truthy(v) { return v === true || v === 1 || v === "1" || v === "true" || v === "on"; }
  function isDefinitiveDisclosure(text) {
    var t = clean(text);
    return t.indexOf("쿠팡 파트너스") >= 0 && t.indexOf("제공받습니다") >= 0 && !CONDITIONAL_DISCLOSURE.test(t);
  }
  /* 저장된 옛 문구("이 포스팅은...")나 조건부 문구는 렌더링 시 확정형 표준 문구로 바꾼다. */
  function normalizedDisclosureText(text) {
    var t = clean(text);
    if (!t || /쿠팡\s*파트너스|파트너스/.test(t)) return DISCLOSURE;
    return t;
  }
  function hasRequiredAiNotice(text) {
    var t = clean(text) || AI_NOTICE;
    return /광고/.test(t) && /인공지능|AI/.test(t) && /가상\s*인물|가상인물/.test(t);
  }
  /* 옛 상세 고지("이 글의 일부 이미지는 AI로 만든...")도 렌더링 시 필수 문장을 앞에 붙여 통과시킨다. */
  function isAiNoticeText(text) {
    var t = clean(text) || AI_NOTICE;
    return hasRequiredAiNotice(t) || (/AI/i.test(t) && /이미지|시착|연출/.test(t));
  }
  function isVirtualPersonBlock(b) {
    if (!b || (b.type !== "hero" && b.type !== "look")) return false;
    if (b.virtual_person === false || b.virtual_person === "false") return false;
    if (truthy(b.virtual_person)) return true;
    if (b.type === "look") return true;
    return /AI\s*(?:시착|화보|모델)|가상\s*인물|가상인물|시착\s*(?:연출|이미지)|인물\s*연출/i.test(clean([b.caption, b.alt, b.title].join(" ")));
  }
  function hasVirtualPerson(blocks) { return (blocks || []).some(isVirtualPersonBlock); }
  function aiPersonBadge() {
    return '<span class="ai-virtual-person-label" data-ai-virtual-person-label style="' + AI_PERSON_LABEL_STYLE + '">' + AI_PERSON_LABEL + "</span>";
  }
  /* 본문 최상단 맨 첫 요소는 대가성 고지, 그 바로 뒤(또는 위)가 AI 가상인물 고지.
     첫 고지 블록을 맨 앞으로 올리고, 쿠팡 CTA가 있는데 고지가 없으면 자동으로 넣는다.
     두 번째 이후 고지 블록은 원래 자리(보통 하단)에 남긴다. */
  function orderedForRender(blocks) {
    var list = (blocks || []).filter(Boolean);
    var rest = list.slice();
    var disc = null, ai = null, i;
    for (i = 0; i < rest.length; i += 1) { if (rest[i].type === "disclosure") { disc = rest.splice(i, 1)[0]; break; } }
    for (i = 0; i < rest.length; i += 1) { if (rest[i].type === "ai_notice") { ai = rest.splice(i, 1)[0]; break; } }
    var hasCta = list.some(function (b) { return b.type === "cta"; });
    if (!disc && hasCta) disc = { type: "disclosure", text: DISCLOSURE, auto: true };
    if (!ai && hasVirtualPerson(list)) ai = { type: "ai_notice", text: AI_NOTICE, auto: true };
    var out = [];
    if (disc) out.push(disc);
    if (ai) out.push(ai);
    return out.concat(rest);
  }

  /* ---------- blocks -> Tistory HTML (inline styles) ---------- */
  var R = {
    hero: function (b) {
      var src = safeUrl(b.src);
      var person = isVirtualPersonBlock(b) && !!src;
      return '<figure style="position:relative;margin:0 0 22px;text-align:center;">' +
        (person ? aiPersonBadge() : "") +
        (src ? '<img src="' + esc(src) + '" alt="' + esc(person ? AI_PERSON_LABEL + " · " + (b.alt || b.caption) : (b.alt || b.caption)) + '" style="max-width:100%;border-radius:14px;">'
          : '<div style="padding:60px 12px;border:1.5px dashed ' + C.softLine + ';border-radius:14px;color:' + C.sub + ';background:' + C.soft + ';">대표 이미지 자리 (AI 연출 이미지)</div>') +
        (b.caption ? '<figcaption style="margin-top:8px;font-size:13px;color:' + C.sub + ';">' + (person ? '<b>' + esc(AI_PERSON_LABEL) + '</b> · ' : "") + esc(b.caption) + "</figcaption>" : "") + "</figure>";
    },
    ai_notice: function (b) {
      var text = clean(b.text) || AI_NOTICE;
      if (!hasRequiredAiNotice(text)) text = AI_NOTICE + " " + text;
      return '<div data-ai-virtual-person-notice style="' + AI_NOTICE_STYLE + '">' + esc(text) + "</div>";
    },
    intro: function (b) { return '<div style="margin:0 0 22px;">' + paras(b.text) + "</div>"; },
    summary: function (b) {
      var items = lines(b.items);
      return '<div style="margin:0 0 26px;padding:18px 20px;background:' + C.soft + ";border:1.5px solid " + C.softLine + ';border-radius:18px;">' +
        '<p style="margin:0 0 10px;font-weight:800;color:' + C.pink + ';">💡 3줄 결론 요약</p>' +
        '<ol style="margin:0;padding-left:20px;">' + items.map(function (i) { return '<li style="margin:4px 0;">' + esc(i) + "</li>"; }).join("") + "</ol></div>";
    },
    price_date: function (b) {
      return '<p style="margin:0 0 22px;font-size:13.5px;color:' + C.sub + ';">※ 가격 기준일 ' + esc(b.text || today()) + " · 가격은 판매처 사정에 따라 바뀔 수 있습니다.</p>";
    },
    section: function (b) {
      return '<h2 style="margin:34px 0 14px;padding-left:12px;border-left:4.8px solid ' + C.coral + ';font-size:21px;font-weight:800;">' + esc(b.heading) + "</h2>" + paras(b.text);
    },
    table: function (b) {
      var rows = lines(b.rows).map(function (r) { return r.split("|").map(clean); });
      var cols = String(b.columns || "").split(/[|\n]/).map(clean).filter(Boolean);
      if (!cols.length && rows.length) cols = rows.shift();
      var th = 'style="padding:10px 12px;background:' + C.soft + ";color:" + C.pink + ";font-weight:800;border:1px solid " + C.softLine + ';text-align:left;"';
      return (b.heading ? '<h2 style="margin:34px 0 14px;padding-left:12px;border-left:4.8px solid ' + C.coral + ';font-size:21px;font-weight:800;">' + esc(b.heading) + "</h2>" : "") +
        '<div style="overflow-x:auto;margin:0 0 22px;"><table style="width:100%;border-collapse:collapse;font-size:15px;">' +
        "<thead><tr>" + cols.map(function (c) { return "<th " + th + ">" + esc(c) + "</th>"; }).join("") + "</tr></thead><tbody>" +
        rows.map(function (r) {
          return "<tr>" + cols.map(function (_, i) {
            return '<td style="padding:10px 12px;border:1px solid ' + C.greyLine + ";" + (i === 0 ? "background:" + C.cell + ";font-weight:700;" : "") + '">' + esc(r[i] || "") + "</td>";
          }).join("") + "</tr>";
        }).join("") + "</tbody></table></div>";
    },
    picks: function (b) {
      var items = lines(b.items).map(function (l) { var p = l.split("|"); return { head: clean(p[0]), body: clean(p.slice(1).join("|")) }; });
      return '<h2 style="margin:34px 0 14px;padding-left:12px;border-left:4.8px solid ' + C.coral + ';font-size:21px;font-weight:800;">' + esc(b.heading || "상황별 추천") + "</h2>" +
        items.map(function (it, i) {
          return '<h3 style="margin:20px 0 8px;font-size:18px;font-weight:800;">' + (CIRCLED[i] || i + 1 + ".") + " " + esc(it.head) + "</h3>" + (it.body ? '<p style="margin:0 0 14px;">' + esc(it.body) + "</p>" : "");
        }).join("");
    },
    product: function (b) {
      var points = lines(b.points);
      var verdict = clean(b.verdict);
      return '<div style="margin:0 0 26px;padding:18px 20px;border:1px solid ' + C.greyLine + ';border-radius:16px;">' +
        '<h3 style="margin:0 0 8px;font-size:18px;font-weight:800;">' + esc(b.name) + "</h3>" +
        (b.spec ? '<p style="margin:0 0 10px;font-size:14px;color:' + C.sub + ';">스펙 · ' + esc(b.spec) + "</p>" : "") +
        (points.length ? '<p style="margin:0 0 4px;font-weight:700;">포인트</p><ul style="margin:0 0 10px;padding-left:20px;">' + points.slice(0, 3).map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") + "</ul>" : "") +
        (b.cons ? '<p style="margin:0 0 10px;"><b>아쉬운 점(후기)</b> · ' + esc(b.cons) + "</p>" : "") +
        (verdict ? '<p style="margin:0 0 10px;"><b>' + (/패스/.test(verdict) ? "👋 " : "👍 ") + esc(verdict) + "</b></p>" : "") +
        (b.quote ? '<blockquote style="margin:0;padding:10px 14px;border-left:4px solid ' + C.softLine + ";background:" + C.cell + ';color:#444;">💬 ' + esc(b.quote) + "</blockquote>" : "") +
        "</div>";
    },
    look: function (b) {
      var src = safeUrl(b.src);
      var person = isVirtualPersonBlock(b) && !!src;
      return (b.title ? '<h3 style="margin:24px 0 10px;font-size:18px;font-weight:800;">' + esc(b.title) + "</h3>" : "") +
        '<figure style="position:relative;margin:0 0 22px;text-align:center;">' +
        (person ? aiPersonBadge() : "") +
        (src ? '<img src="' + esc(src) + '" alt="' + esc(person ? AI_PERSON_LABEL + " · " + (b.caption || b.title) : (b.caption || b.title)) + '" style="max-width:100%;border-radius:14px;">'
          : '<div style="padding:80px 12px;border:1.5px dashed #d9d3cc;border-radius:14px;color:' + C.sub + ";background:" + C.note + ';">AI 시착 이미지 자리</div>') +
        (b.caption ? '<figcaption style="margin-top:8px;font-size:13px;color:' + C.sub + ';">' + (person ? '<b>' + esc(AI_PERSON_LABEL) + '</b> · ' : "") + esc(b.caption) + "</figcaption>" : "") + "</figure>";
    },
    caution: function (b) {
      return '<h2 style="margin:34px 0 14px;padding-left:12px;border-left:4.8px solid ' + C.coral + ';font-size:21px;font-weight:800;">' + esc(b.heading || "주의할 점") + "</h2>" +
        '<ul style="margin:0 0 22px;padding-left:20px;">' + lines(b.items).map(function (i) { return '<li style="margin:4px 0;">' + esc(i) + "</li>"; }).join("") + "</ul>";
    },
    checklist: function (b) {
      return '<h2 style="margin:34px 0 14px;padding-left:12px;border-left:4.8px solid ' + C.coral + ';font-size:21px;font-weight:800;">' + esc(b.heading || "5분 체크리스트") + "</h2>" +
        '<ol style="margin:0 0 22px;padding-left:22px;">' + lines(b.items).map(function (i) { return '<li style="margin:4px 0;">' + esc(i) + "</li>"; }).join("") + "</ol>";
    },
    cta: function (b, opts) {
      var url = safeUrl(b.url);
      var slot = slotOf(b);
      if (!url && slot && opts && opts.exportMode) url = "{{LINK_" + slot + "}}";
      var label = "👉 " + (clean(b.product) || "상품") + " 쿠팡 최저가 확인하기";
      var button = 'style="display:block;padding:15px 12px;border-radius:12px;background:linear-gradient(120deg,' + C.orange + " 0%," + C.coral + " 50%," + C.pink + ' 100%);color:#fff;font-weight:800;text-align:center;text-decoration:none;"';
      return '<div style="margin:30px 0 18px;padding:18px 20px;background:#fff;border:1px solid #f1e6e0;border-radius:16px;">' +
        '<p style="margin:0 0 12px;font-weight:800;">🛒 오늘 최저가 확인</p>' +
        (b.note ? '<p style="margin:0 0 12px;font-size:14px;color:' + C.sub + ';">' + esc(b.note) + "</p>" : "") +
        (url ? '<a href="' + esc(url) + '" target="_blank" rel="noopener sponsored" ' + button + ">" + esc(label) + "</a>"
          : '<span ' + button + ' data-missing-link="true">' + esc(label) + " (링크 입력 필요)</span>") +
        "</div>";
    },
    disclosure: function (b) {
      return '<p data-coupang-disclosure style="' + DISCLOSURE_STYLE + '">' + esc(normalizedDisclosureText(b.text)) + "</p>";
    }
  };

  function slotOf(b) {
    var n = parseInt(String((b && b.slot) || "").replace(/^\s*(?:LINK_)?/i, ""), 10);
    return n >= 1 && n <= 50 ? n : 0;
  }

  /* opts.exportMode: a CTA without a link keeps its {{LINK_n}} placeholder for the queue. */
  function toHtml(blocks, opts) {
    return '<div class="nexus-jtrends-post" style="' + FONT + '">' + orderedForRender(blocks).map(function (b) {
      var fn = R[b && b.type];
      return fn ? fn(b, opts) : "";
    }).join("") + "</div>";
  }

  /* Plain lines + image placeholders for the Naver watcher (SmartEditor has no HTML mode). */
  function toLines(blocks) {
    var out = [], images = [], k = 0;
    var push = function (v) { lines(v).forEach(function (l) { out.push(l); }); };
    var head = function (v) { if (clean(v)) out.push("■ " + clean(v)); };
    orderedForRender(blocks).forEach(function (b) {
      var src = safeUrl(b.src);
      switch (b.type) {
        case "hero": case "look":
          if (b.type === "look") head(b.title);
          if (src) {
            k += 1;
            var person = isVirtualPersonBlock(b);
            var alt = clean(b.alt || b.caption || b.title);
            out.push("{{image:img_" + k + "}}");
            images.push({ placeholder: "img_" + k, url: src, alt: person ? AI_PERSON_LABEL + " · " + alt : alt, caption: clean(b.caption), label: person ? AI_PERSON_LABEL : "", ai_virtual_person: person });
          }
          if (isVirtualPersonBlock(b)) out.push(AI_PERSON_LABEL + (clean(b.caption) ? " · " + clean(b.caption) : ""));
          else push(b.caption);
          break;
        case "ai_notice": push((hasRequiredAiNotice(b.text) ? (clean(b.text) || AI_NOTICE) : AI_NOTICE + " " + clean(b.text || ""))); break;
        case "intro": push(b.text); break;
        case "summary": out.push("💡 3줄 결론 요약"); lines(b.items).forEach(function (l, i) { out.push((CIRCLED[i] || i + 1 + ".") + " " + l); }); break;
        case "price_date": out.push("※ 가격 기준일 " + (clean(b.text) || today())); break;
        case "section": head(b.heading); push(b.text); break;
        case "table":
          head(b.heading);
          var cols = String(b.columns || "").split(/[|\n]/).map(clean).filter(Boolean);
          if (cols.length) out.push(cols.join(" | "));
          lines(b.rows).forEach(function (r) { out.push(r.split("|").map(clean).join(" | ")); }); break;
        case "picks": head(b.heading || "상황별 추천"); lines(b.items).forEach(function (l, i) { var p = l.split("|"); out.push((CIRCLED[i] || i + 1 + ".") + " " + clean(p[0]) + (p.length > 1 ? " - " + clean(p.slice(1).join("|")) : "")); }); break;
        case "product":
          out.push("▶ " + clean(b.name)); if (clean(b.spec)) out.push("스펙 · " + clean(b.spec));
          lines(b.points).slice(0, 3).forEach(function (l) { out.push("- " + l); });
          if (clean(b.cons)) out.push("아쉬운 점(후기) · " + clean(b.cons));
          if (clean(b.verdict)) out.push(clean(b.verdict)); if (clean(b.quote)) out.push("💬 " + clean(b.quote)); break;
        case "caution": head(b.heading || "주의할 점"); lines(b.items).forEach(function (l) { out.push("- " + l); }); break;
        case "checklist": head(b.heading || "5분 체크리스트"); lines(b.items).forEach(function (l, i) { out.push(i + 1 + ". " + l); }); break;
        case "cta":
          var url = safeUrl(b.url) || (slotOf(b) ? "{{LINK_" + slotOf(b) + "}}" : "");
          if (clean(b.note)) out.push(clean(b.note));
          out.push("👉 " + (clean(b.product) || "상품") + " 쿠팡 최저가 확인하기" + (url ? ": " + url : "")); break;
        case "disclosure": push(normalizedDisclosureText(b.text)); break;
      }
    });
    return { lines: out, images: images };
  }

  function textLength(blocks) {
    var tmp = toHtml(blocks).replace(/<[^>]+>/g, " ").replace(/&[a-z#0-9]+;/gi, " ");
    return tmp.replace(/\s+/g, "").length;
  }

  /* JTRENDS publishing spec; images, disclosure and CTA gate the queue buttons, length is advisory. */
  var JT_MIN = 2000, JT_MAX = 2800;
  function jtrends(blocks) {
    var list = blocks || [];
    var imgs = list.filter(function (b) { return (b.type === "hero" || b.type === "look") && safeUrl(b.src); }).length;
    var len = textLength(list);
    var ctas = list.filter(function (b) { return b.type === "cta"; });
    var aiPerson = hasVirtualPerson(list);
    return [
      { key: "images", label: "이미지 " + imgs + "장 (2장 이상)", ok: imgs >= 2, gate: true },
      { key: "length", label: "본문 " + len.toLocaleString() + "자 (2,000~2,800 권장)", ok: len >= JT_MIN && len <= JT_MAX, gate: false },
      { key: "disclosure", label: "파트너스 고지문", ok: list.some(function (b) { return b.type === "disclosure" && isDefinitiveDisclosure(normalizedDisclosureText(b.text)); }), gate: true },
      { key: "ai_person", label: "AI 가상인물 고지", ok: !aiPerson || list.some(function (b) { return b.type === "ai_notice" && isAiNoticeText(b.text); }), gate: true },
      { key: "cta", label: "{{LINK_N}} CTA", ok: ctas.length > 0 && ctas.every(function (b) { return !!safeUrl(b.url) || !!slotOf(b); }), gate: true }
    ];
  }
  function queueReady(blocks) { return jtrends(blocks).every(function (c) { return c.ok || !c.gate; }); }

  /* Checks before the post goes to approval. */
  function checks(blocks) {
    var list = blocks || [];
    var has = function (t) { return list.some(function (b) { return b.type === t; }); };
    var ctas = list.filter(function (b) { return b.type === "cta"; });
    var images = list.filter(function (b) { return b.type === "hero" || b.type === "look"; });
    var aiPerson = hasVirtualPerson(list);
    return [
      { label: "3줄 결론 요약", ok: has("summary") },
      { label: "파트너스 고지", ok: !ctas.length || list.some(function (b) { return b.type === "disclosure" && isDefinitiveDisclosure(normalizedDisclosureText(b.text)); }) },
      { label: "구매 링크 https", ok: ctas.every(function (b) { return !!safeUrl(b.url); }) },
      { label: "AI 이미지 고지", ok: !aiPerson || list.some(function (b) { return b.type === "ai_notice" && isAiNoticeText(b.text); }) },
      { label: "이미지 대체 텍스트", ok: images.every(function (b) { return !safeUrl(b.src) || clean(b.alt || b.caption || b.title); }) },
      { label: "가격 기준일", ok: !list.some(function (b) { return b.type === "table" || b.type === "cta"; }) || has("price_date") }
    ];
  }

  /* ---------- seed blocks from a request / blog package ---------- */
  function seed(template, src) {
    var s = src || {};
    var pkg = s.pkg || {};
    var topic = clean(s.topic || pkg.topic || pkg.headline) || "주제";
    var sections = Array.isArray(pkg.sections) ? pkg.sections.filter(function (x) { return x && !x.table; }) : [];
    var products = Array.isArray(pkg.products) && pkg.products.length ? pkg.products : [
      { name: "제품 1", spec: "스펙 확인 필요", price: "가격 확인 필요", note: "한 줄평" },
      { name: "제품 2", spec: "스펙 확인 필요", price: "가격 확인 필요", note: "한 줄평" },
      { name: "제품 3", spec: "스펙 확인 필요", price: "가격 확인 필요", note: "한 줄평" }
    ];
    var summary = (Array.isArray(pkg.key_summary) && pkg.key_summary.length ? pkg.key_summary
      : template === "lookbook" ? [topic + " 핵심만 먼저 정리했습니다.", "AI 시착 룩 2가지로 실제 코디 느낌을 보여드립니다.", "제품별 포인트와 아쉬운 점, 추천 대상을 정리했습니다."]
        : [topic + " 핵심만 먼저 정리했습니다.", "가격·스펙은 아래 비교표에서 한눈에 볼 수 있습니다.", "상황별로 어떤 걸 고르면 되는지 정리했습니다."]).join("\n");
    var intro = sections[0] && sections[0].paragraphs ? sections[0].paragraphs.join("\n") : topic + "을(를) 고민하는 분들을 위해 직접 비교해 정리했습니다.";
    var body = sections.slice(1, 3).map(function (x) { return { type: "section", heading: x.heading, text: (x.paragraphs || []).join("\n") }; });
    var first = products[0] || {};
    /* The SEO package seeds placeholder product names ("제품 1 · 가성비"). The
       real product name for the CTA is the request topic so the approval
       preview and affiliate link panel show it instead of "제품 1", and the
       comparison rows use topic-based labels instead of placeholders. */
    var ctaProduct = function (product) {
      var name = clean(product && product.name);
      return name && !/^제품\s*\d/.test(name) ? name : topic;
    };
    var ctaKeyword = function (product) {
      var name = clean(product && product.name);
      return name && !/^제품\s*\d/.test(name) ? name : topic;
    };
    var productName = function (product, index) {
      var name = clean(product && product.name);
      if (name && !/^제품\s*\d/.test(name)) return name;
      return topic + " " + (["가성비", "추천", "프리미엄"][index] || ("추천 " + (index + 1)));
    };
    products = products.map(function (p, i) { return Object.assign({}, p, { name: productName(p, i) }); });
    var url = "";
    (pkg.ctas || []).some(function (c) { if (c && c.active && safeUrl(c.url)) { url = c.url; return true; } return false; });
    if (template === "lookbook") {
      return [
        { type: "hero", src: "", caption: topic + " · AI 시착 연출 이미지", alt: topic + " 대표 이미지", virtual_person: true },
        { type: "ai_notice", text: AI_NOTICE },
        { type: "intro", text: intro },
        { type: "summary", items: summary },
        { type: "price_date", text: today() },
        { type: "look", title: "Look 1", src: "", caption: topic + " 코디 1", virtual_person: true },
        { type: "look", title: "Look 2", src: "", caption: topic + " 코디 2", virtual_person: true }
      ].concat(products.slice(0, 3).map(function (p) {
        return { type: "product", name: p.name, spec: p.spec + (p.price && !/확인/.test(p.price) ? " · " + p.price : ""), points: "핏·소재 포인트\n코디 활용도\n가격 대비 만족도", cons: "후기에서 많이 나온 아쉬운 점", verdict: "이런 분께 추천", quote: p.note };
      })).concat([
        { type: "checklist", heading: "5분 체크리스트", items: "내 체형과 기장 확인\n소재 혼용률 확인\n세탁 방법 확인\n교환·반품 조건 확인\n최저가와 쿠폰 확인" },
        { type: "cta", product: ctaProduct(first), url: url, slot: "1", keyword: ctaKeyword(first), note: "가격은 시간마다 바뀌니 구매 직전에 다시 확인하세요." },
        { type: "disclosure", text: DISCLOSURE }
      ]);
    }
    return [
      { type: "hero", src: "", caption: topic + " · AI 연출 이미지", alt: topic + " 대표 이미지", virtual_person: false },
      { type: "intro", text: intro },
      { type: "summary", items: summary },
      { type: "price_date", text: today() }
    ].concat(body).concat([
      { type: "table", heading: "한눈에 비교", columns: "제품|스펙|가격|한줄평", rows: products.slice(0, 6).map(function (p) { return [p.name, p.spec, p.price, p.note].join(" | "); }).join("\n") },
      { type: "picks", heading: "상황별 추천", items: products.slice(0, 3).map(function (p, i) { return (["가성비를 원하면", "무난한 선택을 원하면", "최고 사양을 원하면"][i] || "추천") + " → " + p.name + " | " + (p.note || ""); }).join("\n") },
      { type: "caution", heading: "주의할 점", items: "설치 공간과 크기를 먼저 확인하세요.\n소모품·유지비까지 함께 계산하세요.\n후기에서 반복되는 불만을 확인하세요." },
      { type: "cta", product: ctaProduct(first), url: url, slot: "1", keyword: ctaKeyword(first), note: "가격은 시간마다 바뀌니 구매 직전에 다시 확인하세요." },
      { type: "disclosure", text: DISCLOSURE }
    ]);
  }

  function blankBlock(type) {
    var b = { type: type };
    if (type === "summary") b.items = "\n\n";
    if (type === "table") { b.columns = "제품|스펙|가격|한줄평"; b.rows = ""; }
    if (type === "disclosure") b.text = DISCLOSURE;
    if (type === "ai_notice") b.text = AI_NOTICE;
    if (type === "price_date") b.text = today();
    if (type === "cta") b.slot = "1";
    if (type === "hero") b.virtual_person = false;
    if (type === "look") b.virtual_person = true;
    return b;
  }

  /* ---------- editor ---------- */
  var FIELDS = {
    hero: [["src", "이미지 주소 (https)"], ["caption", "캡션"], ["alt", "대체 텍스트"], ["virtual_person", "AI 가상인물 이미지 (본문 고지 + 사진 '광고, 가상 인물' 라벨)", "checkbox"]],
    ai_notice: [["text", "고지 문구", 2]], intro: [["text", "도입 (줄마다 문단)", 4]], summary: [["items", "요약 3줄 (줄마다 1개)", 3]],
    price_date: [["text", "기준일"]], section: [["heading", "소제목"], ["text", "본문 (줄마다 문단)", 5]],
    table: [["heading", "소제목"], ["columns", "열 (| 로 구분)"], ["rows", "행 (줄마다 1행, | 로 구분)", 5]],
    picks: [["heading", "소제목"], ["items", "추천 (줄마다: 제목 | 설명)", 4]],
    product: [["name", "제품명"], ["spec", "스펙"], ["points", "포인트 3개 (줄마다)", 3], ["cons", "아쉬운 점(후기)"], ["verdict", "추천·패스"], ["quote", "💬 한마디"]],
    look: [["title", "제목 (예: Look 1)"], ["src", "이미지 주소 (https)"], ["caption", "캡션"], ["virtual_person", "AI 가상인물 이미지 (본문 고지 + 사진 '광고, 가상 인물' 라벨)", "checkbox"]],
    caution: [["heading", "소제목"], ["items", "주의할 점 (줄마다)", 3]], checklist: [["heading", "소제목"], ["items", "체크 항목 (줄마다)", 5]],
    cta: [["product", "상품명"], ["keyword", "쿠팡 검색어 (봇이 링크 발급)"], ["slot", "링크 번호 (LINK_n)"], ["url", "구매 링크 (https, 비우면 {{LINK_n}})"], ["note", "안내 문구"]], disclosure: [["text", "고지 문구", 2]]
  };

  var bridge = null, host = null, current = null, state = {}, meta = {};

  /* 2026-12-21: one canonical document key per topic. The production board merges
     a queued blog draft (post_id "t:<uuid>:naver_blog") into the topic item as
     item.blogId; using blogId first changed the storage key and doc path and made
     the editor drop the saved blocks for a blank seed. baseDocId strips the channel
     suffix so local and server documents always resolve to the same key before and
     after the merge. */
  function stripChannelSuffix(value) { return String(value || "").replace(/:(naver_blog|tistory)$/i, ""); }
  function baseDocId(item) {
    var id = String((item && item.id) || "");
    var blogId = String((item && item.blogId) || "");
    var fromId = stripChannelSuffix(id);
    var fromBlog = stripChannelSuffix(blogId);
    if (fromId.indexOf("t:") === 0) return fromId;
    if (fromBlog) return fromBlog;
    if (fromId.indexOf("b:") === 0) return stripChannelSuffix(fromId.slice(2));
    return fromId || "blog";
  }
  function storeKey(item) { return "nexus-blog-blocks:" + baseDocId(item); }
  function legacyStoreKeys(item) {
    var key = storeKey(item), out = [];
    [String((item && item.blogId) || ""), String((item && item.id) || "")].forEach(function (raw) {
      if (!raw) return;
      var variants = [raw, stripChannelSuffix(raw), "b:" + raw, "b:" + stripChannelSuffix(raw)];
      if (raw.indexOf("b:") === 0) variants.push(raw.slice(2));
      variants.forEach(function (variant) {
        var candidate = "nexus-blog-blocks:" + variant;
        if (variant && candidate !== key && out.indexOf(candidate) < 0) out.push(candidate);
      });
    });
    return out;
  }
  function readSavedDoc(key) {
    try { var saved = JSON.parse(window.localStorage.getItem(key) || "null"); return saved && Array.isArray(saved.blocks) ? saved : null; } catch (_) { return null; }
  }
  function load(item) {
    var key = storeKey(item);
    if (state[key]) return state[key];
    var saved = readSavedDoc(key);
    if (!saved) {
      /* Migrate a document saved under the old blogId/id key. */
      var legacyKeys = legacyStoreKeys(item);
      for (var i = 0; i < legacyKeys.length; i += 1) {
        saved = readSavedDoc(legacyKeys[i]);
        if (saved) { try { window.localStorage.setItem(key, JSON.stringify(saved)); } catch (_) {} break; }
      }
    }
    if (!saved) {
      var template = /룩북|코디|시착|패딩|니트|lookbook|outfit/i.test(item.title || "") ? "lookbook" : "compare";
      saved = { template: template, blocks: seed(template, { topic: item.title, pkg: packageFor(item) }), saved_at: "" };
    }
    state[key] = saved;
    return saved;
  }
  function persist(item) {
    var key = storeKey(item), doc = state[key];
    doc.saved_at = new Date().toISOString();
    try { window.localStorage.setItem(key, JSON.stringify(doc)); return true; } catch (_) { return false; }
  }

  /* ---------- server drafts (one per blog request, blocks only) ---------- */
  function ctx() {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    return { ws: s.active && s.active.workspace_id, role: s.active && s.active.member_role, sample: !!s.samplePreview };
  }
  function m(item) { var key = storeKey(item); return meta[key] || (meta[key] = { server: "idle", serverAt: "", message: "", dirty: false }); }
  function docKey(item) { return String(baseDocId(item) || "blog").replace(/[^A-Za-z0-9._:-]/g, "-").slice(0, 200); }
  function serverPath(item) {
    return "/api/hosted/workspaces/" + encodeURIComponent(ctx().ws) + "/blog-editor/docs/" + encodeURIComponent(docKey(item));
  }
  function serverReady() { var c = ctx(); return !!(bridge && typeof bridge.api === "function" && c.ws && !c.sample); }
  function canWrite() { var r = String(ctx().role || "").toLowerCase(); return r === "owner" || r === "admin" || r === "editor"; }
  function time(iso) { var t = new Date(iso); return isNaN(t) ? "" : t.toLocaleTimeString("ko-KR"); }

  function pull(item) {
    var info = m(item), key = storeKey(item);
    if (info.server !== "idle") return;
    if (!serverReady()) { info.server = "off"; return; }
    info.server = "loading";
    bridge.api(serverPath(item)).then(function (r) {
      var d = r && r.doc, doc = state[key];
      info.server = "ok";
      if (d && Array.isArray(d.blocks) && d.blocks.length) {
        info.serverAt = d.updated_at || "";
        if (!info.dirty && (Date.parse(d.updated_at) || 0) > (Date.parse(doc.saved_at) || 0)) {
          doc.template = TEMPLATES[d.template] ? d.template : doc.template;
          doc.blocks = d.blocks;
          doc.saved_at = d.updated_at;
          try { window.localStorage.setItem(key, JSON.stringify(doc)); } catch (_) {}
          if (current && storeKey(current) === key) { paint(); return; }
        }
      }
      showSaved();
    }, function (e) {
      info.server = "error"; info.message = (e && e.message) || "";
      showSaved();
    });
  }
  function push(item) {
    var doc = state[storeKey(item)], info = m(item);
    return bridge.api(serverPath(item), {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: String(item.title || "").slice(0, 300), template: doc.template, blocks: doc.blocks })
    }).then(function (r) {
      info.server = "ok"; info.message = "";
      info.serverAt = (r && r.doc && r.doc.updated_at) || new Date().toISOString();
      return true;
    }, function (e) {
      info.server = "error"; info.message = (e && e.message) || "";
      return false;
    });
  }
  function savedLabel(item, doc) {
    var info = m(item);
    if (info.server === "loading") return "서버 초안 확인 중…";
    if (info.server === "saving") return "서버에 저장 중…";
    if (info.serverAt && info.server === "ok") return "서버에 저장됨 · " + time(info.serverAt) + (info.dirty ? " · 저장 안 된 변경 있음" : "");
    var local = doc.saved_at ? "이 브라우저에 저장됨 · " + time(doc.saved_at) : "아직 저장 전";
    if (info.server === "error") return local + " · 서버 연결 실패: " + info.message;
    return local + (info.dirty ? " · 저장 안 된 변경 있음" : "");
  }
  function showSaved() {
    if (!host || !current) return;
    var el = host.querySelector("[data-bb-saved]");
    if (el) el.textContent = savedLabel(current, load(current));
  }
  function packageFor(item) {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    var found = (s.reviewBlogItems || []).filter(function (b) { return String(b.post_id || b.draft_id || b.id) === String(item.blogId); })[0];
    if (found && found.package) return found.package;
    try { if (window.NEXUS_NAVER_BLOG && window.NEXUS_NAVER_BLOG.build) return window.NEXUS_NAVER_BLOG.build({ topic: item.title, region: item.region }); } catch (_) {}
    return null;
  }

  function editorHtml(item, doc) {
    var rows = doc.blocks.map(function (b, i) {
      var fields = (FIELDS[b.type] || []).map(function (f) {
        var v = b[f[0]] == null ? "" : String(b[f[0]]);
        if (f[2] === "checkbox") return '<label class="bb-check"><input type="checkbox" data-bb-field="' + f[0] + '" data-bb-index="' + i + '"' + (isVirtualPersonBlock(b) ? " checked" : "") + "> <span>" + esc(f[1]) + "</span></label>";
        return '<label class="bb-field"><span>' + esc(f[1]) + "</span>" + (f[2] ? '<textarea rows="' + f[2] + '" data-bb-field="' + f[0] + '" data-bb-index="' + i + '">' + esc(v) + "</textarea>"
          : '<input type="text" value="' + esc(v) + '" data-bb-field="' + f[0] + '" data-bb-index="' + i + '">') + "</label>";
      }).join("");
      return '<div class="bb-block"><div class="bb-block-head"><b>' + (i + 1) + ". " + esc(TYPES[b.type] || b.type) + linkBadge(item, b) + "</b><span>" +
        '<button type="button" data-bb-move="-1" data-bb-index="' + i + '" aria-label="위로">↑</button><button type="button" data-bb-move="1" data-bb-index="' + i + '" aria-label="아래로">↓</button><button type="button" data-bb-remove="' + i + '" aria-label="삭제">✕</button></span></div>' + fields + "</div>";
    }).join("");
    var add = '<select data-bb-add aria-label="블록 추가"><option value="">+ 블록 추가</option>' + Object.keys(TYPES).map(function (t) { return '<option value="' + t + '">' + esc(TYPES[t]) + "</option>"; }).join("") + "</select>";
    var chk = checks(doc.blocks).map(function (c) { return '<span class="st-chip is-' + (c.ok ? "ok" : "fail") + '">' + (c.ok ? "✓ " : "! ") + esc(c.label) + "</span>"; }).join("");
    var imgs = doc.blocks.filter(function (b) { return b.type === "hero" || b.type === "look"; }).length;
    return '<div class="st-head"><span class="st-kicker">블로그 에디터 · ' + item.no + '번 의뢰</span>' +
      '<span class="st-tabs" role="tablist">' + Object.keys(TEMPLATES).map(function (t) { return '<button type="button" class="st-tab' + (doc.template === t ? " is-on" : "") + '" data-bb-template="' + t + '">' + TEMPLATES[t] + "</button>"; }).join("") + "</span>" +
      '<span class="bb-count">' + textLength(doc.blocks).toLocaleString() + "자 · 이미지 " + imgs + "</span></div>" +
      '<div class="st-chips">' + chk + "</div>" +
      '<div class="st-chips bb-jt" data-bb-jtrends>' + jtChips(doc.blocks) + "</div>" +
      '<div class="bb-wrap"><div class="bb-edit">' + rows + '<div class="bb-add">' + add + "</div></div>" +
      '<div class="bb-preview"><div class="bb-preview-head">미리보기 · 티스토리 HTML 모드에 붙여 넣으면 이 모양 그대로 나옵니다</div><div class="bb-preview-body" data-bb-preview>' + toHtml(doc.blocks) + "</div></div></div>" +
      '<div class="st-actions"><span class="bb-saved" data-bb-saved>' + esc(savedLabel(item, doc)) + "</span>" +
      '<button type="button" class="pb-btn" data-bb-reset>템플릿으로 다시 채우기</button>' +
      '<button type="button" class="pb-btn" data-bb-download>HTML 내려받기</button>' +
      '<button type="button" class="pb-btn" data-bb-copy>HTML 복사</button>' +
      '<button type="button" class="pb-btn" data-bb-links>쿠팡 링크 대기열 등록</button>' +
      '<button type="button" class="pb-btn" data-bb-seo>SEO 패키지 불러오기</button>' +
      '<button type="button" class="pb-btn" data-bb-send="naver_blog"' + (queueReady(doc.blocks) ? "" : " disabled") + ">네이버로 보내기</button>" +
      '<button type="button" class="pb-btn" data-bb-send="tistory"' + (queueReady(doc.blocks) ? "" : " disabled") + ">티스토리로 보내기</button>" +
      '<button type="button" class="pb-btn is-primary" data-bb-save>저장</button></div>';
  }

  function paint() {
    if (!host || !host.isConnected || !current) return;
    host.innerHTML = editorHtml(current, load(current));
  }
  function refreshPreview() {
    if (!host) return;
    var doc = load(current);
    var pv = host.querySelector("[data-bb-preview]");
    if (pv) pv.innerHTML = toHtml(doc.blocks);
    var count = host.querySelector(".bb-count");
    if (count) count.textContent = textLength(doc.blocks).toLocaleString() + "자 · 이미지 " + doc.blocks.filter(function (b) { return b.type === "hero" || b.type === "look"; }).length;
    var chips = host.querySelector(".st-chips");
    if (chips) chips.innerHTML = checks(doc.blocks).map(function (c) { return '<span class="st-chip is-' + (c.ok ? "ok" : "fail") + '">' + (c.ok ? "✓ " : "! ") + esc(c.label) + "</span>"; }).join("");
    var jt = host.querySelector("[data-bb-jtrends]");
    if (jt) jt.innerHTML = jtChips(doc.blocks);
    var ready = queueReady(doc.blocks);
    Array.prototype.forEach.call(host.querySelectorAll("[data-bb-send]"), function (btn) { btn.disabled = !ready; });
  }
  function jtChips(blocks) {
    return '<span class="st-kicker">JTRENDS 규격</span>' + jtrends(blocks).map(function (c) {
      return '<span class="st-chip is-' + (c.ok ? "ok" : c.gate ? "fail" : "warn") + '">' + (c.ok ? "✓ " : "! ") + esc(c.label) + "</span>";
    }).join("");
  }
  function linkBadge(item, b) {
    if (b.type !== "cta" || !slotOf(b)) return "";
    var it = (m(item).links || {})[slotOf(b)];
    var st = it ? it.status : "";
    var label = st === "done" ? "쿠팡 링크 완료" : st === "failed" ? "쿠팡 링크 실패" : st === "pending" ? "쿠팡 링크 대기" : "LINK_" + slotOf(b);
    return ' <span class="bb-link is-' + (st || "none") + '" data-bb-link-badge="' + slotOf(b) + '">' + esc(label) + "</span>";
  }
  function say(msg, err) { if (bridge && typeof bridge.say === "function") bridge.say(msg, err); }

  function mount(el, item, nextBridge) {
    bridge = nextBridge || bridge;
    if (host === el && current && item && current.id === item.id) { current = item; return; }
    host = el; current = item;
    if (!el || !item) return;
    load(item);
    pull(item);
    loadLinks(item);
    paint();
  }

  function onInput(event) {
    var node = event.target;
    if (!host || !host.contains(node) || !node.dataset || node.dataset.bbField == null) return;
    var doc = load(current);
    var b = doc.blocks[Number(node.dataset.bbIndex)];
    if (!b) return;
    if (node.type === "checkbox") b[node.dataset.bbField] = Boolean(node.checked);
    else b[node.dataset.bbField] = node.value;
    if (!m(current).dirty) { m(current).dirty = true; showSaved(); }
    refreshPreview();
  }
  function onChange(event) {
    var node = event.target;
    if (!host || !host.contains(node) || !node.matches || !node.matches("[data-bb-add]") || !node.value) return;
    load(current).blocks.push(blankBlock(node.value));
    m(current).dirty = true;
    paint();
  }
  function onClick(event) {
    var node = event.target instanceof Element ? event.target : null;
    if (!node || !host || !host.contains(node) || !current) return;
    var doc = load(current), el;
    if (node.closest("[data-bb-template],[data-bb-move],[data-bb-remove],[data-bb-reset]")) m(current).dirty = true;
    if ((el = node.closest("[data-bb-template]"))) {
      if (doc.template === el.dataset.bbTemplate) return;
      doc.template = el.dataset.bbTemplate;
      doc.blocks = seed(doc.template, { topic: current.title, pkg: packageFor(current) });
      paint(); return;
    }
    if ((el = node.closest("[data-bb-move]"))) {
      var i = Number(el.dataset.bbIndex), j = i + Number(el.dataset.bbMove);
      if (j < 0 || j >= doc.blocks.length) return;
      var t = doc.blocks[i]; doc.blocks[i] = doc.blocks[j]; doc.blocks[j] = t;
      paint(); return;
    }
    if ((el = node.closest("[data-bb-remove]"))) { doc.blocks.splice(Number(el.dataset.bbRemove), 1); paint(); return; }
    if (node.closest("[data-bb-reset]")) { doc.blocks = seed(doc.template, { topic: current.title, pkg: packageFor(current) }); paint(); return; }
    if (node.closest("[data-bb-save]")) { save(current, node.closest("[data-bb-save]")); return; }
    if (node.closest("[data-bb-links]")) { queueLinks(current, node.closest("[data-bb-links]")); return; }
    if (node.closest("[data-bb-seo]")) {
      /* One blog front door: the block editor is primary and the SEO package is
         a helper tab opened from here. */
      try { document.dispatchEvent(new CustomEvent("nexus:studio-tab", { detail: { tab: "seo" } })); } catch (_) {}
      say("SEO 패키지 보조 도구를 열었습니다. 생성한 패키지는 ‘네이버로 보내기’로 발행 대기열에 넣을 수 있습니다.");
      return;
    }
    if ((el = node.closest("[data-bb-send]"))) { sendToQueue(current, el.dataset.bbSend, el); return; }
    if (node.closest("[data-bb-copy]")) {
      var html = toHtml(doc.blocks);
      var done = function () { say("HTML을 복사했습니다. 티스토리 글쓰기에서 HTML 모드로 바꾼 뒤 붙여 넣으세요."); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(html).then(done, function () { say("클립보드 복사가 막혀 있습니다. HTML 내려받기를 이용하세요.", true); });
      return;
    }
    if (node.closest("[data-bb-download]")) {
      var blob = new Blob(['<!doctype html><meta charset="utf-8"><title>' + esc(current.title) + "</title>" + toHtml(doc.blocks)], { type: "text/html" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "blog-" + current.no + ".html";
      document.body.appendChild(a); a.click(); a.remove();
      window.setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
    }
  }

  /* ---------- Coupang link queue (home-PC bot fills link.coupang.com links) ---------- */
  function linksPath() { return "/api/hosted/workspaces/" + encodeURIComponent(ctx().ws) + "/coupang-link-requests"; }
  var linkTimer = 0;
  function applyLinks(item, items) {
    var info = m(item), doc = load(item), changed = false;
    info.links = {};
    (items || []).forEach(function (it) { info.links[it.slot_index] = it; });
    doc.blocks.forEach(function (b) {
      var it = b.type === "cta" && info.links[slotOf(b)];
      if (it && it.status === "done" && /^https:\/\/link\.coupang\.com\//.test(it.short_url || "") && b.url !== it.short_url) { b.url = it.short_url; changed = true; }
    });
    if (changed) persist(item);
    if (current && storeKey(current) === storeKey(item)) paint();
    window.clearTimeout(linkTimer);
    var pending = (items || []).some(function (it) { return it.status === "pending"; });
    if (pending) linkTimer = window.setTimeout(function () { if (current && storeKey(current) === storeKey(item) && host && host.isConnected) loadLinks(item); }, 20000);
  }
  function loadLinks(item) {
    if (!serverReady()) return;
    bridge.api(linksPath() + "?draft_id=" + encodeURIComponent(docKey(item))).then(function (r) { applyLinks(item, r && r.items); }, function () {});
  }
  function queueLinks(item, button) {
    var doc = load(item);
    var items = doc.blocks.filter(function (b) { return b.type === "cta" && slotOf(b) && clean(b.keyword); }).map(function (b) {
      return { slot_index: slotOf(b), keyword: clean(b.keyword).slice(0, 120), product_name: clean(b.product).slice(0, 200) };
    });
    if (!items.length) { say("구매 버튼 블록에 쿠팡 검색어와 링크 번호를 넣어 주세요.", true); return; }
    if (!serverReady() || !canWrite()) { say("로그인한 워크스페이스의 편집자만 쿠팡 링크를 요청할 수 있습니다.", true); return; }
    if (button) button.disabled = true;
    m(item).coupangQueued = true;
    bridge.api(linksPath(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ draft_id: docKey(item), items: items })
    }).then(function (r) {
      applyLinks(item, r && r.items);
      say(items.length + "개 상품 검색어를 쿠팡 링크 대기열에 올렸습니다. 집 PC 봇이 링크를 만들면 자동으로 채워집니다.");
    }, function (e) {
      if (button) button.disabled = false;
      say("쿠팡 링크 대기열 등록 실패: " + ((e && e.message) || ""), true);
    });
  }

  /* Draft metadata sent with the queued post so the approval preview shows the
     real product name (not "제품 1") and defaults the affiliate platform to
     Coupang Partners when Coupang links are queued. */
  function draftMeta(item) {
    var doc = load(item);
    var info = m(item);
    var coupons = [];
    doc.blocks.forEach(function (b) {
      if (b.type !== "cta" || !slotOf(b)) return;
      coupons.push({
        variable: "LINK_" + slotOf(b),
        name: clean(b.product) || clean(item.title) || "상품",
        url: safeUrl(b.url) || "",
        keyword: clean(b.keyword) || "",
        platform: "coupang"
      });
    });
    var aiPerson = hasVirtualPerson(doc.blocks);
    return {
      topic: clean(item.title),
      products: coupons,
      ai_virtual_person: aiPerson,
      ai_virtual_person_notice: aiPerson ? AI_NOTICE : "",
      ai_virtual_person_label: aiPerson ? AI_PERSON_LABEL : "",
      affiliate: coupons.length || info.coupangQueued ? {
        platform: "coupang",
        active: true,
        disclosure: DISCLOSURE,
        links: coupons.reduce(function (acc, c) { acc[c.variable] = { url: c.url, platform: "coupang", label: c.name }; return acc; }, {})
      } : null
    };
  }

  /* ---------- JTRENDS export to the existing blog draft queue ---------- */
  function sendToQueue(item, channel, button) {
    var doc = load(item);
    if (channel !== "naver_blog" && channel !== "tistory") return;
    if (!queueReady(doc.blocks)) { say("JTRENDS 규격(이미지 2장, 최상단 파트너스 고지문, AI 가상인물 고지, {{LINK_N}} CTA)을 먼저 채워 주세요.", true); return; }
    if (!serverReady() || !canWrite()) { say("로그인한 워크스페이스의 편집자만 발행 큐로 보낼 수 있습니다.", true); return; }
    var out = toLines(doc.blocks);
    var label = channel === "tistory" ? "티스토리 발행 대기열" : "네이버 발행 큐";
    var meta = draftMeta(item);
    if (button) button.disabled = true;
    persist(item);
    bridge.api("/api/hosted/workspaces/" + encodeURIComponent(ctx().ws) + "/naver-blog/drafts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        post_id: docKey(item) + ":" + channel, channel: channel, title: String(item.title || "블로그 글").slice(0, 300),
        body_lines: out.lines.slice(0, 2000), images: out.images, tags: [], status: "pending",
        html: toHtml(doc.blocks, { exportMode: true })
      })
    }).then(function () {
      if (button) button.disabled = false;
      var waiting = doc.blocks.some(function (b) { return b.type === "cta" && !safeUrl(b.url); });
      try {
        document.dispatchEvent(new CustomEvent("nexus:blog-draft-queued", { detail: {
          postId: docKey(item) + ":" + channel, channel: channel, item: item,
          title: String(item.title || "블로그 글"), body_lines: out.lines.slice(0, 2000), images: out.images,
          products: meta.products, affiliate: meta.affiliate, topic: meta.topic
        } }));
      } catch (_) {}
      say(item.no + "번 글을 " + label + "에 넣었습니다. 03 검토·승인에서 확인할 수 있습니다." + (waiting ? " 쿠팡 링크가 발급되면 {{LINK_N}} 자리가 자동으로 채워집니다." : ""));
      if (bridge && typeof bridge.loadReviewBlogQueue === "function") { try { bridge.loadReviewBlogQueue(); } catch (_) {} }
    }, function (e) {
      if (button) button.disabled = false;
      say(label + " 전송 실패: " + ((e && e.message) || ""), true);
    });
  }

  function save(item, button) {
    var ok = persist(item), info = m(item);
    info.dirty = false;
    if (!serverReady() || !canWrite()) {
      paint();
      say(ok ? item.no + "번 블로그 글을 이 브라우저에 저장했습니다." + (serverReady() ? " (편집 권한이 없어 서버에는 저장하지 않았습니다.)" : "")
        : "브라우저 저장 공간이 부족해 저장하지 못했습니다.", !ok);
      return;
    }
    if (button) button.disabled = true;
    info.server = "saving";
    showSaved();
    push(item).then(function (done) {
      paint();
      say(done ? item.no + "번 블로그 글을 서버에 저장했습니다. 다른 PC에서도 이어 쓸 수 있습니다."
        : "서버 저장 실패 (" + info.message + "). 이 브라우저에는 저장했습니다.", !done);
    });
  }

  document.addEventListener("input", onInput);
  document.addEventListener("change", onChange);
  document.addEventListener("click", onClick);

  window.NexusBlogBlocks = { mount: mount, toHtml: toHtml, toLines: toLines, seed: seed, checks: checks, jtrends: jtrends, queueReady: queueReady, textLength: textLength, TEMPLATES: TEMPLATES, _draftMeta: draftMeta,
    DISCLOSURE: DISCLOSURE, AI_NOTICE: AI_NOTICE, AI_PERSON_LABEL: AI_PERSON_LABEL, isVirtualPersonBlock: isVirtualPersonBlock, hasVirtualPerson: hasVirtualPerson, orderedForRender: orderedForRender };
})();
