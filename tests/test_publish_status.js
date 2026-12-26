/* Run: node tests/test_publish_status.js */
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
globalThis.NEXUS_NAVER_BLOG = {
  toMarkdown(pkg) { return "# " + (pkg.titles?.[0]?.text || pkg.topic || ""); }
};
const lib = require("../frontend/publish-status.js");

assert.equal(typeof lib.renderMarkup, "function");
assert.equal(lib.statusLabel("draft_saved"), "임시저장");
assert.equal(lib.statusLabel("published"), "발행");
assert.equal(lib.statusLabel("failed"), "실패");
assert.equal(lib.channelLabel("naver_blog"), "네이버 블로그");
assert.equal(lib.channelLabel("tistory"), "티스토리");
assert.equal(lib.safeEditorUrl("javascript:alert(1)"), "");
assert.equal(lib.safeEditorUrl("https://blog.naver.com/PostWriteForm.naver?logNo=1"), "https://blog.naver.com/PostWriteForm.naver?logNo=1");

const reports = [
  { post_id: "p1", channel: "naver_blog", status: "draft_saved", title: "경량패딩 <추천>", editor_url: "https://blog.naver.com/PostWriteForm.naver?logNo=1", saved_at: "2026-12-18T00:30:00+00:00", error: "" },
  { post_id: "p2", channel: "tistory", status: "published", title: "가습기 비교", editor_url: "https://example.tistory.com/1", saved_at: "2026-12-18T01:30:00+00:00", error: "" },
  { post_id: "p3", channel: "naver_blog", status: "failed", title: "비니", editor_url: "", saved_at: "2026-12-18T02:30:00+00:00", error: "SmartEditor timeout" }
];
const totals = lib.summarize(reports);
assert.equal(totals.summary.draft_saved, 1);
assert.equal(totals.summary.published, 1);
assert.equal(totals.summary.failed, 1);
assert.equal(totals.by_channel.naver_blog.draft_saved, 1);
assert.equal(totals.by_channel.tistory.published, 1);
// Server totals (all records) win over counting the capped list.
const serverTotals = lib.summarize(Array.from({ length: 78 }, () => ({ channel: "tistory", status: "published" })));
assert.match(lib.renderMarkup([{ channel: "tistory", status: "published" }], serverTotals), /전체 <b>78<\/b>/);

const markup = lib.renderMarkup(reports);
assert.ok(markup.includes("data-publish-report-item"));
assert.ok(markup.includes("data-publish-report-summary"));
assert.ok(markup.includes("임시저장"));
assert.ok(markup.includes("에디터 열기"));
assert.ok(markup.includes("경량패딩 &lt;추천&gt;"), "report title must be escaped");
assert.ok(!markup.includes("<추천>"));
assert.ok(markup.includes('href="https://blog.naver.com/PostWriteForm.naver?logNo=1"'));
assert.ok(lib.renderMarkup([]).includes("data-publish-report-empty"));

const payload = lib.buildDraftPayload({
  topic: "경량패딩 추천",
  titles: [{ text: "올겨울 경량패딩 추천 3선" }],
  sections: [{ heading: "추천 기준", paragraphs: ["가볍고 따뜻한 제품을 골랐습니다.", "가격대도 비교했습니다."] }],
  hashtags: ["#경량패딩", "#패션"],
  image_plan: [
    { src: "https://cdn.example.test/a.jpg", alt: "대표 이미지", caption: "대표" },
    { src: "asset-uuid-not-url", alt: "자산 id" }
  ]
}, { post_id: "nexus-test-001" });
assert.equal(payload.post_id, "nexus-test-001");
assert.equal(payload.channel, "naver_blog");
assert.equal(payload.status, "pending");
assert.equal(payload.title, "올겨울 경량패딩 추천 3선");
assert.ok(payload.body_lines.includes("## 추천 기준"));
assert.ok(payload.body_lines.includes("가볍고 따뜻한 제품을 골랐습니다."));
assert.deepEqual(payload.tags, ["경량패딩", "패션"]);
assert.equal(payload.images.length, 1, "only http(s) image URLs belong in the watcher manifest");
assert.equal(payload.images[0].placeholder, "img1");
assert.equal(payload.markdown, "# 올겨울 경량패딩 추천 3선");

const autoId = lib.buildDraftPayload({ topic: "AI안경", titles: [{ text: "AI안경" }], sections: [], hashtags: [], image_plan: [] });
assert.ok(autoId.post_id.startsWith("nexus-ai안경-"));
assert.equal(autoId.images.length, 0);
assert.equal(autoId.title, "AI안경");

console.log("NEXUS_PUBLISH_STATUS: all checks passed");
