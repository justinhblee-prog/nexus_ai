/* Unit checks for the Naver Blog SEO package generator (no browser needed).
   Run: node tests/test_naver_blog_package.js */
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../frontend/naver-blog-package.js", import.meta.url), "utf8");
const sandbox = { globalThis: {}, URL };
sandbox.globalThis.globalThis = sandbox.globalThis;
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const lib = sandbox.globalThis.NEXUS_NAVER_BLOG;

if (!lib) throw new Error("NEXUS_NAVER_BLOG was not exported");
const assert = (condition, message) => { if (!condition) throw new Error(message); };
const equal = (actual, expected, label) => {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(`${label}: expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
  }
};

const sourceInput = {
  topic: "AI 크리에이터 트렌드",
  title: "AI 크리에이터 트렌드 정리",
  script: [
    "Hook",
    "AI 크리에이터 시장이 빠르게 커지고 있습니다.",
    "Body",
    "국내외 크리에이터가 같은 도구를 씁니다. 편집 자동화가 핵심입니다. 숏폼 제작 비용이 절반으로 줄었습니다.",
    "Payoff",
    "다음 트렌드를 미리 잡는 사람이 유리합니다."
  ].join("\n"),
  scenes: "장면 1 · 오프닝 / 시장 그래프\n장면 2 · 핵심 설명 / 편집 자동화 화면\n장면 3 · 결론 / CTA",
  trend: { region: "KR", category: "technology", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR" },
  images: [{ asset_id: "asset-1111", url: "https://cdn.example.com/a.png" }]
};

const pkg = lib.build(sourceInput);

/* Search titles: three candidates inside Naver's 32-character window, topic first. */
assert(pkg.titles.length === 3, "three search titles");
assert(pkg.titles.every(item => Array.from(item.text).length <= lib.MAX_TITLE_LENGTH), "titles stay inside the 32 character window");
assert(pkg.titles.every(item => item.length === Array.from(item.text).length), "reported title length matches the text");
assert(pkg.titles[0].text.startsWith("AI 크리에이터 트렌드"), "first title leads with the topic keyword");

/* Structure: intro, key points, scene ideas, closing; no script labels leak in. */
assert(pkg.sections.length >= 4, "sections include intro, key points and closing");
assert(pkg.sections[0].heading === "들어가며", "first section is the intro");
assert(pkg.sections[pkg.sections.length - 1].heading === "마무리", "last section is the closing");
assert(pkg.sections.some(section => section.paragraphs.some(text => /편집 자동화/.test(text))), "script content reaches the body");
assert(!pkg.sections.some(section => section.paragraphs.some(text => /^(Hook|Body|Payoff)$/.test(text))), "script labels are stripped");
assert(pkg.sections.every(section => section.purpose), "each section explains its SEO purpose");

/* Hashtags: 10–15, topic tag first, no duplicates. */
assert(pkg.hashtags.length >= lib.MIN_HASHTAGS && pkg.hashtags.length <= lib.MAX_HASHTAGS, "hashtag count inside 10..15");
assert(pkg.hashtags[0] === "#AI크리에이터트렌드", "topic hashtag comes first: " + pkg.hashtags[0]);
assert(pkg.hashtags.every(tag => tag.startsWith("#")), "every hashtag starts with #");
equal(new Set(pkg.hashtags).size, pkg.hashtags.length, "hashtags are unique");
assert(pkg.hashtags.includes("#테크"), "category hashtag is present");
assert(pkg.hashtags.includes("#대한민국"), "region hashtag is present");

/* Image plan: one guide per body section, referencing the AI Studio asset. */
assert(pkg.image_plan.length >= 2, "image placement guidance");
assert(pkg.image_plan.some(item => item.src === "https://cdn.example.com/a.png"), "AI Studio image is used in the plan");
assert(pkg.image_plan.every(item => item.alt && item.caption), "every image guide has alt text and a caption");

/* Metadata. */
assert(pkg.meta_description.length <= 80, "meta description is short");
assert(pkg.source.region === "대한민국" && pkg.source.category === "테크", "source labels are localised");
assert(pkg.seo_notes.length >= 3, "SEO checklist is present");
assert(pkg.keywords.length >= 2, "keywords were extracted");

/* Exports: Markdown keeps headings and hashtags, HTML is escaped, plain text is copyable. */
const markdown = lib.toMarkdown(pkg);
assert(markdown.startsWith("# "), "markdown starts with the title");
assert(markdown.includes("## 들어가며"), "markdown keeps section headings");
assert(markdown.includes(pkg.hashtags[0]), "markdown ends with hashtags");
assert(!/\n{3,}/.test(markdown), "markdown has no triple line breaks");

const hostile = lib.build({ ...sourceInput, topic: "<script>alert(1)</script> 트렌드" });
const html = lib.toHtml(hostile);
assert(!html.includes("<script>alert(1)</script>"), "HTML export escapes user text");
assert(html.includes("&lt;script&gt;"), "HTML export escapes angle brackets");
assert(html.includes("<article class=\"naver-blog-post\">"), "HTML export keeps the article wrapper");

const plain = lib.toPlainText(pkg);
assert(plain.includes(pkg.titles[0].text) && plain.includes(pkg.hashtags[0]), "plain text holds title and hashtags");

/* Empty input still produces a usable, honest package instead of throwing. */
const fallback = lib.build({});
assert(fallback.titles.length >= 1 && fallback.sections.length >= 2, "empty input still yields a usable skeleton");
assert(fallback.image_plan.length >= 1, "empty input still yields image guidance");

/* A long topic is truncated rather than overflowing the title. */
const longTopic = lib.build({ topic: "아주 긴 주제 ".repeat(10), script: "본문입니다." });
assert(longTopic.titles.every(item => Array.from(item.text).length <= lib.MAX_TITLE_LENGTH), "long topics are truncated to the title window");

/* Affiliate monetisation: platform presets, disclosure top/bottom, safe links. */
equal(lib.AFFILIATE_PLATFORM_ORDER, ["none", "coupang", "musinsa", "custom"], "affiliate platform order");
const coupangDisclosure = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
const musinsaDisclosure = "이 포스팅은 무신사 큐레이터 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
equal(lib.AFFILIATE_PLATFORMS.coupang.disclosure, coupangDisclosure, "Coupang disclosure copy");
equal(lib.AFFILIATE_PLATFORMS.musinsa.disclosure, musinsaDisclosure, "Musinsa disclosure copy");
equal(lib.AFFILIATE_PLATFORMS.coupang.label, "쿠팡 파트너스", "Coupang label");
equal(lib.AFFILIATE_PLATFORMS.musinsa.label, "무신사 큐레이터", "Musinsa label");
assert(lib.validateAffiliateUrl("https://link.coupang.com/a/abc123") === "", "https affiliate link accepted");
assert(lib.validateAffiliateUrl("") === "", "empty affiliate link allowed");
assert(lib.validateAffiliateUrl("javascript:alert(1)").length > 0, "javascript link rejected");
assert(lib.validateAffiliateUrl("not a url").length > 0, "plain text link rejected");

const coupangPkg = lib.build({ ...sourceInput, affiliate: { platform: "coupang", url: "https://link.coupang.com/a/abc123" } });
equal(coupangPkg.affiliate.platform, "coupang", "affiliate platform recorded");
equal(coupangPkg.affiliate.disclosure, coupangDisclosure, "affiliate disclosure recorded");
equal(coupangPkg.affiliate.placements, ["top", "bottom"], "disclosure placed top and bottom");
equal(coupangPkg.affiliate.url, "https://link.coupang.com/a/abc123", "affiliate link recorded");

const coupangMarkdown = lib.toMarkdown(coupangPkg);
const coupangMdLines = coupangMarkdown.split("\n").filter(line => line === coupangDisclosure);
equal(coupangMdLines.length, 2, "markdown carries the disclosure at the top and the bottom");
assert(coupangMarkdown.indexOf(coupangDisclosure) < coupangMarkdown.indexOf("## 들어가며"), "markdown top disclosure precedes the body");
assert(coupangMarkdown.lastIndexOf(coupangDisclosure) > coupangMarkdown.indexOf("## 마무리"), "markdown bottom disclosure follows the body");
assert(coupangMarkdown.includes("https://link.coupang.com/a/abc123"), "markdown keeps the affiliate link");

const coupangHtml = lib.toHtml(coupangPkg);
assert(coupangHtml.includes('<p class="affiliate-disclosure" data-placement="top" style="color:#C0392B;font-size:19px;font-weight:bold;'), "HTML top disclosure carries the required red bold 19px style");
const topDisclosureMatch = coupangHtml.match(/<p class="affiliate-disclosure" data-placement="top"[^>]*>([^<]+)<\/p>/);
assert(topDisclosureMatch && topDisclosureMatch[1] === coupangDisclosure, "HTML top disclosure text is the definitive Coupang sentence");
assert(coupangHtml.indexOf('data-placement="top"') < coupangHtml.indexOf('<p class="summary">'), "HTML top disclosure precedes the summary and body");
assert(coupangHtml.includes('<p class="affiliate-disclosure" data-placement="bottom">' + coupangDisclosure + '</p>'), "HTML bottom disclosure");
assert(coupangHtml.includes('href="https://link.coupang.com/a/abc123"'), "HTML keeps the affiliate link");
assert(coupangHtml.includes('rel="sponsored nofollow noopener"'), "affiliate link is marked as sponsored");
assert(coupangHtml.indexOf('data-placement="top"') < coupangHtml.indexOf("<h2>"), "HTML top disclosure precedes sections");
assert(coupangHtml.indexOf('data-placement="bottom"') > coupangHtml.lastIndexOf("</section>"), "HTML bottom disclosure follows sections");

const coupangPlain = lib.toPlainText(coupangPkg);
equal(coupangPlain.split(coupangDisclosure).length - 1, 2, "plain text carries the disclosure twice");
assert(coupangPlain.includes("제휴 링크: https://link.coupang.com/a/abc123"), "plain text keeps the link");
assert(coupangPlain.indexOf(coupangDisclosure) < coupangPlain.indexOf("들어가며"), "plain text disclosure sits at the top");
assert(coupangPlain.lastIndexOf(coupangDisclosure) > coupangPlain.indexOf("마무리"), "plain text disclosure sits at the bottom");
assert(coupangPkg.seo_notes.some(note => /제휴 대가성 고지/.test(note)), "SEO checklist mentions the disclosure");

const musinsaPkg = lib.build({ ...sourceInput, affiliate: { platform: "musinsa", url: "https://curator.musinsa.com/link/xyz" } });
equal(musinsaPkg.affiliate.disclosure, musinsaDisclosure, "Musinsa disclosure inserted");
assert(lib.toMarkdown(musinsaPkg).includes(musinsaDisclosure), "Musinsa disclosure reaches the export");

const customPkg = lib.build({ ...sourceInput, affiliate: { platform: "custom", custom_disclosure: "<b>내가 받는 수수료</b> 고지", url: "javascript:alert(1)" } });
equal(customPkg.affiliate.platform, "custom", "custom platform kept");
assert(customPkg.affiliate.disclosure.includes("내가 받는 수수료"), "custom disclosure text used");
equal(customPkg.affiliate.url, "", "unsafe affiliate url dropped");
const customHtml = lib.toHtml(customPkg);
assert(!customHtml.includes("<b>내가 받는 수수료</b>"), "custom disclosure HTML is escaped");
assert(customHtml.includes("&lt;b&gt;내가 받는 수수료&lt;/b&gt;"), "custom disclosure text is present escaped");

const customDefault = lib.build({ ...sourceInput, affiliate: { platform: "custom" } });
equal(customDefault.affiliate.disclosure, lib.DEFAULT_CUSTOM_DISCLOSURE, "custom platform falls back to the generic disclosure");

const noAffiliate = lib.build({ ...sourceInput, affiliate: { platform: "none", url: "https://link.coupang.com/a/abc123" } });
equal(noAffiliate.affiliate.active, false, "none platform is inactive");
assert(!lib.toMarkdown(noAffiliate).includes(coupangDisclosure), "no disclosure when platform is none");
assert(!lib.toPlainText(noAffiliate).includes("제휴 링크:"), "no affiliate link when platform is none");
assert(!lib.build(sourceInput).affiliate.active, "package without affiliate input stays unaffiliated");

equal(lib.disclosureFor("coupang"), coupangDisclosure, "disclosureFor returns the preset copy");
equal(lib.disclosureFor("none"), "", "disclosureFor is empty for none");


/* ---------- 2026-12-19 magazine package, partial edits, {{LINK_n}} ---------- */
const magazineSource = {
  topic: "가습기 추천", title: "가습기 추천",
  script: "가습기 고를 때 용량과 소음을 먼저 보세요. 가성비 모델은 비교표를 확인하세요.\n\n| 제품 | 용량 | 가격 | 한 줄평 |\n| --- | --- | --- | --- |\n| 무선 가습기 A | 1.2L | 4만원 | 저소음 |\n| 대용량 가습기 B | 3L | 6만원 | 밤새 사용 |\n\n자세한 링크는 {{LINK_1}} 와 {{LINK_2}} 에서 확인하세요.",
  scenes: "장면 1 · 오프닝 / 안개 자욱한 방",
  affiliate: { platform: "coupang", links: { LINK_1: { url: "https://link.coupang.com/a/abc" }, LINK_2: { url: "" } } }
};
const magazine = lib.build(magazineSource);
assert(magazine.titles.length === 3 && magazine.titles.every(t => Array.from(t.text).length <= 32), "magazine titles 3 within 32 chars");
equal(magazine.key_summary.length, 3, "3-line key summary");
assert(magazine.comparison_table && magazine.comparison_table.rows.length === 2, "comparison table rows from pipe table");
equal(magazine.comparison_table.rows.map(r => r.variable), ["LINK_1", "LINK_2"], "pipe table rows mapped to link variables");
equal(magazine.ctas.map(c => [c.variable, c.active, c.state]), [["LINK_1", true, "active"], ["LINK_2", false, "compare_only"]], "only URLs with valid link activate CTA");
equal(magazine.affiliate.disclosures, [coupangDisclosure], "coupang disclosure auto derived");
const magazineHtml = lib.toHtml(magazine);
assert(magazineHtml.includes("data-comparison-table") && magazineHtml.includes("<th>구분</th>") && magazineHtml.includes("<th>가격</th>"), "HTML comparison table generated");
assert(magazineHtml.includes('class="naver-cta-button') && magazineHtml.includes('href="https://link.coupang.com/a/abc"'), "active CTA anchor rendered");
assert(magazineHtml.includes('data-cta-state="compare_only"') && !/href=""[^>]*data-cta/.test(magazineHtml), "empty link rendered as compare-only, not a broken anchor");
assert(magazineHtml.includes("naver-key-summary") && magazineHtml.includes("naver-divider"), "key summary and divider present");
assert(magazineHtml.includes("ff6b57"), "coral CTA style present");
assert(!magazineHtml.includes("{{LINK_1}}") && !magazineHtml.includes("{{LINK_2}}"), "tokens fully resolved in HTML");
const magazineMd = lib.toMarkdown(magazine);
assert(magazineMd.includes("| 구분 | 핵심 스펙 | 가격 | 한 줄평 | 바로가기 |") && magazineMd.includes("[👉 무선 가습기 A 최저가 확인](https://link.coupang.com/a/abc)"), "markdown table and active CTA link");
assert(magazineMd.includes("비교 참고용") && !magazineMd.includes("[👉 대용량 가습기 B 최저가 확인]()"), "markdown compare-only for empty link");
assert(!magazineMd.includes("{{LINK_"), "markdown tokens resolved");
const rerolled = lib.build({ ...magazineSource, title_seed: 1 });
assert(rerolled.titles[0].text !== magazine.titles[0].text && rerolled.titles[0].text.startsWith("가습기 추천"), "title reroll produces new long-tail titles starting with topic");
equal(rerolled.titles.length, 3, "reroll keeps 3 titles");
const hooking = lib.build({ ...magazineSource, tone: "hooking", selected_title: 1 });
equal(hooking.tone, "hooking", "hooking tone stored");
equal(hooking.tone_label, "후킹 강조", "hooking tone label");
assert(hooking.headline === hooking.titles[1].text, "selected title becomes headline");
assert(lib.toMarkdown(hooking).includes("후킹 강조") && hooking.sections[0].heading !== magazine.sections[0].heading, "tone switch changes intro heading and summary label");
const noTable = lib.build({ ...magazineSource, include_table: false });
equal(noTable.comparison_table, null, "comparison table removed when toggled off");
assert(!noTable.sections.some(section => section.table), "no table section when excluded");
equal(lib.extractLinkVariables("A {{LINK_1}} B {{LINK_2}} C {{LINK_1}}"), ["LINK_1", "LINK_2"], "extract unique link variables in order");

/* 2026-12-19 empty-link sentence guard: no "자세한 링크는 와 에서 확인하세요." text hole. */
const emptyLinkSource = {
  topic: "가습기 추천", title: "가습기 추천",
  script: "가습기 고를 때 용량과 소음을 먼저 보세요.\n\n자세한 링크는 {{LINK_1}} 와 {{LINK_2}} 에서 확인하세요.",
  affiliate: { platform: "coupang", links: { LINK_1: { url: "" }, LINK_2: { url: "" } } }
};
const emptyLinkPkg = lib.build(emptyLinkSource);
const emptyLinkMd = lib.toMarkdown(emptyLinkPkg);
const emptyLinkHtml = lib.toHtml(emptyLinkPkg);
for (const [label, text] of [["markdown", emptyLinkMd], ["html", emptyLinkHtml], ["key summary", (emptyLinkPkg.key_summary || []).join(" ")]]) {
  assert(!/자세한\s*링크는\s*(?:와|과)?\s*에서/.test(text), `${label} kept the empty-link sentence hole`);
  assert(!/\{\{\s*LINK_/.test(text), `${label} leaked an unresolved link token`);
}
assert(emptyLinkMd.includes("상세 가격과 구성은 아래 비교표와 공식 판매 페이지에서 확인하세요."), "all-empty link sentence was not replaced by the natural guide");
assert(!/\{\{\s*LINK_/.test(emptyLinkPkg.meta_description || ""), "meta description leaked a link token");
const mixedLinkPkg = lib.build({ ...emptyLinkSource, affiliate: { platform: "coupang", links: { LINK_1: { url: "https://link.coupang.com/a/abc" }, LINK_2: { url: "" } } } });
const mixedLinkMd = lib.toMarkdown(mixedLinkPkg);
assert(mixedLinkMd.includes("[👉 상품 1 · LINK_1 최저가 확인](https://link.coupang.com/a/abc)에서 확인하세요."), "only the entered link stays in the sentence");
assert(!/와\s+에서/.test(mixedLinkMd), "inactive link left a dangling connector");
equal(lib.nextLinkVariable(["LINK_1", "LINK_3"]), "LINK_4", "next link variable increments max");
const musinsaLinkPkg = lib.build({ ...magazineSource, affiliate: { platform: "none", links: { LINK_1: { url: "https://curator.musinsa.com/x", platform: "musinsa" } } } });
assert(musinsaLinkPkg.affiliate.disclosure.includes("무신사 큐레이터 활동"), "per-product platform selects musinsa disclosure");
assert(lib.toHtml(musinsaLinkPkg).includes('data-cta-variable="LINK_1"') && lib.toHtml(musinsaLinkPkg).includes("curator.musinsa.com"), "musinsa CTA active");
const noLinks = lib.build({ ...magazineSource, affiliate: { platform: "coupang" } });
assert(!lib.toHtml(noLinks).includes('class="naver-cta-button'), "no CTA anchors when every link is empty");
assert(lib.toHtml(noLinks).includes('data-cta-state="compare_only"'), "all-empty links become compare-only");
const slotPkg = lib.build({ ...sourceInput, images: [{ asset_id: "a1", url: "https://cdn.example/a.png", label: "시착", slot: "tryon" }] });
assert(slotPkg.image_plan.some(img => String(img.source).includes("시착 이미지")), "AI Studio try-on slot label in image plan");

/* ---------- 2026-12-31 Coupang disclosure top rule + AI virtual person notice/label ---------- */
assert(lib.hasConditionalAffiliateWording("수수료를 받을 수 있습니다.") === true, "conditional wording is detected");
assert(lib.hasConditionalAffiliateWording("제공받을 수 있음") === true, "conditional 제공받을 수 있음 is detected");
assert(lib.hasConditionalAffiliateWording(coupangDisclosure) === false, "definitive sentence passes");
equal(pkg.ai_virtual_person, false, "plain source without AI person images needs no AI notice");
assert(!lib.toHtml(pkg).includes("ai-virtual-person-notice"), "no AI notice without AI virtual person images");
const aiPersonSource = { ...sourceInput, images: [{ asset_id: "ai-1", url: "https://cdn.example.com/model.png", slot: "tryon", label: "시착 모델" }] };
const aiPkg = lib.build(aiPersonSource);
equal(aiPkg.ai_virtual_person, true, "tryon slot is an AI virtual person image");
equal(aiPkg.ai_virtual_person_notice, lib.AI_VIRTUAL_PERSON_NOTICE, "AI virtual person notice is attached");
assert(aiPkg.image_plan.some(item => item.ai_virtual_person === true && item.label === "광고, 가상 인물"), "image plan carries the AI virtual person label");
const aiCoupang = lib.build({ ...aiPersonSource, affiliate: { platform: "coupang", url: "https://link.coupang.com/a/abc123" } });
const aiNotice = "광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.";
equal(lib.AI_VIRTUAL_PERSON_NOTICE, aiNotice, "AI notice exact copy");
equal(lib.AI_VIRTUAL_PERSON_LABEL, "광고, 가상 인물", "AI image label exact copy");
const aiMd = lib.toMarkdown(aiCoupang);
assert(aiMd.indexOf(coupangDisclosure) < aiMd.indexOf(aiNotice) && aiMd.indexOf(aiNotice) < aiMd.indexOf("## 들어가며"), "markdown: disclosure, then AI notice, before the body");
assert(aiMd.includes("![광고, 가상 인물 · "), "markdown image alt carries the AI person label");
const aiHtml = lib.toHtml(aiCoupang);
assert(aiHtml.indexOf('data-placement="top"') < aiHtml.indexOf('data-ai-virtual-person-notice') && aiHtml.indexOf('data-ai-virtual-person-notice') < aiHtml.indexOf('<p class="summary">'), "HTML: disclosure, then AI notice, before the body");
assert(aiHtml.includes('data-ai-virtual-person-notice style="color:#C0392B;font-size:16px;font-weight:bold;'), "AI notice is visually prominent at the top");
assert(/<figure class="ai-virtual-person-image" style="position:relative;">[\s\S]*?data-ai-virtual-person-label[^>]*>광고, 가상 인물<\/span>/.test(aiHtml), "AI person figure carries the top-left high-contrast label");
const aiPlain = lib.toPlainText(aiCoupang);
assert(aiPlain.indexOf(coupangDisclosure) < aiPlain.indexOf(aiNotice) && aiPlain.indexOf(aiNotice) < aiPlain.indexOf("들어가며"), "plain text: disclosure, then AI notice, before the body");
assert(!lib.build(sourceInput).ai_virtual_person, "ordinary image does not trigger AI person notice");

console.log(JSON.stringify({
  result: "passed",
  checks: 62,
  titles: pkg.titles.map(item => item.text),
  hashtags: pkg.hashtags.length,
  sections: pkg.sections.length,
  imageGuides: pkg.image_plan.length,
  affiliateDisclosure: coupangPkg.affiliate.disclosure
}, null, 2));
