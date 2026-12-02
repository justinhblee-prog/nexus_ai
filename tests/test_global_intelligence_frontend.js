const assert = require("node:assert/strict");
const fs = require("node:fs");

global.window = {};
const source = fs.readFileSync("frontend/global-intelligence.js", "utf8");
eval(source);

const root = { innerHTML: "", querySelectorAll: () => [] };
const trend = {
  topic: "AI workflow agents",
  country_code: "KR",
  category: "",
  source: "Google Trends",
  source_url: "",
  source_score: null,
  source_score_label: "",
  source_rank: 2,
  rank_scope: "same_region_and_source",
  source_status: "success",
  stale: false,
  velocity_pct: null,
};

window.NexusGlobalIntelligence.render(root, { as_of: "2026-12-03", regions: [], trends: [trend] }, () => {}, [
  { topic: trend.topic, region: "KR", category: "", source_name: "Google Trends", source_url: "", status: "pending" },
]);
assert.match(root.innerHTML, /<button type="button" data-select="0"[^>]*disabled[^>]*>1차 승인 대기<\/button>/);
assert.match(root.innerHTML, /<select data-filter="category" disabled>/);
assert.match(root.innerHTML, /카테고리 데이터 미수집/);
assert.match(root.innerHTML, /출처 정상/);
assert.match(root.innerHTML, /출처 내 순위 2/);
assert.match(root.innerHTML, /<strong>—<\/strong>/);

window.NexusGlobalIntelligence.render(root, { as_of: "2026-12-03", regions: [], trends: [trend] }, () => {}, [
  { topic: trend.topic, region: "KR", category: "", source_name: "Google Trends", source_url: "", status: "approved" },
]);
assert.match(root.innerHTML, /Studio에서 제작/);
const approvedButton = root.innerHTML.match(/<button type="button" data-select="0"[^>]*>Studio에서 제작<\/button>/);
assert.ok(approvedButton);
assert.doesNotMatch(approvedButton[0], /disabled/);

window.NexusGlobalIntelligence.render(root, { as_of: "2026-12-03", regions: [], trends: [trend] }, () => {}, []);
assert.match(root.innerHTML, /1차 승인 요청/);
const requestButton = root.innerHTML.match(/<button type="button" data-select="0"[^>]*>1차 승인 요청<\\/button>/);
assert.ok(requestButton);
assert.doesNotMatch(requestButton[0], /disabled/);

process.stdout.write("Global Intelligence frontend contract: PASS\n");
