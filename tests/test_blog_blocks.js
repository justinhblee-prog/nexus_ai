/* Run: node tests/test_blog_blocks.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const sandbox = { console, document: { addEventListener() {} }, Element: class {}, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem() {} } };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(readFileSync(fileURLToPath(new URL("../frontend/nexus-blog-blocks.js", import.meta.url)), "utf8"), sandbox);
const bb = sandbox.NexusBlogBlocks;

// Comparison guide: the jtrends order and house styles.
const compare = bb.seed("compare", { topic: "미닉스 음식물 처리기" });
const order = Array.from(compare, (b) => b.type);
assert.deepEqual(order.slice(0, 4), ["hero", "intro", "summary", "price_date"]);
assert.deepEqual(order.slice(-5), ["table", "picks", "caution", "cta", "disclosure"]);
let html = bb.toHtml(compare);
assert.match(html, /💡 3줄 결론 요약/);
assert.match(html, /#fff4ef/);
assert.match(html, /border-left:4.8px solid #f25555/);
assert.match(html, /linear-gradient\(120deg,#ff7a3d 0%,#f25555 50%,#e02d6a 100%\)/);
assert.match(html, /쿠팡 파트너스 활동의 일환/);
assert.match(html, /①/);

// 2026-12-31 필수 규칙: 대가성 문구는 본문 최상단 첫 요소(대표 이미지보다 위), 확정형, #C0392B 19px 볼드.
const DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
const AI_NOTICE = "광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.";
assert.equal(bb.DISCLOSURE, DISCLOSURE);
assert.equal(bb.AI_NOTICE, AI_NOTICE);
assert.equal(bb.AI_PERSON_LABEL, "광고, 가상 인물");
assert.ok(html.indexOf(DISCLOSURE) > 0 && html.indexOf(DISCLOSURE) < html.indexOf("대표 이미지 자리"), "disclosure is the first body element, before the representative image");
assert.ok(html.indexOf("data-coupang-disclosure") < html.indexOf("<figure"), "disclosure precedes the hero figure");
assert.match(html, /color:#C0392B;font-size:19px;font-weight:bold;/);
// 옛 문구·조건부 문구는 렌더링 시 확정형 표준 문구로 바뀐다.
const legacy = bb.toHtml([{ type: "cta", product: "X", url: "https://link.coupang.com/a/x" }, { type: "disclosure", text: "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 수수료를 받을 수 있습니다." }]);
assert.ok(legacy.includes(DISCLOSURE) && !/받을 수 있/.test(legacy), "legacy/conditional Coupang copy is replaced by the definitive sentence");
assert.ok(legacy.indexOf(DISCLOSURE) < legacy.indexOf("최저가 확인하기"), "auto hoisted above the CTA");
// Coupang CTA without a disclosure block still renders the top disclosure in the HTML.
const auto = bb.toHtml([{ type: "intro", text: "본문" }, { type: "cta", product: "X", url: "https://link.coupang.com/a/x" }]);
assert.ok(auto.indexOf(DISCLOSURE) < auto.indexOf("본문"), "renderer auto-inserts the top disclosure when a Coupang CTA exists");

// Lookbook: AI notice, two looks, product reviews and the 5-minute checklist.
const look = bb.seed("lookbook", { topic: "무신사 겨울 패딩" });
const lt = Array.from(look, (b) => b.type);
assert.equal(lt[1], "ai_notice");
assert.equal(lt.filter((t) => t === "look").length, 2);
assert.equal(lt.filter((t) => t === "product").length, 3);
assert.ok(lt.includes("checklist"));

// CTA: only https links become buttons; others say a link is needed. Text is escaped.
html = bb.toHtml([{ type: "cta", product: "<b>X</b>", url: "javascript:alert(1)" }]);
assert.doesNotMatch(html, /href=/);
assert.match(html, /링크 입력 필요/);
assert.match(html, /&lt;b&gt;X&lt;\/b&gt;/);
html = bb.toHtml([{ type: "cta", product: "X", url: "https://link.coupang.com/a/abc" }]);
assert.match(html, /href="https:\/\/link\.coupang\.com\/a\/abc" target="_blank" rel="noopener sponsored"/);
assert.match(html, /👉 X 쿠팡 최저가 확인하기/);

// Images: only https sources are used.
html = bb.toHtml([{ type: "hero", src: "http://x/a.png", caption: "c" }]);
assert.doesNotMatch(html, /<img/);

// Table: columns with | and rows per line.
html = bb.toHtml([{ type: "table", columns: "제품|가격", rows: "A | 1만원\nB | 2만원" }]);
assert.equal((html.match(/<tr>/g) || []).length, 3);
assert.equal((html.match(/<th /g) || []).length, 2);
assert.equal((bb.toHtml(compare).match(/<th /g) || []).length, 4);

// Release checks.
const names = (list) => Object.fromEntries(Array.from(bb.checks(list), (c) => [c.label, c.ok]));
let c = names(compare);
assert.equal(c["3줄 결론 요약"], true);
assert.equal(c["파트너스 고지"], true);
assert.equal(c["구매 링크 https"], false, "seeded CTA has no link yet");
c = names([{ type: "cta", url: "https://a.b/c" }]);
assert.equal(c["파트너스 고지"], false);
assert.equal(c["가격 기준일"], false);
c = names([{ type: "look", src: "" }]);
assert.equal(c["AI 이미지 고지"], false);
c = names([{ type: "look", src: "https://img.example/a.png" }, { type: "ai_notice" }]);
assert.equal(c["AI 이미지 고지"], true, "AI notice satisfies the virtual person check");
c = names([{ type: "look", src: "https://img.example/a.png" }, { type: "ai_notice", text: "이 글의 일부 이미지는 AI로 만든 연출·시착 이미지입니다." }]);
assert.equal(c["AI 이미지 고지"], true);
const oldNoticeHtml = bb.toHtml([{ type: "ai_notice", text: "이 글의 일부 이미지는 AI로 만든 연출·시착 이미지입니다." }]);
assert.ok(oldNoticeHtml.includes(AI_NOTICE), "legacy AI notice is prefixed with the required sentence");
assert.ok(bb.textLength(compare) > 200);

// Server drafts: a newer server copy replaces the local seed; save writes blocks with PUT.
{
  const calls = [];
  const serverDoc = { doc_key: "b:7", template: "lookbook", updated_at: "2099-01-01T00:00:00Z", blocks: [{ type: "intro", text: "서버 초안" }] };
  const bridge = {
    state: () => ({ active: { workspace_id: "wsp_1", member_role: "editor" } }),
    api: (path, opts) => {
      calls.push([path, opts]);
      if (path.includes("/coupang-link-requests")) return Promise.resolve({ items: [] });
      return Promise.resolve(opts && opts.method === "PUT" ? { doc: { updated_at: "2099-01-02T00:00:00Z" } } : { doc: serverDoc });
    },
    say: () => {}
  };
  const host = { isConnected: true, innerHTML: "", querySelector: () => null, contains: () => true };
  bb.mount(host, { id: "b:7", blogId: "b:7", no: 7, title: "테스트 비교" }, bridge);
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(calls[0][0], "/api/hosted/workspaces/wsp_1/blog-editor/docs/b%3A7");
  assert.match(host.innerHTML, /서버 초안/);
  assert.match(host.innerHTML, /AI 시착 룩북형/);
}

// JTRENDS spec: images (2+ https), 2,000~2,800 chars advisory, disclosure, {{LINK_N}} CTA gate the queue.
{
  const long = "가".repeat(2300);
  const post = [
    { type: "hero", src: "https://img.example/a.png", alt: "a" },
    { type: "intro", text: long },
    { type: "look", src: "https://img.example/b.png", title: "Look 1" },
    { type: "cta", product: "미닉스", slot: "2", keyword: "미닉스 음식물 처리기" },
    { type: "disclosure" },
    { type: "ai_notice" }
  ];
  const jt = Object.fromEntries(Array.from(bb.jtrends(post), (c) => [c.key, c.ok]));
  assert.deepEqual(jt, { images: true, length: true, disclosure: true, ai_person: true, cta: true });
  assert.equal(bb.queueReady(post), true);
  assert.equal(bb.queueReady(post.filter((b) => b.type !== "look")), false, "one image is not enough");
  assert.equal(bb.queueReady(post.filter((b) => b.type !== "disclosure")), false);
  assert.equal(bb.queueReady(post.filter((b) => b.type !== "ai_notice")), false, "AI virtual person image needs the top AI notice");
  assert.equal(bb.queueReady([...post.slice(0, 3), { type: "cta", product: "x" }, post[4], post[5]]), false, "CTA needs a link or slot");
  assert.equal(bb.queueReady(post.map((b) => (b.type === "intro" ? { ...b, text: "짧음" } : b))), true, "length is advisory");
  // Export keeps {{LINK_2}} for the bot; preview still asks for a link.
  assert.match(bb.toHtml(post, { exportMode: true }), /href="\{\{LINK_2\}\}" target="_blank" rel="noopener sponsored"/);
  assert.match(bb.toHtml(post), /링크 입력 필요/);
  const out = bb.toLines(post);
  assert.deepEqual(Array.from(out.images, (i) => i.placeholder), ["img_1", "img_2"]);
  assert.ok(out.lines.includes("{{image:img_1}}"));
  assert.ok(out.lines.some((l) => l.endsWith(": {{LINK_2}}")));
  assert.ok(out.lines.some((l) => /쿠팡 파트너스 활동의 일환/.test(l)));
  // Top order in both HTML and Naver plain lines: disclosure, AI notice, then images/body.
  const postHtml = bb.toHtml(post);
  assert.ok(postHtml.indexOf(DISCLOSURE) < postHtml.indexOf(AI_NOTICE) && postHtml.indexOf(AI_NOTICE) < postHtml.indexOf("<img"), "top notices precede the first image");
  assert.equal(out.lines[0], DISCLOSURE, "Naver body lines start with the disclosure");
  assert.equal(out.lines[1], AI_NOTICE, "AI notice follows right after the disclosure");
  assert.ok(out.lines.indexOf(DISCLOSURE) < out.lines.indexOf("{{image:img_1}}"));
  // The look image is an AI virtual person: badge in HTML and label on the Naver image entry.
  assert.match(postHtml, /data-ai-virtual-person-label[^>]*>광고, 가상 인물<\/span><img src="https:\/\/img\.example\/b\.png"/);
  assert.equal(out.images[1].label, "광고, 가상 인물");
  assert.equal(out.images[1].ai_virtual_person, true);
  assert.ok(out.images[1].alt.startsWith("광고, 가상 인물 · "));
  assert.equal(out.images[0].ai_virtual_person, false);

  // Lookbook template: hero + looks are virtual person images, AI notice above them.
  const lookbook = bb.seed("lookbook", { topic: "겨울 패딩" });
  assert.equal(bb.hasVirtualPerson(lookbook), true);
  assert.ok(lookbook.filter((b) => b.type === "hero" || b.type === "look").every((b) => b.virtual_person === true));
  const lookbookHtml = bb.toHtml(lookbook);
  assert.ok(lookbookHtml.indexOf(DISCLOSURE) < lookbookHtml.indexOf(AI_NOTICE) && lookbookHtml.indexOf(AI_NOTICE) < lookbookHtml.indexOf("<figure"));
}

// Seeded CTAs carry LINK_1 and a search keyword for the Coupang bot.
{
  const cta = Array.from(bb.seed("compare", { topic: "무선 청소기" })).find((b) => b.type === "cta");
  assert.equal(cta.slot, "1");
  assert.equal(cta.keyword, "무선 청소기");
}

// 2026-12-21 regression: after “네이버 발행 큐로 보내기” the board merges the queued
// draft as item.blogId ("t:<uuid>:naver_blog"). The editor must keep reading the same
// topic document (local key + server doc path) instead of loading a blank seed.
{
  const store = new Map();
  const calls = [];
  const serverDoc = { doc_key: "t:abc", template: "compare", updated_at: "2099-01-01T00:00:00Z", blocks: [{ type: "intro", text: "작성한 본문 유지" }] };
  const bridge = {
    state: () => ({ active: { workspace_id: "wsp_1", member_role: "editor" } }),
    api: (path) => {
      calls.push(path);
      if (path.includes("/coupang-link-requests")) return Promise.resolve({ items: [] });
      return Promise.resolve({ doc: serverDoc });
    },
    say: () => {}
  };
  const ns = { console, document: { addEventListener() {} }, Element: class {}, setTimeout, clearTimeout,
    localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) } };
  ns.window = ns;
  vm.createContext(ns);
  vm.runInContext(readFileSync(fileURLToPath(new URL("../frontend/nexus-blog-blocks.js", import.meta.url)), "utf8"), ns);
  const editor = ns.NexusBlogBlocks;
  const host = () => ({ isConnected: true, innerHTML: "", querySelector: () => null, contains: () => true });
  const first = host();
  editor.mount(first, { id: "t:abc", no: 15, title: "AI안경" }, bridge);
  await new Promise((r) => setTimeout(r, 0));
  const merged = host();
  editor.mount(merged, { id: "t:abc", blogId: "t:abc:naver_blog", no: 15, title: "AI안경" }, bridge);
  await new Promise((r) => setTimeout(r, 0));
  const docCalls = calls.filter((p) => p.includes("/blog-editor/docs/"));
  assert.ok(docCalls.length >= 1);
  for (const path of docCalls) assert.equal(path, "/api/hosted/workspaces/wsp_1/blog-editor/docs/t%3Aabc", "blogId suffix must not change the server doc path");
  assert.equal(calls.filter((p) => p.includes(":naver_blog")).length, 0);
  // the Coupang link queue also uses the canonical draft id after the merge
  assert.ok(calls.some((p) => p.includes("coupang-link-requests?draft_id=t%3Aabc")));
  assert.match(merged.innerHTML, /작성한 본문 유지/);
  assert.ok(store.has("nexus-blog-blocks:t:abc"));
  assert.equal(store.has("nexus-blog-blocks:t:abc:naver_blog"), false);
}

// A document saved under the old blogId/id key is migrated to the canonical topic key.
{
  const store = new Map([["nexus-blog-blocks:t:legacy:naver_blog", JSON.stringify({ template: "compare", blocks: [{ type: "intro", text: "이전 키 본문" }], saved_at: "2026-12-21T00:00:00Z" })]]);
  const bridge = {
    state: () => ({ active: { workspace_id: "wsp_1", member_role: "editor" } }),
    api: (path) => Promise.resolve(path.includes("/coupang-link-requests") ? { items: [] } : { doc: null }),
    say: () => {}
  };
  const ns = { console, document: { addEventListener() {} }, Element: class {}, setTimeout, clearTimeout,
    localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) } };
  ns.window = ns;
  vm.createContext(ns);
  vm.runInContext(readFileSync(fileURLToPath(new URL("../frontend/nexus-blog-blocks.js", import.meta.url)), "utf8"), ns);
  const host = { isConnected: true, innerHTML: "", querySelector: () => null, contains: () => true };
  ns.NexusBlogBlocks.mount(host, { id: "b:t:legacy:naver_blog", blogId: "t:legacy:naver_blog", no: 3, title: "이전 키 글" }, bridge);
  await new Promise((r) => setTimeout(r, 0));
  assert.match(host.innerHTML, /이전 키 본문/);
  assert.match(store.get("nexus-blog-blocks:t:legacy"), /이전 키 본문/);
}
console.log("blog blocks tests passed");
