/* Unit checks for the Naver Blog SEO package generator (no browser needed).
   Run: node tests/test_naver_blog_package.js */
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../frontend/naver-blog-package.js", import.meta.url), "utf8");
const sandbox = { globalThis: {} };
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

console.log(JSON.stringify({
  result: "passed",
  checks: 30,
  titles: pkg.titles.map(item => item.text),
  hashtags: pkg.hashtags.length,
  sections: pkg.sections.length,
  imageGuides: pkg.image_plan.length
}, null, 2));
