/* Run: node tests/test_blog_blocks.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const sandbox = { console, document: { addEventListener() {} }, Element: class {}, setTimeout, localStorage: { getItem: () => null, setItem() {} } };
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
console.log("blog blocks tests passed");
