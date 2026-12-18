/* NEXUS Command Map — canvas dot-matrix world map, glowing arc network,
 * hub ripples and KPI sparklines for the Global Intelligence command centre.
 *
 * Pure geometry helpers (parsePathRings, pointInRing, buildLandDots, quadraticArc,
 * pointOnQuadratic, buildArcs, sparkline, waveformPeaks, countryCenters) run in
 * Node for unit checks. mountCanvas(..) is browser-only and needs a 2D canvas.
 */
(function (global) {
  "use strict";
  const VIEW_WIDTH = 1000;
  const VIEW_HEIGHT = 500;
  const DOT_STEP = 2.7;
  const NEON_PALETTE = [
    { core: "#5ff2d0", halo: "#22c39a", dot: [140, 255, 226] },
    { core: "#66ddff", halo: "#1f9fe0", dot: [122, 226, 255] },
    { core: "#7aa8ff", halo: "#2f63d8", dot: [140, 172, 255] },
    { core: "#b78bff", halo: "#7442e0", dot: [186, 150, 255] },
    { core: "#ff8fd6", halo: "#d639a3", dot: [255, 158, 214] }
  ];
  const neonColorFor = (code) => NEON_PALETTE[hashString(code) % NEON_PALETTE.length];

  /* ------------------------------------------------------------ geometry -- */
  function parsePathRings(d) {
    const rings = [];
    let ring = null;
    const tokens = String(d || "").match(/[MLZmlz]|-?\d*\.?\d+/g) || [];
    let i = 0;
    let command = "";
    while (i < tokens.length) {
      const token = tokens[i];
      if (/^[A-Za-z]$/.test(token)) { command = token; i += 1; continue; }
      const x = Number(tokens[i]);
      const y = Number(tokens[i + 1]);
      if (!Number.isFinite(x) || !Number.isFinite(y)) break;
      i += 2;
      if (command === "M" || command === "m") {
        ring = [[x, y]];
        rings.push(ring);
        command = command === "M" ? "L" : "l";
      } else if (command === "L" || command === "l") {
        if (!ring) { ring = [[x, y]]; rings.push(ring); } else ring.push([x, y]);
      } else if (command === "Z" || command === "z") {
        ring = null;
      }
    }
    return rings.filter((item) => item.length >= 3);
  }

  function pointInRing(x, y, ring) {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i, i += 1) {
      const xi = ring[i][0], yi = ring[i][1];
      const xj = ring[j][0], yj = ring[j][1];
      if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / ((yj - yi) || 1e-12) + xi)) inside = !inside;
    }
    return inside;
  }

  function pointInRings(x, y, rings) {
    let inside = false;
    for (let i = 0; i < rings.length; i += 1) if (pointInRing(x, y, rings[i])) inside = !inside;
    return inside;
  }

  function ringsBBox(rings) {
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const ring of rings) for (const point of ring) {
      if (point[0] < minX) minX = point[0];
      if (point[0] > maxX) maxX = point[0];
      if (point[1] < minY) minY = point[1];
      if (point[1] > maxY) maxY = point[1];
    }
    return [minX, minY, maxX, maxY];
  }

  const shapeCache = new Map();
  function countryShapes(countries) {
    return (Array.isArray(countries) ? countries : []).map((country) => {
      let shape = shapeCache.get(country.code + "\u0000" + (country.d || "").length);
      if (!shape || shape.d !== country.d) {
        const rings = parsePathRings(country.d);
        shape = { code: String(country.code || "").toUpperCase(), d: country.d, rings, bbox: rings.length ? ringsBBox(rings) : [0, 0, 0, 0] };
        if (country.d) shapeCache.set(country.code + "\u0000" + (country.d || "").length, shape);
      }
      return shape;
    }).filter((shape) => shape.rings.length);
  }

  /* Bounding-box centre (viewBox coordinates) for every country outline. Used as a
   * fallback anchor when a selected country has no configured market coordinate. */
  function countryCenters(countries) {
    const centers = {};
    countryShapes(countries).forEach((shape) => {
      const [minX, minY, maxX, maxY] = shape.bbox;
      centers[shape.code] = { code: shape.code, x: (minX + maxX) / 2, y: (minY + maxY) / 2 };
    });
    return centers;
  }

  /* Pure point-in-polygon land sampler (Node-tested fallback for the browser raster). */
  function buildLandDots(countries, step = DOT_STEP) {
    const shapes = countryShapes(countries);
    const dots = [];
    for (let y = step / 2; y < VIEW_HEIGHT; y += step) {
      for (let x = step / 2; x < VIEW_WIDTH; x += step) {
        for (let s = 0; s < shapes.length; s += 1) {
          const shape = shapes[s];
          const b = shape.bbox;
          if (x < b[0] || x > b[2] || y < b[1] || y > b[3]) continue;
          if (pointInRings(x, y, shape.rings)) { dots.push({ x, y, code: shape.code }); break; }
        }
      }
    }
    return dots;
  }

  /* Browser raster: fill every country path into a tiny mask canvas and keep the
   * land pixels as dot centres. Much faster than per-point polygon tests. */
  function rasterLandDots(countries, step = DOT_STEP) {
    if (typeof document === "undefined" || typeof Path2D === "undefined") return null;
    try {
      const cols = Math.ceil(VIEW_WIDTH / step);
      const rows = Math.ceil(VIEW_HEIGHT / step);
      const mask = document.createElement("canvas");
      mask.width = cols; mask.height = rows;
      const mctx = mask.getContext("2d", { willReadFrequently: true });
      if (!mctx) return null;
      mctx.scale(cols / VIEW_WIDTH, rows / VIEW_HEIGHT);
      mctx.fillStyle = "#fff";
      (Array.isArray(countries) ? countries : []).forEach((country) => {
        try { mctx.fill(new Path2D(country.d), "evenodd"); } catch (_) { /* skip malformed outline */ }
      });
      const pixels = mctx.getImageData(0, 0, cols, rows).data;
      const dots = [];
      for (let r = 0; r < rows; r += 1) {
        for (let c = 0; c < cols; c += 1) {
          if (pixels[(r * cols + c) * 4 + 3] > 96) dots.push({ x: (c + 0.5) * VIEW_WIDTH / cols, y: (r + 0.5) * VIEW_HEIGHT / rows });
        }
      }
      return dots;
    } catch (_) { return null; }
  }

  let landDotsCache = null;
  function landDots(countries, step = DOT_STEP) {
    if (landDotsCache && landDotsCache.step === step && landDotsCache.count === (countries || []).length) return landDotsCache.dots;
    const dots = rasterLandDots(countries, step) || buildLandDots(countries, step);
    landDotsCache = { step, count: (countries || []).length, dots };
    return dots;
  }

  /* Quadratic bezier arc with an upward (north) bow, like a great-circle link. */
  function quadraticArc(from, to, options = {}) {
    const dx = to.x - from.x, dy = to.y - from.y;
    const distance = Math.hypot(dx, dy) || 1;
    const curvature = Number.isFinite(options.curvature) ? options.curvature : 0.28;
    const lift = Math.max(16, Math.min(150, distance * curvature));
    let nx = -dy / distance, ny = dx / distance;
    if (ny > 0) { nx = -nx; ny = -ny; }
    return {
      from: { x: from.x, y: from.y }, to: { x: to.x, y: to.y },
      control: { x: (from.x + to.x) / 2 + nx * lift, y: (from.y + to.y) / 2 + ny * lift },
      distance
    };
  }

  function pointOnQuadratic(curve, t) {
    const u = 1 - t;
    return {
      x: u * u * curve.from.x + 2 * u * t * curve.control.x + t * t * curve.to.x,
      y: u * u * curve.from.y + 2 * u * t * curve.control.y + t * t * curve.to.y
    };
  }

  function normalizeTopic(value) { return String(value || "").trim().replace(/\s+/g, " ").toLowerCase(); }

  /* Arc network derived from observed data only:
   *  - "shared": markets that were observed with the same topic (cross_market_topics or
   *    identical trend topics across markets); never labelled as a causal route.
   *  - "network": the strongest observed hub linked to the other observed markets.
   *  - "focus": the selected market's shared-topic targets (or its observed-hub links
   *    when no shared topic exists for the selected market). */
  function buildArcs(options = {}) {
    const points = Array.isArray(options.points) ? options.points : [];
    const crossMarket = Array.isArray(options.crossMarket) ? options.crossMarket : [];
    const trends = Array.isArray(options.trends) ? options.trends : [];
    const selectedRegion = String(options.selectedRegion || "").toUpperCase();
    const extraPoints = options.extraPoints || {};
    const platformByTopic = options.platformByTopic || {};
    const pointByCode = new Map();
    points.forEach((point) => { if (point && point.code) pointByCode.set(String(point.code).toUpperCase(), point); });
    const resolve = (code) => pointByCode.get(String(code || "").toUpperCase()) || extraPoints[String(code || "").toUpperCase()] || null;

    const shared = new Map();
    const pairKey = (a, b) => (a < b ? a + "|" + b : b + "|" + a);
    const addPair = (a, b, meta) => {
      if (!a || !b || a === b) return;
      if (!resolve(a) || !resolve(b)) return;
      const key = pairKey(a, b);
      const previous = shared.get(key);
      if (previous) {
        if ((meta.weight || 1) > previous.weight) previous.weight = meta.weight || 1;
        if (meta.topic) previous.topics.add(meta.topic);
        if (!previous.platform && meta.topic && platformByTopic[normalizeTopic(meta.topic)]) previous.platform = platformByTopic[normalizeTopic(meta.topic)];
        return;
      }
      shared.set(key, { id: "shared:" + key, from: a, to: b, kind: "shared", weight: Number(meta.weight) || 1, topics: new Set(meta.topic ? [meta.topic] : []), platform: platformByTopic[normalizeTopic(meta.topic)] || null });
    };
    crossMarket.forEach((item) => {
      const codes = [...new Set((Array.isArray(item.regions) ? item.regions : [])
        .map((code) => String(code || "").toUpperCase()).filter((code) => resolve(code)))];
      const ordered = codes.slice().sort((a, b) => resolve(a).x - resolve(b).x);
      for (let i = 0; i < ordered.length - 1; i += 1) {
        addPair(ordered[i], ordered[i + 1], { topic: item.topic, weight: Number(item.market_count) || ordered.length });
      }
    });
    if (!shared.size && trends.length) {
      const byTopic = new Map();
      trends.forEach((trend) => {
        const code = String(trend.country_code || trend.region || "").toUpperCase();
        const topic = normalizeTopic(trend.topic);
        if (!code || !topic || !resolve(code)) return;
        if (!byTopic.has(topic)) byTopic.set(topic, new Set());
        byTopic.get(topic).add(code);
      });
      byTopic.forEach((regions, topic) => {
        if (regions.size < 2) return;
        const ordered = [...regions].sort((a, b) => resolve(a).x - resolve(b).x);
        for (let i = 0; i < ordered.length - 1; i += 1) addPair(ordered[i], ordered[i + 1], { topic, weight: regions.size });
      });
    }
    const ambient = [...shared.values()];

    const observed = points.filter((point) => point && point.status === "observed").slice()
      .sort((a, b) => (Number(b.signals) || 0) - (Number(a.signals) || 0) || String(a.code).localeCompare(String(b.code)));
    if (observed.length >= 2) {
      const hub = observed[0];
      observed.slice(1).forEach((target) => {
        const key = pairKey(hub.code, target.code);
        if (shared.has(key)) return;
        ambient.push({ id: "network:" + key, from: hub.code, to: target.code, kind: "network", weight: Math.max(1, Number(target.signals) || 1), topics: new Set() });
      });
    }

    const focus = [];
    if (selectedRegion && resolve(selectedRegion)) {
      const targets = new Map();
      shared.forEach((pair) => {
        if (pair.from === selectedRegion || pair.to === selectedRegion) {
          const other = pair.from === selectedRegion ? pair.to : pair.from;
          const weight = Number(pair.weight) || 1;
          if (!targets.has(other) || weight > targets.get(other).weight) targets.set(other, { weight, topic: [...pair.topics][0] || "" });
        }
      });
      targets.forEach((meta, code) => focus.push({ id: "focus:" + selectedRegion + ":" + code, from: selectedRegion, to: code, kind: "focus", weight: meta.weight, topic: meta.topic }));
      if (!focus.length) {
        observed.forEach((point) => {
          if (String(point.code).toUpperCase() === selectedRegion) return;
          focus.push({ id: "focus-observed:" + selectedRegion + ":" + point.code, from: selectedRegion, to: point.code, kind: "observed", weight: Math.max(1, Number(point.signals) || 1) });
        });
      }
    }
    return { ambient, focus };
  }

  /* -------------------------------------------------------- KPI sparkline -- */
  function sparkline(values, width = 96, height = 28) {
    const list = (Array.isArray(values) ? values : []).map((value) => Number(value)).filter((value) => Number.isFinite(value));
    if (!list.length) return { empty: true, line: "", area: "", points: [], last: null };
    const w = Number(width) || 96, h = Number(height) || 28, pad = 4;
    const max = Math.max(...list), min = Math.min(...list);
    const span = max - min || 1;
    const count = list.length;
    const x = (i) => count === 1 ? w / 2 : (i / (count - 1)) * w;
    const y = (v) => pad + (1 - (v - min) / span) * (h - pad * 2);
    const points = list.map((value, i) => [Number(x(i).toFixed(2)), Number(y(value).toFixed(2))]);
    const line = points.map((point, i) => (i ? "L" : "M") + point[0] + " " + point[1]).join(" ");
    const area = `${line} L${points[points.length - 1][0]} ${h} L${points[0][0]} ${h} Z`;
    return { empty: false, line, area, points, last: points[points.length - 1], min, max };
  }

  function hashString(value) {
    let hash = 2166136261;
    const text = String(value || "");
    for (let i = 0; i < text.length; i += 1) { hash ^= text.charCodeAt(i); hash = Math.imul(hash, 16777619); }
    return hash >>> 0;
  }

  /* Deterministic pseudo waveform peaks for draft audio clips. */
  function waveformPeaks(seed, count = 28) {
    let state = (typeof seed === "number" ? seed : hashString(seed)) >>> 0 || 1;
    const peaks = [];
    for (let i = 0; i < count; i += 1) {
      state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
      const envelope = 0.45 + 0.55 * Math.sin((i + 0.5) / count * Math.PI);
      peaks.push(Number(Math.min(1, Math.max(0.14, ((state % 1000) / 1000) * 0.6 + envelope * 0.55)).toFixed(2)));
    }
    return peaks;
  }

  /* ------------------------------------------------------------ rendering -- */
  const hexToRgba = (hex, alpha) => {
    const value = String(hex || "").replace("#", "");
    const full = value.length === 3 ? value.split("").map((c) => c + c).join("") : value;
    const num = parseInt(full || "000000", 16);
    return `rgba(${(num >> 16) & 255},${(num >> 8) & 255},${num & 255},${alpha})`;
  };

  function mountCanvas(canvas, options = {}) {
    if (!canvas || typeof canvas.getContext !== "function") return null;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    if (canvas.__nexusMapHandle && typeof canvas.__nexusMapHandle.dispose === "function") canvas.__nexusMapHandle.dispose();

    const state = {
      countries: options.countries || [],
      points: Array.isArray(options.points) ? options.points : [],
      crossMarket: Array.isArray(options.crossMarket) ? options.crossMarket : [],
      trends: Array.isArray(options.trends) ? options.trends : [],
      extraPoints: options.extraPoints || {},
      platformByTopic: options.platformByTopic || {},
      activeTopic: options.activeTopic || "",
      arcs: options.arcs || { ambient: [], focus: [] },
      selectedRegion: String(options.selectedRegion || "").toUpperCase()
    };
    const prefersReduced = typeof window !== "undefined" && typeof window.matchMedia === "function"
      && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let width = 0, height = 0, dpr = 1, unit = 1;
    let staticLayer = null;
    let raf = 0, disposed = false;
    const started = (typeof performance !== "undefined" ? performance.now() : Date.now());
    // The land dot matrix keeps a constant on-screen density: a larger canvas (for
    // example the expanded map overlay) samples the outlines more finely instead of
    // stretching the same dots apart and looking sparse.
    const dotStepFor = (pixelWidth) => {
      const ratio = VIEW_WIDTH / Math.max(1, pixelWidth);
      return Math.max(0.55, Math.min(2, DOT_STEP * ratio));
    };
    let dotStep = dotStepFor(0);
    let dots = landDots(state.countries, dotStep);
    const shapeByCode = new Map(countryShapes(state.countries).map((shape) => [shape.code, shape]));
    const pointByCode = new Map(state.points.map((point) => [String(point.code).toUpperCase(), point]));
    const resolvePoint = (code) => {
      const key = String(code || "").toUpperCase();
      return pointByCode.get(key) || state.extraPoints[key] || null;
    };
    const statusOf = (code) => String(options.statusByCode?.[String(code || "").toUpperCase()] || pointByCode.get(String(code || "").toUpperCase())?.status || "");

    const sx = (x) => (x / VIEW_WIDTH) * width;
    const sy = (y) => (y / VIEW_HEIGHT) * height;

    function dotStateFor(dot) {
      for (let i = 0; i < highlightCodes.length; i += 1) {
        const code = highlightCodes[i];
        const shape = shapeByCode.get(code);
        if (!shape) continue;
        const b = shape.bbox;
        if (dot.x < b[0] || dot.x > b[2] || dot.y < b[1] || dot.y > b[3]) continue;
        if (pointInRings(dot.x, dot.y, shape.rings)) return code;
      }
      return "";
    }
    let highlightCodes = [];

    function buildStatic() {
      staticLayer = document.createElement("canvas");
      staticLayer.width = Math.max(1, Math.round(width * dpr));
      staticLayer.height = Math.max(1, Math.round(height * dpr));
      const layer = staticLayer.getContext("2d");
      if (!layer) return;
      layer.setTransform(dpr, 0, 0, dpr, 0, 0);

      // Deep space ocean field behind the dot matrix.
      const ocean = layer.createRadialGradient(width * 0.5, height * 0.46, height * 0.05, width * 0.5, height * 0.5, width * 0.62);
      ocean.addColorStop(0, "#0b2742");
      ocean.addColorStop(0.55, "#071a2e");
      ocean.addColorStop(1, "#030912");
      layer.fillStyle = ocean;
      layer.fillRect(0, 0, width, height);

      // Two soft nebula sweeps (top-left cyan, right magenta-blue) for depth.
      const nebulaA = layer.createRadialGradient(width * 0.22, height * 0.18, 0, width * 0.22, height * 0.18, width * 0.34);
      nebulaA.addColorStop(0, "rgba(45,140,220,0.16)");
      nebulaA.addColorStop(1, "rgba(45,140,220,0)");
      layer.fillStyle = nebulaA; layer.fillRect(0, 0, width, height);
      const nebulaB = layer.createRadialGradient(width * 0.8, height * 0.3, 0, width * 0.8, height * 0.3, width * 0.3);
      nebulaB.addColorStop(0, "rgba(120,90,230,0.13)");
      nebulaB.addColorStop(1, "rgba(120,90,230,0)");
      layer.fillStyle = nebulaB; layer.fillRect(0, 0, width, height);

      // Far star field for the deep-space command-centre backdrop.
      for (let s = 0; s < 260; s += 1) {
        const h = hashString("star" + s);
        const px = ((h % 10000) / 10000) * width;
        const py = (((h >>> 13) % 10000) / 10000) * height * 0.94;
        const size = 0.4 + ((h >>> 7) % 10) / 22;
        layer.fillStyle = `rgba(${170 + (h % 60)},${210 + (h % 40)},255,${0.12 + ((h >>> 3) % 40) / 260})`;
        layer.beginPath(); layer.arc(px, py, size, 0, Math.PI * 2); layer.fill();
      }

      // Neon glow fields around each observed hub (emerald / cyan / blue / purple / magenta).
      const neonHubs = state.points
        .filter((point) => point && point.status === "observed")
        .map((point) => ({ ...point, neon: neonColorFor(point.code), radius: (15 + Math.min(12, (Number(point.signals) || 1) * 3)) }))
        .concat(state.selectedRegion && state.extraPoints[state.selectedRegion]
          ? [{ ...state.extraPoints[state.selectedRegion], code: state.selectedRegion, status: "observed", signals: 1, neon: neonColorFor(state.selectedRegion), radius: 20 }]
          : []);
      neonHubs.forEach((hub) => {
        const px = sx(hub.x), py = sy(hub.y);
        const r = Math.max(28, hub.radius * Math.max(0.6, unit));
        const glow = layer.createRadialGradient(px, py, 0, px, py, r);
        glow.addColorStop(0, hexToRgba(hub.neon.core, 0.22));
        glow.addColorStop(0.35, hexToRgba(hub.neon.halo, 0.1));
        glow.addColorStop(0.72, hexToRgba(hub.neon.halo, 0.03));
        glow.addColorStop(1, hexToRgba(hub.neon.halo, 0));
        layer.fillStyle = glow;
        layer.beginPath(); layer.arc(px, py, r, 0, Math.PI * 2); layer.fill();
      });

      // Land dot matrix.
      const radius = Math.max(1, Math.min(1.75, unit * 1.75));
      const neonForDot = (dot) => {
        for (let h = 0; h < neonHubs.length; h += 1) {
          const hub = neonHubs[h];
          const distance = Math.hypot(dot.x - hub.x, dot.y - hub.y);
          if (distance < hub.radius * 0.85) return { neon: hub.neon, strength: 1 - distance / (hub.radius * 0.85) };
        }
        return null;
      };
      for (let i = 0; i < dots.length; i += 1) {
        const dot = dots[i];
        const px = sx(dot.x), py = sy(dot.y);
        let color = "rgba(104,212,255,";
        let alpha = 0.7 + ((i * 2654435761 >>> 0) % 100) / 100 * 0.3;
        let code = "";
        if (highlightCodes.length) {
          code = dotStateFor(dot);
          if (code) {
            const status = code === state.selectedRegion ? "selected" : statusOf(code);
            if (status === "selected") { color = "rgba(226,252,255,"; alpha = 0.98; }
            else if (status === "observed") { color = "rgba(150,255,236,"; alpha = 0.9; }
            else if (status === "stale_only") { color = "rgba(246,204,126,"; alpha = 0.86; }
            else if (status === "source_failed") { color = "rgba(255,142,160,"; alpha = 0.86; }
            else if (status === "scanned_no_signals") { color = "rgba(150,208,255,"; alpha = 0.78; }
            else { color = "rgba(120,196,255,"; alpha = 0.7; }
          }
        }
        const tinted = !code && neonForDot(dot);
        if (tinted) {
          const [r, g, b] = tinted.neon.dot;
          color = `rgba(${r},${g},${b},`;
          alpha = Math.min(1, alpha + 0.12 + tinted.strength * 0.26);
        }
        layer.fillStyle = color + alpha.toFixed(2) + ")";
        layer.beginPath();
        layer.arc(px, py, tinted ? radius * (1 + tinted.strength * 0.1) : radius, 0, Math.PI * 2);
        layer.fill();
        if (alpha > 0.86 || tinted) {
          layer.fillStyle = color + (tinted ? "0.16)" : "0.09)");
          layer.beginPath();
          layer.arc(px, py, tinted ? radius * 2.2 : radius * 1.9, 0, Math.PI * 2);
          layer.fill();
        }
      }

      // A faint horizon glow along the bottom edge, echoing the hologram reference.
      const horizon = layer.createLinearGradient(0, height * 0.78, 0, height);
      horizon.addColorStop(0, "rgba(60,140,220,0)");
      horizon.addColorStop(1, "rgba(70,150,235,0.14)");
      layer.fillStyle = horizon;
      layer.fillRect(0, height * 0.78, width, height * 0.22);
    }

    function ensureSize() {
      const rect = canvas.getBoundingClientRect();
      const cssW = Math.max(1, Math.round(rect.width || canvas.clientWidth || 0));
      const cssH = Math.max(1, Math.round(rect.height || canvas.clientHeight || 0));
      const nextDpr = Math.min(2, (typeof window !== "undefined" && window.devicePixelRatio) || 1);
      if (cssW === width && cssH === height && nextDpr === dpr && staticLayer) return false;
      width = cssW; height = cssH; dpr = nextDpr; unit = width / VIEW_WIDTH;
      canvas.width = Math.max(1, Math.round(width * dpr));
      canvas.height = Math.max(1, Math.round(height * dpr));
      const nextStep = dotStepFor(width);
      if (Math.abs(nextStep - dotStep) > 0.02) {
        dotStep = nextStep;
        dots = landDots(state.countries, dotStep);
      }
      // Rebuild the highlight list only for codes that have a country outline.
      const codes = new Set();
      state.points.forEach((point) => { if (["observed", "stale_only", "source_failed", "scanned_no_signals"].includes(point.status)) codes.add(String(point.code).toUpperCase()); });
      if (state.selectedRegion) codes.add(state.selectedRegion);
      highlightCodes = [...codes].filter((code) => shapeByCode.has(code));
      buildStatic();
      return true;
    }

    function strokeArc(arc, time, focus) {
      const dimmed = Boolean(state.activeTopic) && !focus && !(arc.topics && typeof arc.topics.has === "function" && arc.topics.has(state.activeTopic));
      const from = resolvePoint(arc.from);
      const to = resolvePoint(arc.to);
      if (!from || !to) return;
      const curve = quadraticArc(from, to, { curvature: arc.kind === "network" ? 0.22 : arc.kind === "focus" ? 0.32 : 0.28 });
      const x1 = sx(curve.from.x), y1 = sy(curve.from.y);
      const cx = sx(curve.control.x), cy = sy(curve.control.y);
      const x2 = sx(curve.to.x), y2 = sy(curve.to.y);

      const gradient = ctx.createLinearGradient(x1, y1, x2, y2);
      if (focus) {
        gradient.addColorStop(0, "rgba(255,228,170,1)");
        gradient.addColorStop(0.5, "rgba(255,186,96,1)");
        gradient.addColorStop(1, "rgba(255,224,160,0.98)");
      } else if (arc.kind === "network") {
        gradient.addColorStop(0, "rgba(128,162,255,0.68)");
        gradient.addColorStop(1, "rgba(96,206,255,0.66)");
      } else if (arc.platform && arc.platform.color) {
        gradient.addColorStop(0, hexToRgba(arc.platform.color, 0.9));
        gradient.addColorStop(0.5, hexToRgba(arc.platform.color, 0.75));
        gradient.addColorStop(1, hexToRgba(arc.platform.color, 0.9));
      } else {
        gradient.addColorStop(0, "rgba(110,222,255,0.86)");
        gradient.addColorStop(0.5, "rgba(146,196,255,0.8)");
        gradient.addColorStop(1, "rgba(176,166,255,0.8)");
      }
      const path = new Path2D();
      path.moveTo(x1, y1);
      path.quadraticCurveTo(cx, cy, x2, y2);
      ctx.save();
      ctx.lineCap = "round";
      if (dimmed) ctx.globalAlpha = 0.12;
      // Layered halo → mid glow → bright core gives the reference's neon arc light.
      ctx.strokeStyle = focus ? "rgba(255,178,88,0.30)" : (arc.kind === "network" ? "rgba(120,150,255,0.20)" : "rgba(90,205,255,0.28)");
      ctx.lineWidth = focus ? Math.max(7, unit * 8.5) : Math.max(4, unit * 5.2);
      ctx.stroke(path);
      ctx.strokeStyle = focus ? "rgba(255,196,120,0.55)" : (arc.kind === "network" ? "rgba(140,170,255,0.42)" : "rgba(120,225,255,0.5)");
      ctx.lineWidth = focus ? Math.max(3.4, unit * 4.2) : Math.max(2.2, unit * 2.6);
      ctx.stroke(path);
      ctx.strokeStyle = gradient;
      ctx.lineWidth = focus ? Math.max(2, unit * 2.6) : arc.kind === "network" ? Math.max(1.3, unit * 1.4) : Math.max(1.6, unit * 1.8);
      ctx.shadowColor = focus ? "rgba(255,176,84,1)" : "rgba(80,205,255,0.9)";
      ctx.shadowBlur = focus ? 22 : 13;
      ctx.globalAlpha = 1;
      ctx.stroke(path);
      ctx.restore();
      if (dimmed) return;

      // Endpoint nodes: a bright bead at both ends of every arc.
      [ { x: x1, y: y1, alpha: 0.75 }, { x: x2, y: y2, alpha: focus ? 1 : 0.85 } ].forEach((node) => {
        const bead = ctx.createRadialGradient(node.x, node.y, 0, node.x, node.y, Math.max(4, unit * 6));
        bead.addColorStop(0, focus ? "rgba(255,244,220,0.95)" : "rgba(232,252,255,0.9)");
        bead.addColorStop(0.45, focus ? "rgba(255,186,96,0.5)" : "rgba(110,220,255,0.45)");
        bead.addColorStop(1, focus ? "rgba(255,186,96,0)" : "rgba(110,220,255,0)");
        ctx.fillStyle = bead;
        ctx.beginPath(); ctx.arc(node.x, node.y, Math.max(4, unit * 6), 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = `rgba(255,255,255,${node.alpha})`;
        ctx.beginPath(); ctx.arc(node.x, node.y, Math.max(1.2, unit * 1.6), 0, Math.PI * 2); ctx.fill();
      });

      // Flowing pulse particles along the bezier.
      const speed = focus ? 0.46 : 0.26;
      const particles = focus ? 5 : 4;
      const offset = (hashString(arc.id || arc.from + arc.to) % 1000) / 1000;
      const colors = focus ? ["#fff5de", "#ffe0a6", "#ffbe6a"] : ["#f0fcff", "#9fe9ff", "#7cc0ff"];
      for (let p = 0; p < particles; p += 1) {
        const t = ((time * speed + offset + p / particles) % 1 + 1) % 1;
        for (let tail = 9; tail >= 0; tail -= 1) {
          const tt = t - tail * (focus ? 0.013 : 0.009);
          if (tt < 0 || tt > 1) continue;
          const point = pointOnQuadratic(curve, tt);
          const px = sx(point.x), py = sy(point.y);
          const fade = tail === 0 ? 1 : 1 - tail / 10;
          const r = (tail === 0 ? (focus ? 3.8 : 2.8) : (focus ? 2.6 : 1.8) * fade) * Math.max(0.75, unit * 1.2);
          ctx.beginPath();
          ctx.fillStyle = hexToRgba(colors[tail % colors.length], (focus ? 1 : 0.9) * fade);
          ctx.shadowColor = focus ? "#ffb45c" : "#59d8ff";
          ctx.shadowBlur = tail === 0 ? (focus ? 18 : 10) : 0;
          ctx.arc(px, py, r, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.shadowBlur = 0;

      // Target endpoint ring for the selected market's spread arcs.
      if (focus) {
        const ring = 3 + Math.sin(time * 3 + (hashString(arc.to) % 10)) * 1.2;
        ctx.beginPath();
        ctx.strokeStyle = "rgba(255,214,140,0.95)";
        ctx.lineWidth = Math.max(1.4, unit * 1.8);
        ctx.arc(x2, y2, Math.max(4, unit * 5.5) + ring, 0, Math.PI * 2);
        ctx.stroke();
      }
    }

    function drawHub(point, time) {
      const px = sx(point.x), py = sy(point.y);
      const selected = String(point.code).toUpperCase() === state.selectedRegion;
      const observed = point.status === "observed";
      if (!selected && !observed) return;
      const signals = Math.max(1, Number(point.signals) || 1);
      const base = (selected ? 34 : 22 + Math.min(12, signals * 2.5)) * Math.max(0.7, unit);
      const color = selected ? "#7fe9ff" : "#ffb45c";

      const glow = ctx.createRadialGradient(px, py, 0, px, py, base * 1.9);
      glow.addColorStop(0, hexToRgba(color, selected ? 0.5 : 0.42));
      glow.addColorStop(0.45, hexToRgba(color, 0.16));
      glow.addColorStop(1, hexToRgba(color, 0));
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.arc(px, py, base * 1.9, 0, Math.PI * 2);
      ctx.fill();

      const rings = selected ? 4 : 3;
      for (let k = 0; k < rings; k += 1) {
        const phase = ((time * (selected ? 0.5 : 0.34) + k / rings + (hashString(point.code) % 90) / 90) % 1 + 1) % 1;
        const radius = base * (0.28 + phase * 1.7);
        ctx.beginPath();
        ctx.strokeStyle = hexToRgba(color, (1 - phase) * (selected ? 0.9 : 0.68));
        ctx.lineWidth = Math.max(1, unit * (selected ? 1.8 : 1.3));
        ctx.arc(px, py, radius, 0, Math.PI * 2);
        ctx.stroke();
      }
      // Core dot.
      ctx.beginPath();
      ctx.fillStyle = selected ? "#f2fdff" : "#ffe9cc";
      ctx.shadowColor = color;
      ctx.shadowBlur = selected ? 20 : 14;
      ctx.arc(px, py, Math.max(2, unit * (selected ? 3.4 : 2.6)), 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;

      // Vertical light beam above observed hubs (hologram reference accent).
      if (!prefersReduced) {
        const beamHeight = (selected ? 44 : 24 + Math.min(18, signals * 3)) * Math.max(0.7, unit);
        const beam = ctx.createLinearGradient(px, py, px, py - beamHeight);
        beam.addColorStop(0, hexToRgba(color, 0.5));
        beam.addColorStop(1, hexToRgba(color, 0));
        ctx.strokeStyle = beam;
        ctx.lineWidth = Math.max(1, unit * 1.2);
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px, py - beamHeight);
        ctx.stroke();
      }
    }

    function paint(time) {
      if (!staticLayer) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);
      ctx.drawImage(staticLayer, 0, 0, width, height);

      // Ambient network arcs, then the selected market's highlighted spread arcs.
      const ambient = state.arcs.ambient || [];
      const focus = state.arcs.focus || [];
      ambient.forEach((arc) => strokeArc(arc, time, false));
      focus.forEach((arc) => strokeArc(arc, time, true));

      state.points.forEach((point) => drawHub(point, time));
      // Selected country that is not a configured market: still glow at its centre.
      if (state.selectedRegion && !pointByCode.has(state.selectedRegion) && state.extraPoints[state.selectedRegion]) {
        const center = state.extraPoints[state.selectedRegion];
        drawHub({ code: state.selectedRegion, x: center.x, y: center.y, status: "observed", signals: 1 }, time);
      }
    }

    function frame(now) {
      if (disposed || !canvas.isConnected) { stop(); return; }
      paint((now - started) / 1000);
      if (!prefersReduced) raf = window.requestAnimationFrame(frame);
    }
    function stop() {
      disposed = true;
      if (raf) window.cancelAnimationFrame(raf);
      raf = 0;
    }

    ensureSize();
    if (prefersReduced) paint(0); else raf = window.requestAnimationFrame(frame);

    let resizeObserver = null;
    if (typeof ResizeObserver !== "undefined") {
      resizeObserver = new ResizeObserver(() => {
        if (disposed) return;
        if (ensureSize() && prefersReduced) paint(0);
      });
      try { resizeObserver.observe(canvas); } catch (_) {}
    }

    const handle = {
      dispose() {
        stop();
        try { resizeObserver?.disconnect(); } catch (_) {}
      },
      getState() {
        return { dotCount: dots.length, width, height, selectedRegion: state.selectedRegion, activeTopic: state.activeTopic || "", ambientArcs: state.arcs.ambient || [], focusArcs: state.arcs.focus || [], reducedMotion: prefersReduced };
      },
      setTopic(topicKey) {
        state.activeTopic = String(topicKey || "");
        paint();
      },
      /* Re-render at the current element size (used when the map is expanded to the
         viewport): keep the selection and topics, rebuild the static dot layer. */
      resize() {
        width = 0;
        ensureSize();
        paint(0);
      },
      select(code) {
        state.selectedRegion = String(code || "").toUpperCase();
        state.arcs = buildArcs({ points: state.points, crossMarket: state.crossMarket, trends: state.trends, selectedRegion: state.selectedRegion, extraPoints: state.extraPoints, platformByTopic: state.platformByTopic });
        const previousWidth = width;
        width = 0; // force highlight list + static layer rebuild
        ensureSize();
        if (prefersReduced) paint(0);
      }
    };
    canvas.__nexusMapHandle = handle;
    return handle;
  }

  const api = {
    VIEW_WIDTH, VIEW_HEIGHT, DOT_STEP,
    parsePathRings, pointInRing, pointInRings, ringsBBox, countryShapes, countryCenters,
    buildLandDots, rasterLandDots, quadraticArc, pointOnQuadratic, buildArcs,
    sparkline, waveformPeaks, mountCanvas
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) global.NEXUS_COMMAND_MAP = api;
})(typeof window !== "undefined" ? window : (typeof globalThis !== "undefined" ? globalThis : this));
