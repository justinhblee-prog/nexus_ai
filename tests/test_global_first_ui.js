/* Run: node tests/test_global_first_ui.js
   Global-first (KR 미진입) Discovery chip model: query builder, shared filter semantics,
   and cluster card markup (title, country badges, first observed, max views, original link). */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const read = (rel) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), "utf8");
const sandbox = { console, URLSearchParams, Intl };
sandbox.window = sandbox;
sandbox.NEXUS_REVENUE_OPPORTUNITY = {
  isMonetizable: (item) => Boolean(item.affiliate_fit || item.shorts_fit),
};
vm.createContext(sandbox);
vm.runInContext(read("../frontend/nexus-global-first.js"), sandbox);
const M = sandbox.NEXUS_GLOBAL_FIRST_MODEL;

assert.ok(M && typeof M.buildQuery === "function");

/* 1. Query builder clamps to the API's allowed values and only adds auto-music when asked. */
assert.equal(M.buildQuery({}), "days=14&min_markets=3");
assert.equal(M.buildQuery({ days: 7, minMarkets: 5 }), "days=7&min_markets=5");
assert.equal(M.buildQuery({ days: 30, minMarkets: 4, includeAutoMusic: false }), "days=14&min_markets=3");
assert.equal(M.buildQuery({ days: 7, minMarkets: 10, includeAutoMusic: true }), "days=7&min_markets=10&include_auto_music=true");

const cluster = {
  keyword: "jumanji",
  topic: "@therock asked me for The Final Countdown at Jumanji fan event in Paris!",
  region: "FR",
  regions: ["FR", "US", "GB", "DE", "AU", "CA", "IN", "IT", "NL", "BE", "BD", "EG", "HK", "MY", "NZ", "PH", "PK"],
  market_count: 17,
  max_views: 32734401,
  max_velocity: 1087492.5,
  first_observed_at: "2026-12-19T05:15:23+00:00",
  last_observed_at: "2026-12-31T16:13:52+00:00",
  observation_count: 58,
  topic_count: 14,
  is_auto_music_topic: true,
  auto_music_only: false,
  source_name: "YouTube shortsSearch FR",
  source_url: "https://www.youtube.com/watch?v=2rofb0f_-yo",
  revenue_category: "comedy_meme",
  affiliate_fit: false,
  shorts_fit: true,
};

/* 2. Existing Discovery search / multi-filter semantics still apply to a cluster. */
assert.equal(M.matchesFilters(cluster, {}), true);
assert.equal(M.matchesFilters(cluster, { query: "jumanji" }), true);
assert.equal(M.matchesFilters(cluster, { query: "FINAL COUNTDOWN" }), true);
assert.equal(M.matchesFilters(cluster, { query: "youtube shortssearch" }), true);
assert.equal(M.matchesFilters(cluster, { query: "체포하겠어" }), false);
assert.equal(M.matchesFilters(cluster, { regions: ["US"] }), true, "any selected market of the cluster matches");
assert.equal(M.matchesFilters(cluster, { regions: ["KR"] }), false, "KR is not reached, so a KR-only filter matches nothing");
assert.equal(M.matchesFilters(cluster, { sources: ["YouTube shortsSearch FR"] }), true);
assert.equal(M.matchesFilters(cluster, { sources: ["Google Trends FR"] }), false);
assert.equal(M.matchesFilters(cluster, { categories: ["comedy_meme"] }), true);
assert.equal(M.matchesFilters(cluster, { categories: ["ai_tech"] }), false);
assert.equal(M.matchesFilters(cluster, { opportunity: "monetizable" }), true);
assert.equal(M.matchesFilters({ ...cluster, shorts_fit: false, affiliate_fit: false }, { opportunity: "monetizable" }), false);
assert.equal(M.filterItems([cluster, { ...cluster, keyword: "other", topic: "other" }], { query: "jumanji" }).length, 1);

/* 3. Card markup carries title, country badges, first observed, max views and original link. */
const html = M.renderItem(cluster, 0, "KR");
assert.ok(html.includes('data-gf-keyword="jumanji"'), html);
assert.ok(html.includes('data-gf-markets="17"'), html);
assert.ok(html.includes("해외 17개국 확산"), html);
assert.ok(html.includes("KR 아직 없음"), html);
assert.ok(html.includes('data-gf-country="FR"') && html.includes('data-gf-country="US"'), html);
assert.ok(html.includes("+9"), "8 badges shown, 9 more collapsed");
assert.ok(html.includes("32,734,401회"), html);
assert.ok(html.includes("첫 포착"), html);
assert.ok(/data-gf-first>첫 포착 \d\d-\d\d \d\d:\d\d</.test(html), html);
assert.ok(html.includes('data-gf-origin') && html.includes('href="https://www.youtube.com/watch?v=2rofb0f_-yo"'), html);
assert.ok(html.includes('target="_blank" rel="noopener noreferrer"'), html);
assert.ok(html.includes('data-gf-auto-music="mixed"'), "mixed auto-music cluster is clearly flagged");
assert.ok(M.renderItem({ ...cluster, auto_music_only: true, is_auto_music_topic: true }, 1, "KR").includes("자동 음원 전용"));
assert.ok(M.renderItem({ ...cluster, is_auto_music_topic: false, auto_music_only: false }, 1, "KR").includes('data-gf-auto-music="false"'));

/* 4. Unsafe text/links are escaped; a missing link is shown as text, never a dead anchor. */
const injected = M.renderItem({ ...cluster, topic: '<img src=x onerror=alert(1)>', source_url: "javascript:alert(1)" }, 0, "KR");
assert.ok(!injected.includes("<img"), injected);
assert.ok(injected.includes("&lt;img"), injected);
assert.ok(!injected.includes("javascript:"), injected);
assert.ok(injected.includes("원본 링크 없음"), injected);
assert.ok(!injected.includes("data-gf-origin "), injected);

/* 5. List rendering + empty state. */
assert.ok(M.renderList([cluster, cluster], { homeRegion: "KR" }).includes('class="gf-list"'));
assert.ok(M.renderList([], {}).includes("조건에 맞는 글로벌 선점 화제가 없습니다."));

/* 6. Discovery screen wiring: chip, filters, API call, and renderTrends delegation exist. */
const workspace = read("../workspace.html");
assert.ok(workspace.includes('id="trend-global-first-chip"'));
assert.ok(workspace.includes("글로벌 선점 (KR 미진입)"));
assert.ok(workspace.includes('id="trend-global-first-bar"'));
assert.ok(workspace.includes('id="trend-global-first-days"'));
assert.ok(workspace.includes('id="trend-global-first-markets"'));
assert.ok(workspace.includes('id="trend-global-first-auto"'));
assert.ok(workspace.includes('<script src="/frontend/nexus-global-first.js"></script>'));
assert.ok(workspace.includes("'/global-first?'"), "calls the global-first endpoint");
assert.ok(workspace.includes("window.NEXUS_GLOBAL_FIRST_MODEL&&globalFirst.active"), "renderTrends delegates while the chip is active");
assert.ok(workspace.includes("setGlobalFirstActive(!globalFirst.active)"), "chip toggles the radar");
assert.ok(workspace.includes("migration_required"), "missing migration is surfaced, not hidden");
const css = read("../frontend/global-intelligence.css");
assert.ok(css.includes(".gf-item") && css.includes(".gf-country") && css.includes(".gf-chip.is-active"));
console.log("global first ui tests passed");
