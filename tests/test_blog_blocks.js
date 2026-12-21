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
    { type: "disclosure" }
  ];
  const jt = Object.fromEntries(Array.from(bb.jtrends(post), (c) => [c.key, c.ok]));
  assert.deepEqual(jt, { images: true, length: true, disclosure: true, cta: true });
  assert.equal(bb.queueReady(post), true);
  assert.equal(bb.queueReady(post.filter((b) => b.type !== "look")), false, "one image is not enough");
  assert.equal(bb.queueReady(post.filter((b) => b.type !== "disclosure")), false);
  assert.equal(bb.queueReady([...post.slice(0, 3), { type: "cta", product: "x" }, post[4]]), false, "CTA needs a link or slot");
  assert.equal(bb.queueReady(post.map((b) => (b.type === "intro" ? { ...b, text: "짧음" } : b))), true, "length is advisory");
  // Export keeps {{LINK_2}} for the bot; preview still asks for a link.
  assert.match(bb.toHtml(post, { exportMode: true }), /href="\{\{LINK_2\}\}" target="_blank" rel="noopener sponsored"/);
  assert.match(bb.toHtml(post), /링크 입력 필요/);
  const out = bb.toLines(post);
  assert.deepEqual(Array.from(out.images, (i) => i.placeholder), ["img_1", "img_2"]);
  assert.ok(out.lines.includes("{{image:img_1}}"));
  assert.ok(out.lines.some((l) => l.endsWith(": {{LINK_2}}")));
  assert.ok(out.lines.some((l) => /쿠팡 파트너스 활동의 일환/.test(l)));
}

// Seeded CTAs carry LINK_1 and a search keyword for the Coupang bot.
{
  const cta = Array.from(bb.seed("compare", { topic: "무선 청소기" })).find((b) => b.type === "cta");
  assert.equal(cta.slot, "1");
  assert.equal(cta.keyword, "무선 청소기");
}
console.log("blog blocks tests passed");
