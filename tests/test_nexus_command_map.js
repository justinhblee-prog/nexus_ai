/* Unit checks for the NEXUS command map helpers (no browser needed).
   Run: node tests/test_nexus_command_map.js */
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../frontend/nexus-command-map.js", import.meta.url), "utf8");
const sandbox = {};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const map = sandbox.NEXUS_COMMAND_MAP;

if (!map) throw new Error("NEXUS_COMMAND_MAP was not exported");
const assert = (condition, message) => { if (!condition) throw new Error(message); };
const equal = (actual, expected, label) => {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(`${label}: expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
  }
};

/* ---------- path parsing + point in polygon ---------- */
const square = [
  { code: "AA", d: "M0 0L10 0L10 10L0 10Z" },
  { code: "BB", d: "M20 20L40 20L40 40L20 40Z" },
  { code: "CC", d: "M60 0L80 0L80 10L60 10Z M62 2L78 2L78 8L62 8Z" } // ring inside ring = hole
];
const rings = map.parsePathRings(square[0].d);
equal(rings.length, 1, "ring count");
equal(rings[0].length, 4, "ring vertices");
assert(map.pointInRing(5, 5, rings[0]), "point inside square");
assert(!map.pointInRing(15, 5, rings[0]), "point outside square");

const dots = map.buildLandDots(square, 2);
assert(dots.length > 0, "land dots were generated");
assert(dots.every(dot => ["AA", "BB", "CC"].includes(dot.code)), "dots carry their country code");
assert(dots.some(dot => dot.code === "AA" && dot.x > 0 && dot.x < 10 && dot.y > 0 && dot.y < 10), "square AA sampled");
const ccDots = dots.filter(dot => dot.code === "CC");
assert(ccDots.length > 0, "CC outer ring sampled");
assert(ccDots.every(dot => !(dot.x > 62 && dot.x < 78 && dot.y > 2 && dot.y < 8)), "even-odd hole ring must stay empty");
/* every dot must fall within one of the three land squares */
assert(dots.every(dot => (dot.x > 0 && dot.x < 10 && dot.y > 0 && dot.y < 10) || (dot.x > 20 && dot.x < 40 && dot.y > 20 && dot.y < 40) || (dot.x > 60 && dot.x < 80 && dot.y > 0 && dot.y < 10)), "dot outside land squares: " + JSON.stringify(dots.find(dot => !((dot.x > 0 && dot.x < 10) || (dot.x > 20 && dot.x < 40)))));

const centers = map.countryCenters(square);
equal(centers.AA.x, 5, "AA centre x");
equal(centers.AA.y, 5, "AA centre y");
assert(Math.abs(centers.BB.x - 30) < 1e-9, "BB centre x");

/* ---------- curved bezier arcs ---------- */
const curve = map.quadraticArc({ x: 100, y: 200 }, { x: 500, y: 200 });
assert(curve.control.y < 200, "arc control point lifts upward (north)");
assert(curve.control.x === 300, "arc control point sits at the midpoint x");
const start = map.pointOnQuadratic(curve, 0);
const mid = map.pointOnQuadratic(curve, 0.5);
const end = map.pointOnQuadratic(curve, 1);
assert(Math.abs(start.x - 100) < 1e-6 && Math.abs(start.y - 200) < 1e-6, "arc start point");
assert(Math.abs(end.x - 500) < 1e-6 && Math.abs(end.y - 200) < 1e-6, "arc end point");
assert(mid.y < 200 && mid.y > curve.control.y, "arc midpoint lies between line and control point");
/* an arc drawn right-to-left still bends upward */
const reverse = map.quadraticArc({ x: 500, y: 200 }, { x: 100, y: 200 });
assert(reverse.control.y < 200, "reverse arc also lifts upward");

/* ---------- arc network derived from observed data ---------- */
const points = [
  { code: "US", x: 244, y: 175, status: "observed", signals: 3 },
  { code: "DE", x: 552, y: 121, status: "observed", signals: 2 },
  { code: "KR", x: 855, y: 157, status: "observed", signals: 5 },
  { code: "BR", x: 330, y: 306, status: "not_observed", signals: 0 },
  { code: "JP", x: 892, y: 152, status: "stale_only", signals: 1 }
];
const extraPoints = { CA: { x: 220, y: 110 }, ZZ: { x: 10, y: 10 } };

const arcs = map.buildArcs({ points, extraPoints, crossMarket: [{ topic: "Shared AI Trend", regions: ["US", "DE", "KR", "CA"], market_count: 4 }], trends: [], selectedRegion: "" });
const shared = arcs.ambient.filter(arc => arc.kind === "shared").map(arc => `${arc.from}>${arc.to}`);
/* regions sorted west to east; CA anchors at its outline centre, the chain is CA>US>DE>KR */
equal(shared, ["CA>US", "US>DE", "DE>KR"], "shared-topic chain sorted west to east");
assert(arcs.ambient.some(arc => arc.kind === "network"), "observed hubs form the ambient network");
const networkTargets = arcs.ambient.filter(arc => arc.kind === "network").map(arc => `${arc.from}>${arc.to}`);
assert(!networkTargets.some(pair => pair.includes("BR") || pair.includes("JP")), "non-observed markets join no network arc");
assert(networkTargets.includes("KR>US"), "strongest observed hub links the other observed markets: " + JSON.stringify(networkTargets));
assert(!networkTargets.includes("KR>DE"), "a hub pair already joined by a shared topic is not duplicated: " + JSON.stringify(networkTargets));
assert(!networkTargets.includes("KR>KR"), "hub never arcs to itself");
assert(arcs.focus.length === 0, "no focus arcs without a selection");

/* fallback: without cross_market_topics, identical trend topics across markets build the shared arcs */
const trendArcs = map.buildArcs({ points, trends: [
  { country_code: "US", topic: "Same Topic" }, { country_code: "DE", topic: "same   topic" },
  { country_code: "KR", topic: "Other" }, { country_code: "JP", topic: "Third Thing" }
], crossMarket: [], selectedRegion: "KR" });
assert(trendArcs.ambient.some(arc => arc.kind === "shared" && arc.from === "US" && arc.to === "DE"), "trend topics create shared arcs");
/* KR shares no topic -> falls back to observed-hub links, still never labelled shared */
const krFocus = trendArcs.focus.map(arc => `${arc.kind}:${arc.from}>${arc.to}`);
assert(krFocus.includes("observed:KR>US") && krFocus.includes("observed:KR>DE"), "KR focus falls back to observed hubs: " + JSON.stringify(krFocus));
assert(!trendArcs.focus.some(arc => arc.to === "JP" || arc.to === "BR"), "focus arcs stay on observed markets");

/* selection with a shared topic highlights only those partner arcs */
const selected = map.buildArcs({ points, crossMarket: [{ topic: "Shared AI Trend", regions: ["US", "DE", "KR"], market_count: 3 }], selectedRegion: "KR" });
const focusPairs = selected.focus.map(arc => `${arc.kind}:${arc.from}>${arc.to}`);
equal(focusPairs, ["focus:KR>DE"], "selected market's shared-topic focus arc");

/* selecting a non-configured country (centre only) draws observed-hub links to it */
const unconfigured = map.buildArcs({ points, extraPoints, crossMarket: [], selectedRegion: "CA" });
assert(unconfigured.focus.length === 3 && unconfigured.focus.every(arc => arc.from === "CA" && arc.kind === "observed"), "unconfigured country focus uses its centre: " + JSON.stringify(unconfigured.focus.map(a => a.from + ">" + a.to)));

/* a single observed market spawns no network arc */
const single = map.buildArcs({ points: [{ code: "KR", x: 855, y: 157, status: "observed", signals: 2 }], crossMarket: [], trends: [], selectedRegion: "" });
equal(single.ambient.length, 0, "one observed market has no arc");
equal(single.focus.length, 0, "no focus arc without selection");

/* ---------- sparkline geometry ---------- */
const spark = map.sparkline([1, 3, 2, 5, 4], 96, 28);
assert(!spark.empty, "sparkline has data");
assert(spark.line.startsWith("M") && spark.line.includes("L"), "sparkline path uses M/L commands");
assert(spark.area.endsWith("Z"), "sparkline area closes");
equal(spark.points.length, 5, "sparkline point count");
equal(spark.points[0][0], 0, "first point at x=0");
equal(spark.points[4][0], 96, "last point at x=width");
assert(spark.points[3][1] < spark.points[2][1], "higher value maps closer to the top");
assert(spark.last[0] === 96, "last marker at the final point");
const empty = map.sparkline([], 96, 28);
assert(empty.empty === true && empty.line === "", "empty sparkline");
const flat = map.sparkline([2, 2, 2], 96, 28);
assert(!flat.empty && flat.points.every(point => point[1] === flat.points[0][1]), "flat series stays on one level");

/* ---------- deterministic waveform peaks ---------- */
const peaksA = map.waveformPeaks("seed-1", 24);
const peaksB = map.waveformPeaks("seed-1", 24);
const peaksC = map.waveformPeaks("seed-2", 24);
equal(peaksA, peaksB, "waveform peaks are deterministic");
assert(peaksA.length === 24 && peaksA.every(value => value >= 0.14 && value <= 1), "waveform peaks stay inside 0.14..1");
assert(JSON.stringify(peaksA) !== JSON.stringify(peaksC), "different seeds give different peaks");

console.log("NEXUS_COMMAND_MAP: all checks passed");
