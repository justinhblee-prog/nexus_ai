/* Unit checks for the approval preview renderer (no browser needed).
   Run: node tests/test_approval_preview.js */
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const lib = require("../frontend/approval-preview.js");

assert.equal(typeof lib.renderBlogPreview, "function");
assert.equal(typeof lib.renderVideoPreview, "function");
assert.equal(typeof lib.flowBridgeHtml, "function");
assert.equal(lib.channelLabel("naver_blog"), "네이버 블로그");
assert.equal(lib.channelLabel("tistory"), "티스토리");
assert.equal(lib.platformLabel("youtube"), "YouTube Shorts");
assert.equal(lib.safeUrl("javascript:alert(1)"), "");
assert.equal(lib.safeUrl("https://link.coupang.com/a/abc"), "https://link.coupang.com/a/abc");
assert.equal(lib.isPendingBlogStatus("pending"), true);
assert.equal(lib.isPendingBlogStatus("published"), false);
assert.equal(lib.isAwaitingApprovalBlogStatus("pending"), true);
assert.equal(lib.isAwaitingApprovalBlogStatus("approved_local"), true);
assert.equal(lib.isAwaitingApprovalBlogStatus("approved"), false);
assert.equal(lib.isAwaitingApprovalBlogStatus("cancelled"), false);

/* ---- Blog preview: title, formatted body (heading/table/list/quote), images,
        coupang affiliate link + disclosure, tags ---- */
const markdown = [
  "# 경량패딩 핵심 정리",
  "",
  "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
  "",
  "> 왜 지금 찾는지 한 줄 요약",
  "",
  "## 추천 기준",
  "",
  "가볍고 보온성이 좋은 제품을 먼저 봅니다.",
  "",
  "| 구분 | 기준 | 메모 |",
  "| --- | --- | --- |",
  "| 무게 | 500g 이하 | 경량 |",
  "| 보온 | 다운 80% | 한파용 |",
  "",
  "- 가성비 제품",
  "- 브랜드 비교",
  "",
  "![경량패딩 비교 이미지](https://cdn.example.com/padding.jpg)",
  "",
  "---",
  "",
  "제휴 링크: https://link.coupang.com/a/xyz123",
  "",
  "#경량패딩 #패션 #겨울"
].join("\n");
const blog = lib.renderBlogPreview({
  post_id: "nexus-padding-1",
  channel: "naver_blog",
  title: "경량패딩 핵심 정리",
  markdown,
  images: [{ url: "https://cdn.example.com/padding.jpg", alt: "경량패딩 비교 이미지", caption: "비교 표" }],
  tags: ["#경량패딩", "패션", "겨울"],
  affiliate: { platform: "coupang", label: "쿠팡 파트너스", url: "https://link.coupang.com/a/xyz123", disclosure: "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.", active: true },
  status: "pending"
});
assert.match(blog, /data-ap-blog-preview/);
assert.match(blog, /data-ap-blog-title>경량패딩 핵심 정리</);
assert.match(blog, /data-ap-blog-channel="네이버 블로그"/);
assert.match(blog, /<h3 class="ap-md-heading">추천 기준<\/h3>/, "## heading renders as a body subheading");
assert.match(blog, /data-ap-md-table><table class="ap-md-table">/, "markdown table renders as a table");
assert.match(blog, /<th>구분<\/th><th>기준<\/th><th>메모<\/th>/);
assert.match(blog, /<td>무게<\/td><td>500g 이하<\/td><td>경량<\/td>/);
assert.match(blog, /<ul class="ap-md-list"><li>가성비 제품<\/li><li>브랜드 비교<\/li><\/ul>/, "list items render as a list");
assert.match(blog, /<blockquote class="ap-md-quote">왜 지금 찾는지 한 줄 요약<\/blockquote>/);
assert.match(blog, /<figure class="ap-md-figure" data-ap-md-image><img src="https:\/\/cdn\.example\.com\/padding\.jpg" alt="경량패딩 비교 이미지"/);
assert.match(blog, /data-ap-blog-image><img src="https:\/\/cdn\.example\.com\/padding\.jpg"/, "attached image gallery renders");
assert.match(blog, /data-ap-affiliate data-ap-affiliate-active="true"/);
assert.match(blog, /class="ap-affiliate-link" href="https:\/\/link\.coupang\.com\/a\/xyz123" target="_blank" rel="sponsored nofollow noopener noreferrer"/);
assert.match(blog, /data-ap-affiliate-disclosure data-placement="top"/);
assert.match(blog, /data-ap-affiliate-disclosure data-placement="bottom"/);
assert.match(blog, /data-ap-blog-tags><span class="ap-hashtag">#경량패딩<\/span><span class="ap-hashtag">#패션<\/span><span class="ap-hashtag">#겨울<\/span><\/div>/, "tags render without a duplicated #");

/* A Tistory draft with body_lines only and an unsafe URL is rendered safely. */
const tistory = lib.renderBlogPreview({
  post_id: "t-1",
  channel: "tistory",
  title: "가습기 <script>alert(1)</script>",
  body_lines: ["## 소제목", "본문 문단", "- 항목 하나"],
  images: [{ url: "javascript:alert(1)", alt: "bad" }, { url: "https://cdn.example.com/humid.png", alt: "가습기" }],
  tags: ["가습기"],
  status: "pending"
});
assert.match(tistory, /data-ap-blog-channel="티스토리"/);
assert.ok(!tistory.includes("<script>"), "title HTML is escaped");
assert.match(tistory, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
assert.ok(!tistory.includes("javascript:alert(1)\""), "unsafe image URL is dropped");
assert.match(tistory, /<h3 class="ap-md-heading">소제목<\/h3>/);
assert.match(tistory, /<li>항목 하나<\/li>/);
assert.match(tistory, /data-ap-affiliate-empty>제휴·쿠팡 링크 없음/);

/* Affiliate link detected from markdown when no structured affiliate object is passed. */
const detected = lib.renderBlogPreview({
  channel: "naver_blog", title: "감지", markdown: "본문\n\n제휴 링크: https://link.coupang.com/a/detect\n\n이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
});
assert.match(detected, /href="https:\/\/link\.coupang\.com\/a\/detect"/);
assert.match(detected, /ap-affiliate-disclosure/);

/* 2026-12-31: Coupang top disclosure style, AI virtual person notice + image label. */
const aiPreview = lib.renderBlogPreview({
  channel: "naver_blog", title: "패딩 시착",
  body_lines: [lib.COUPANG_DISCLOSURE, lib.AI_VIRTUAL_PERSON_NOTICE, "본문"],
  images: [{ url: "https://cdn.example.com/model.png", alt: "AI 시착 모델", ai_virtual_person: true, label: "광고, 가상 인물" }],
  affiliate: { platform: "coupang" }
});
assert.match(aiPreview, /data-ap-affiliate-disclosure data-placement="top" style="color:#C0392B;font-size:19px;font-weight:bold;/);
assert.match(aiPreview, /data-ap-ai-virtual-person-notice[^>]*>광고, 인공지능\(AI\)을 기반으로 생성된 가상인물이 포함된 게시물입니다\.</);
assert.ok(aiPreview.indexOf("data-ap-affiliate-disclosure") < aiPreview.indexOf("data-ap-ai-virtual-person-notice") && aiPreview.indexOf("data-ap-ai-virtual-person-notice") < aiPreview.indexOf("data-ap-blog-body"), "top disclosure then AI notice before the body");
assert.match(aiPreview, /data-ap-ai-virtual-person-label[^>]*>광고, 가상 인물<\/span><img/);
const legacyPreview = lib.renderBlogPreview({ channel: "naver_blog", title: "옛 문구", markdown: "본문", affiliate: { platform: "coupang", disclosure: "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.", active: true } });
assert.ok(legacyPreview.includes(lib.COUPANG_DISCLOSURE) && !legacyPreview.includes("이 포스팅은"), "legacy Coupang copy is normalized to the required sentence");
assert.equal(lib.COUPANG_DISCLOSURE, "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.");

/* ---- Video preview: target channel, scenes, captions, voice script,
        per-platform title/description/hashtags ---- */
const video = lib.renderVideoPreview({
  job: {
    job_id: "job-1",
    topic: "경량패딩",
    title: "경량패딩 3초 만에 비교 끝내기",
    script: "[후킹 · 0~2초]\n화면: 경량패딩 클로즈업\n자막: 지금 이게 난리 났어요\n\n[장면 1 · 3~9초]\n화면: 비교 컷\n자막: 세 가지 기준으로 봅니다",
    stage: "review_pending",
    privacy_status: "private"
  },
  channel: { channel_id: "ch-1", platform: "youtube", display_name: "JTRENDS" },
  variants: [
    {
      variant_id: "v-1", platform_id: "youtube", locale: "ko", status: "review_pending",
      metadata: { width: 1080, height: 1920, content: { title: "경량패딩 3초 비교", description: "이번 겨울 경량패딩 고르는 기준", hashtags: ["#경량패딩", "#쇼츠"] } },
      signed_url: "https://storage.example.com/signed-video.mp4"
    },
    {
      variant_id: "v-2", platform_id: "tiktok", locale: "ko", status: "review_pending",
      metadata: { width: 1080, height: 1920, content: { title: "경량패딩 틱톡", description: "틱톡용 설명", hashtags: ["#패션"] } }
    }
  ],
  project: { tracks: [{ id: "cap-1", kind: "caption", language: "ko", cues: [{ start_ms: 0, end_ms: 2000, text: "지금 이게 난리 났어요" }, { start_ms: 3000, end_ms: 9000, text: "세 가지 기준으로 봅니다" }] }] }
});
assert.match(video, /data-ap-video-preview/);
assert.match(video, /data-ap-video-target><span>대상 채널<\/span><b>YouTube · JTRENDS · 비공개 업로드<\/b>/, "destination channel + private upload is explicit");
assert.match(video, /data-ap-video-title>경량패딩 3초 만에 비교 끝내기</);
assert.match(video, /<video class="preview ap-video-player" controls playsinline preload="metadata" src="https:\/\/storage\.example\.com\/signed-video\.mp4"/);
assert.match(video, /data-ap-video-scene><span class="ap-scene-index">01<\/span><div><b>후킹 · 0~2초<\/b><p>화면: 경량패딩 클로즈업<\/p><p>자막: 지금 이게 난리 났어요<\/p>/, "scene script is parsed");
assert.match(video, /data-ap-video-scene><span class="ap-scene-index">02<\/span><div><b>장면 1 · 3~9초<\/b>/);
assert.match(video, /data-ap-video-script>\[후킹 · 0~2초\]/, "voice/script full text renders");
assert.match(video, /data-ap-caption-cue><time>00:00 → 00:02<\/time><span>지금 이게 난리 났어요<\/span>/, "caption cues render with timing");
assert.match(video, /data-ap-caption-cue><time>00:03 → 00:09<\/time><span>세 가지 기준으로 봅니다<\/span>/);
assert.match(video, /data-ap-video-variant data-platform="youtube"/);
assert.match(video, /data-ap-variant-title>경량패딩 3초 비교</);
assert.match(video, /data-ap-variant-description>이번 겨울 경량패딩 고르는 기준</);
assert.match(video, /data-ap-variant-hashtags><span class="ap-hashtag">#경량패딩<\/span><span class="ap-hashtag">#쇼츠<\/span>/);
assert.match(video, /data-ap-video-variant data-platform="tiktok"/);
assert.match(video, /data-ap-video-stage>최종 승인 대기</);
const noVideo = lib.renderVideoPreview({ job: { topic: "가습기", title: "가습기", script: "한 줄 대본", stage: "review_pending" }, variants: [] });
assert.match(noVideo, /data-ap-video-player-missing/);
assert.match(noVideo, /대상 채널 미지정 · 비공개 업로드/);
assert.match(noVideo, /data-ap-video-scene><span class="ap-scene-index">01<\/span><div><b>도입<\/b>/);

/* ---- Flow bridge: five workflow steps (발견→제작→검토·승인→게시→성과) ---- */
const bridge = lib.flowBridgeHtml({ stage: "studio", view: "studio", topic: "경량패딩", title: "경량패딩 정리", reviewCount: 2 });
assert.match(bridge, /data-flow-step="dashboard" data-flow-goto="dashboard"/);
assert.match(bridge, /data-flow-step="studio" data-flow-goto="studio" aria-current="step"/);
assert.match(bridge, /data-flow-step="review" data-flow-goto="review"/);
assert.match(bridge, /data-flow-context>트렌드 “경량패딩” · 작업 “경량패딩 정리”</);
const noWorkTitleBridge = lib.flowBridgeHtml({ stage: "studio", view: "studio", topic: "경량패딩" });
assert.match(noWorkTitleBridge, /data-flow-context>트렌드 “경량패딩”</);
assert.doesNotMatch(noWorkTitleBridge, /작업 “|작성물/);
assert.match(bridge, /data-flow-action="review" data-flow-goto="review">검토·승인에서 확인 →</);
assert.match(bridge, /data-flow-step="publishing" data-flow-goto="publishing"/);
assert.match(bridge, /data-flow-step="analytics" data-flow-goto="analytics"/);
assert.match(bridge, /data-flow-step-count>2</);
assert.equal((bridge.match(/data-flow-step="/g) || []).length, 5);
const publishBridge = lib.flowBridgeHtml({ stage: "submitted", view: "publishing" });
assert.match(publishBridge, /data-flow-step="publishing" data-flow-goto="publishing" aria-current="step"/);
assert.match(publishBridge, /data-flow-action="analytics" data-flow-goto="analytics">05 성과 확인 →</);
const analyticsBridge = lib.flowBridgeHtml({ view: "analytics" });
assert.match(analyticsBridge, /data-flow-step="analytics" data-flow-goto="analytics" aria-current="step"/);
assert.match(analyticsBridge, /data-flow-action="dashboard" data-flow-goto="dashboard">다음 트렌드 발견 →</);
assert.doesNotMatch(analyticsBridge, /flow-bridge-inner" hidden/);
const discoveryBridge = lib.flowBridgeHtml({ view: "discovery" });
assert.match(discoveryBridge, /data-flow-step="dashboard" data-flow-goto="dashboard" aria-current="step"/);
assert.doesNotMatch(discoveryBridge, /data-flow-action=/);
const reviewBridge = lib.flowBridgeHtml({ stage: "submitted", view: "review", topic: "경량패딩", reviewCount: 3 });
assert.match(reviewBridge, /data-flow-step="review" data-flow-goto="review" aria-current="step"/);
assert.match(reviewBridge, /data-flow-review-count>승인 대기 3건</);
assert.match(reviewBridge, /data-flow-action="studio" data-flow-goto="studio">스튜디오로 돌아가기</);
const submittedBridge = lib.flowBridgeHtml({ stage: "submitted", view: "studio", topic: "경량패딩", title: "경량패딩 정리", reviewCount: 1 });
assert.match(submittedBridge, /data-flow-step="review" data-flow-goto="review" aria-current="step"/);
assert.match(submittedBridge, /data-flow-action="review" data-flow-goto="review">승인 화면에서 미리보기 →</);
// The map screen is always step 01, even after a trend was already handed to the studio.
const mapAfterHandoff = lib.flowBridgeHtml({ stage: "studio", view: "dashboard", topic: "경량패딩", title: "경량패딩 정리" });
assert.match(mapAfterHandoff, /data-flow-current="dashboard"/);
assert.match(mapAfterHandoff, /data-flow-step="dashboard" data-flow-goto="dashboard" aria-current="step"/);
assert.match(mapAfterHandoff, /data-flow-action="studio" data-flow-goto="studio">02 제작 이어서 하기 →</);


/* ---- 2026-12-19 제휴 링크 변수 · 빈 링크 비교 참고용 · 플랫폼별 고지 · 예약 발행 ---- */
const varMarkdown = [
  "# 가습기 비교", "",
  "| 제품 | 가격 |", "| --- | --- |", "| A | 4만원 |", "", 
  "A 구매처: {{LINK_1}}", "B 구매처: {{LINK_2}}", "", "#가습기"
].join("\n");
const varPreview = lib.renderBlogPreview({
  channel: "naver_blog", title: "가습기 비교", markdown: varMarkdown,
  products: [{ name: "가습기 A", link_var: "LINK_1" }, { name: "가습기 B", link_var: "LINK_2" }],
  affiliate: { platform: "musinsa", links: { LINK_1: { url: "https://curator.musinsa.com/link/a" }, LINK_2: { url: "" } } },
  scheduled_at: "2026-12-20T09:00:00+09:00"
});
assert.match(varPreview, /class="ap-cta-button[^"]*" data-ap-cta-variable="LINK_1" href="https:\/\/curator\.musinsa\.com\/link\/a"/);
assert.match(varPreview, /data-ap-cta-variable="LINK_2" data-ap-cta-state="compare-only">비교 참고용/);
if ((varPreview.match(/class="ap-cta-button/g) || []).length !== 2) throw new Error("each active variable renders one body token + one CTA row");
if ((varPreview.match(/data-ap-cta-state="compare-only"/g) || []).length !== 2) throw new Error("empty link renders compare-only in body and CTA row");
if (/href=""/.test(varPreview)) throw new Error("empty link must not render a broken anchor");
if (!varPreview.includes("무신사 큐레이터 활동의 일환으로")) throw new Error("musinsa disclosure auto-selected");
if (varPreview.includes("쿠팡 파트너스 활동")) throw new Error("coupang disclosure must not appear for musinsa platform");
if (!varPreview.includes("data-ap-schedule")) throw new Error("scheduled time pill missing");
const varBody = varPreview.slice(varPreview.indexOf('data-ap-blog-body'), varPreview.indexOf('data-ap-blog-images'));
if (varBody.includes("{{LINK_")) throw new Error("body tokens must be resolved");
/* invalid javascript: URL falls back to compare-only */
const unsafePreview = lib.renderBlogPreview({
  channel: "naver_blog", title: "가습기", markdown: "A: {{LINK_1}}",
  affiliate: { platform: "coupang", links: { LINK_1: { url: "javascript:alert(1)" } } }
});
if (!unsafePreview.includes('data-ap-cta-state="compare-only"')) throw new Error("unsafe affiliate URL becomes compare-only");
if (/javascript:/i.test(unsafePreview)) throw new Error("unsafe URL is never emitted");
/* explicit 제휴 없음 turns off disclosure and CTA anchors */
const nonePreview = lib.renderBlogPreview({
  channel: "naver_blog", title: "가습기", markdown: "A: {{LINK_1}}",
  affiliate: { platform: "none", links: { LINK_1: { url: "https://link.coupang.com/a/x" } } }
});
if (nonePreview.includes("data-ap-affiliate-disclosure")) throw new Error("none platform hides disclosure");
if (nonePreview.includes('class="ap-cta-button')) throw new Error("none platform disables CTA anchors");
/* Editor: per-variable inputs, platform select, schedule input, disclosure preview */
const editorHtml = lib.renderAffiliateEditor({
  post_id: "p1", title: "가습기 비교", markdown: varMarkdown,
  products: [{ name: "가습기 A", link_var: "LINK_1" }, { name: "가습기 B", link_var: "LINK_2" }],
  affiliate: { platform: "coupang", links: { LINK_2: "https://link.coupang.com/a/2" } },
  scheduled_at: "2026-12-20T09:00:00+09:00"
});
if ((editorHtml.match(/data-ap-affiliate-var="LINK_\d"/g) || []).length !== 2) throw new Error("editor should show one row per link variable");
if (!editorHtml.includes('data-ap-var-url') || !editorHtml.includes('data-ap-var-platform') || !editorHtml.includes('data-ap-var-label')) throw new Error("editor variable inputs missing");
if (!editorHtml.includes('<option value="coupang" selected>')) throw new Error("global platform select missing/selected");
if (!editorHtml.includes('data-ap-editor-schedule') || !editorHtml.includes('datetime-local')) throw new Error("schedule input missing");
if (!editorHtml.includes("쿠팡 파트너스 활동의 일환으로")) throw new Error("editor disclosure preview missing");
if (!editorHtml.includes("제품별") && !editorHtml.includes("상품명")) throw new Error("editor labels missing");
if (!editorHtml.includes('value="가습기 B"')) throw new Error("product name from products must survive empty link override in editor");
if (lib.extractLinkVariables("{{LINK_2}} x {{LINK_1}} {{LINK_2}}").join(",") !== "LINK_2,LINK_1") throw new Error("extract variables in appearance order failed");
if (lib.AFFILIATE_PLATFORM_ORDER.join(",") !== "none,coupang,musinsa,custom") throw new Error("platform order kept failed");

/* ---- 2026-12-21: block-editor {{image:img_n}} placeholders render as images, not text ---- */
const placeholderDoc = lib.renderBlogPreview({
  channel: "naver_blog", title: "AI안경",
  body_lines: ["{{image:img_1}}", "AI안경 · 스마트 글래스 연출 이미지", "본문 첫 줄", "{{image:img_2}}", "마무리 문단"],
  images: [
    { placeholder: "img_1", url: "https://images.pexels.com/photos/1/a.jpg", alt: "AI안경 대표", caption: "연출 이미지 1" },
    { placeholder: "img_2", url: "https://images.pexels.com/photos/2/b.jpg", alt: "AI안경 디테일", caption: "연출 이미지 2" }
  ]
});
assert.doesNotMatch(placeholderDoc, /\{\{image:/, "raw image placeholder must not print as text");
assert.equal((placeholderDoc.match(/data-ap-md-image/g) || []).length, 2, "each placeholder becomes an inline figure");
assert.match(placeholderDoc, /data-ap-md-image><img src="https:\/\/images\.pexels\.com\/photos\/1\/a\.jpg"/);
assert.doesNotMatch(placeholderDoc, /data-ap-blog-images/, "inline images are not duplicated at the bottom");
const placeholderBody = placeholderDoc.slice(placeholderDoc.indexOf("data-ap-blog-body"), placeholderDoc.indexOf("data-ap-blog-tags"));
assert.ok(placeholderBody.indexOf("photos/1/a.jpg") < placeholderBody.indexOf("본문 첫 줄"), "image 1 renders before the following paragraph");
assert.ok(placeholderBody.indexOf("본문 첫 줄") < placeholderBody.indexOf("photos/2/b.jpg"), "image 2 renders at its own position");
const mdPlaceholder = lib.renderBlogPreview({ channel: "naver_blog", title: "AI안경", markdown: "# AI안경\n\n{{image:img_2}}\n\n본문", images: [{ placeholder: "img_2", url: "https://img.example/b.png", alt: "B" }] });
assert.doesNotMatch(mdPlaceholder, /\{\{image:/);
assert.match(mdPlaceholder, /data-ap-md-image><img src="https:\/\/img\.example\/b\.png"/);
const orphanPlaceholder = lib.renderBlogPreview({ channel: "naver_blog", title: "AI안경", body_lines: ["{{image:img_9}}", "본문"] });
assert.doesNotMatch(orphanPlaceholder, /\{\{image:/, "unmatched placeholder is dropped instead of printed");
assert.match(orphanPlaceholder, /<p>본문<\/p>/);

console.log("NEXUS_APPROVAL_PREVIEW: all checks passed");
