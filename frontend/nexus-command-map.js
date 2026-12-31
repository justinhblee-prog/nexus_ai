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

  /* Land-tint anchors sampled from the approved artwork: a warm pale-green over North
   * America, cyan over South America, teal over Africa, violet over Europe/Middle East
   * and Oceania, cyan over East Asia. The anchor colours come from the active theme
   * palette (--ngi-map-tint-*), so a theme switch recolours the particles instead of
   * leaving the same navy plate under every theme. */
  const REGION_TINT_ANCHORS = [
    { x: 225, y: 170, key: "warm" },
    { x: 175, y: 300, key: "cool" },
    { x: 335, y: 355, key: "cyan" },
    { x: 520, y: 125, key: "mint" },
    { x: 600, y: 105, key: "violet" },
    { x: 545, y: 265, key: "cool" },
    { x: 655, y: 205, key: "violet" },
    { x: 800, y: 175, key: "cyan" },
    { x: 855, y: 365, key: "violet" }
  ];
  function hexToRgbTuple(hex, fallback) {
    const value = String(hex || "").replace("#", "");
    const full = value.length === 3 ? value.split("").map((c) => c + c).join("") : value;
    if (!/^[0-9a-fA-F]{6}$/.test(full)) return (fallback || [116, 176, 226]).slice();
    const num = parseInt(full, 16);
    return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
  }
  function landTint(x, y, palette) {
    const p = palette || DEFAULT_PALETTE;
    const tints = p.tints || DEFAULT_PALETTE.tints;
    let r = 0, g = 0, b = 0, total = 0;
    for (let i = 0; i < REGION_TINT_ANCHORS.length; i += 1) {
      const anchor = REGION_TINT_ANCHORS[i];
      const distance = Math.hypot(x - anchor.x, y - anchor.y);
      if (distance > 300) continue;
      const weight = Math.pow(1 - distance / 300, 2);
      const color = hexToRgbTuple(tints[anchor.key], hexToRgbTuple(p.land2));
      r += color[0] * weight; g += color[1] * weight; b += color[2] * weight;
      total += weight;
    }
    const base = hexToRgbTuple(p.dot, hexToRgbTuple(p.land2));
    if (!total) return base;
    // Most of the particle colour comes from the anchor; the theme's dot colour and
    // continent gradient keep the field tied to the palette at the edges.
    const anchorMix = p.isLight ? 0.55 : 0.6, baseMix = 1 - anchorMix;
    return [
      Math.round((r / total) * anchorMix + base[0] * baseMix),
      Math.round((g / total) * anchorMix + base[1] * baseMix),
      Math.round((b / total) * anchorMix + base[2] * baseMix)
    ];
  }

  /* --------------------------------------------------- theme palette -- */
  /* Every colour of the map skin is a CSS variable on #global-intelligence-root
   * (frontend/global-intelligence.css), so each NEXUS visual theme repaints the
   * ocean, continents, particles, arcs, labels and controls together. The canvas
   * reads the computed variables instead of keeping its own hard-coded navy, which
   * is what left a dark map plate under the light theme. */
  const THEME_PALETTE_VARS = {
    ocean1: "--ngi-map-ocean-1",
    ocean2: "--ngi-map-ocean-2",
    ocean3: "--ngi-map-ocean-3",
    nebulaA: "--ngi-map-nebula-a",
    nebulaB: "--ngi-map-nebula-b",
    land1: "--ngi-map-land-1",
    land2: "--ngi-map-land-2",
    land3: "--ngi-map-land-3",
    landGlow: "--ngi-map-land-glow",
    coast: "--ngi-map-coast",
    dot: "--ngi-map-dot",
    hub: "--ngi-map-hub",
    hubCore: "--ngi-map-hub-core",
    arcA: "--ngi-map-arc-a",
    arcB: "--ngi-map-arc-b",
    arcNetwork: "--ngi-map-arc-network",
    arcFocus: "--ngi-map-arc-focus",
    arcFocus2: "--ngi-map-arc-focus-2",
    tintMint: "--ngi-map-tint-mint",
    tintCool: "--ngi-map-tint-cool",
    tintCyan: "--ngi-map-tint-cyan",
    tintViolet: "--ngi-map-tint-violet",
    tintWarm: "--ngi-map-tint-warm"
  };
  const DEFAULT_PALETTE = {
    ocean1: "#0b2a44", ocean2: "#06182a", ocean3: "#030d18",
    nebulaA: "#2678c8", nebulaB: "#6e50dc", starAlpha: 0.55,
    land1: "#7dffd2", land2: "#25b9a4", land3: "#0e7f8f",
    landAlpha: 0.52, landGlow: "#39f0c6", coast: "#b8ffe9",
    dot: "#c8fff2", dotAlpha: 0.5,
    hub: "#5ff2d0", hubCore: "#ffe9cc",
    arcA: "#6ee0ff", arcB: "#a8bcff", arcNetwork: "#8fa8ff",
    arcFocus: "#ffb45c", arcFocus2: "#ffe0a6",
    tints: { mint: "#7cffcd", cool: "#4ef0e8", cyan: "#56bef0", violet: "#b496ff", warm: "#dcf59b" },
    isLight: false, themeId: "deep-blue", source: "default"
  };
  const clampUnit = (value, fallback) => {
    const num = Number(value);
    return Number.isFinite(num) ? Math.max(0, Math.min(1, num)) : fallback;
  };
  const relativeLuminance = (hex) => {
    const [r, g, b] = hexToRgbTuple(hex, [0, 0, 0]).map((channel) => {
      const value = channel / 255;
      return value <= 0.03928 ? value / 12.92 : Math.pow((value + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  /* Builds a palette from any CSS-variable reader. Missing variables fall back to
   * the deep-blue defaults so the map still paints when CSS has not loaded yet. */
  function readPalette(getVar, themeId) {
    const reader = typeof getVar === "function" ? getVar : () => "";
    const palette = {
      tints: { ...DEFAULT_PALETTE.tints },
      isLight: false,
      themeId: String(themeId || DEFAULT_PALETTE.themeId),
      source: "css"
    };
    Object.keys(THEME_PALETTE_VARS).forEach((key) => {
      const value = String(reader(THEME_PALETTE_VARS[key]) || "").trim();
      if (key.startsWith("tint")) palette.tints[key.slice(4).toLowerCase()] = value || DEFAULT_PALETTE.tints[key.slice(4).toLowerCase()];
      else palette[key] = value || DEFAULT_PALETTE[key];
    });
    palette.landAlpha = clampUnit(reader("--ngi-map-land-alpha"), DEFAULT_PALETTE.landAlpha);
    palette.dotAlpha = clampUnit(reader("--ngi-map-dot-alpha"), DEFAULT_PALETTE.dotAlpha);
    palette.starAlpha = clampUnit(reader("--ngi-map-star-alpha"), DEFAULT_PALETTE.starAlpha);
    palette.isLight = relativeLuminance(palette.ocean3) > 0.45;
    return palette;
  }
  function currentThemeId(doc) {
    const root = doc && doc.documentElement;
    if (!root) return DEFAULT_PALETTE.themeId;
    const theme = (root.dataset && root.dataset.nexusTheme) || (root.dataset && root.dataset.theme) || "";
    return String(theme || DEFAULT_PALETTE.themeId);
  }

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

  /* Bounding-box centre (viewBox coordinates) for every country outline. */
  function countryCenters(countries) {
    const centers = {};
    countryShapes(countries).forEach((shape) => {
      const [minX, minY, maxX, maxY] = shape.bbox;
      centers[shape.code] = { code: shape.code, x: (minX + maxX) / 2, y: (minY + maxY) / 2 };
    });
    return centers;
  }

  /* Interior anchor (viewBox coordinates) for every country outline: the medoid of
   * the largest ring's interior samples. A bounding-box centre drifts outside real
   * shapes (Alaska pulls the US box west, the Sahara pulls Egypt's south), which made
   * a market marker look like it pointed at a neighbouring country. Used as the
   * fallback anchor for countries without a configured market coordinate. */
  function countryAnchors(countries) {
    const anchors = {};
    countryShapes(countries).forEach((shape) => {
      const [minX, minY, maxX, maxY] = shape.bbox;
      let bestRing = null, bestArea = 0;
      shape.rings.forEach((ring) => {
        let area = 0;
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i, i += 1) area += ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1];
        area = Math.abs(area / 2);
        if (area > bestArea) { bestArea = area; bestRing = ring; }
      });
      if (!bestRing || bestArea <= 0.02) {
        anchors[shape.code] = { code: shape.code, x: (minX + maxX) / 2, y: (minY + maxY) / 2 };
        return;
      }
      const xs = bestRing.map((point) => point[0]), ys = bestRing.map((point) => point[1]);
      const rMinX = Math.min(...xs), rMaxX = Math.max(...xs), rMinY = Math.min(...ys), rMaxY = Math.max(...ys);
      const interior = [];
      const sample = (step) => {
        for (let y = rMinY + step / 2; y < rMaxY; y += step) {
          for (let x = rMinX + step / 2; x < rMaxX; x += step) {
            if (pointInRing(x, y, bestRing)) interior.push([x, y]);
          }
        }
      };
      sample(Math.max(0.15, Math.min(3, Math.min(rMaxX - rMinX, rMaxY - rMinY) / 14)));
      if (!interior.length) sample(0.08);
      let center;
      if (interior.length) {
        const meanX = interior.reduce((sum, point) => sum + point[0], 0) / interior.length;
        const meanY = interior.reduce((sum, point) => sum + point[1], 0) / interior.length;
        let bestPoint = interior[0], bestDistance = Infinity;
        interior.forEach((point) => {
          const distance = Math.hypot(point[0] - meanX, point[1] - meanY);
          if (distance < bestDistance) { bestDistance = distance; bestPoint = point; }
        });
        center = { x: bestPoint[0], y: bestPoint[1] };
      } else if (bestArea > 20) {
        center = { x: (rMinX + rMaxX) / 2, y: (rMinY + rMaxY) / 2 };
      } else {
        center = { x: bestRing.reduce((sum, point) => sum + point[0], 0) / bestRing.length, y: bestRing.reduce((sum, point) => sum + point[1], 0) / bestRing.length };
      }
      anchors[shape.code] = { code: shape.code, x: center.x, y: center.y };
    });
    return anchors;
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

  /* ------------------------------------------------------------ in/out flows --
   * Set by nexus-flow-map.js through handle.setFlows({arcs, nodes}). While flows are set they
   * replace the shared-topic arcs on BOTH the flat map and the globe.
   *  - one line shows both meanings: orange where it leaves, blue where it arrives
   *  - the ring around a country shows 들어옴 / 나감 / 동시에 / 여기만 at once
   * An arc is the order in which charts first showed the topic, never proof of movement. */
  const FLOW_LIGHT = { in: "#0878b8", out: "#d05a08", same: "#7a5fd3", only: "#8f8aa8", ink: "#1c1833", plate: "#ffffff" };
  const FLOW_DARK = { in: "#62cdf5", out: "#ffa552", same: "#c9bcff", only: "#7f93a8", ink: "#f2f7fb", plate: "#0c1a2a" };
  const flowColors = (palette) => (palette && palette.isLight ? FLOW_LIGHT : FLOW_DARK);
  /* A→B and B→A bend differently, so two opposite flows never hide each other. */
  const flowCurvature = (from, to) => (from.x <= to.x ? 0.22 : 0.36);
  function flowGradient(ctx, a, b, colors, same) {
    if (same) return colors.same;
    const gradient = ctx.createLinearGradient(a.x, a.y, b.x, b.y);
    gradient.addColorStop(0.12, colors.out);
    gradient.addColorStop(0.88, colors.in);
    return gradient;
  }
  function drawFlowLine(ctx, pts, arc, time, colors, reduced) {
    if (pts.length < 2) return;
    const a = pts[0], b = pts[pts.length - 1], n = Math.max(1, Number(arc.topicCount) || 1);
    ctx.save();
    ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.shadowBlur = 0;
    ctx.globalAlpha = arc.dim ? 0.1 : (arc.same ? 0.6 : 0.95);
    ctx.strokeStyle = flowGradient(ctx, a, b, colors, arc.same);
    ctx.lineWidth = arc.same ? 1.1 : 1.3 + Math.min(3.2, (n - 1) * 0.55);
    if (arc.same) ctx.setLineDash([1, 5]);
    ctx.beginPath(); ctx.moveTo(a.x, a.y);
    pts.slice(1).forEach((point) => ctx.lineTo(point.x, point.y));
    ctx.stroke();
    if (!arc.same) {
      const back = pts[Math.max(0, pts.length - 3)], angle = Math.atan2(b.y - back.y, b.x - back.x), size = 7 + Math.min(4, n);
      ctx.fillStyle = colors.in;
      ctx.beginPath(); ctx.moveTo(b.x, b.y);
      ctx.lineTo(b.x - size * Math.cos(angle - 0.42), b.y - size * Math.sin(angle - 0.42));
      ctx.lineTo(b.x - size * Math.cos(angle + 0.42), b.y - size * Math.sin(angle + 0.42));
      ctx.closePath(); ctx.fill();
      if (!reduced && !arc.dim) {
        const phase = ((time * 0.3 + (hashString(arc.id) % 100) / 100) % 1 + 1) % 1;
        const point = pts[Math.min(pts.length - 1, Math.round(phase * (pts.length - 1)))];
        ctx.fillStyle = "#ffffff"; ctx.strokeStyle = phase < 0.5 ? colors.out : colors.in; ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.arc(point.x, point.y, 2.6, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      }
    }
    ctx.restore();
  }
  /* Neighbouring countries (Europe above all) are pushed apart until no ring covers another; a thin
     lead line keeps each ring tied to its real place. Zooming in brings the rings back home. */
  function spreadFlowNodes(nodes, locate, size) {
    const list = Object.keys(nodes || {}).map((code) => {
      const at = locate(code);
      return at ? { code, r: nodes[code].radius || 8, x: at.x, y: at.y, home: at, visible: at.visible !== false } : null;
    }).filter(Boolean);
    const live = list.filter((node) => node.visible);
    for (let round = 0; round < 70; round += 1) {
      let moved = false;
      for (let i = 0; i < live.length; i += 1) for (let j = i + 1; j < live.length; j += 1) {
        const a = live[i], b = live[j], need = a.r + b.r + 7;
        let dx = b.x - a.x, dy = b.y - a.y, gap = Math.hypot(dx, dy);
        if (gap >= need) continue;
        if (gap < 0.01) { dx = (hashString(a.code + b.code) % 7) - 3 || 1; dy = 1; gap = Math.hypot(dx, dy); }
        const push = (need - gap) / 2 + 0.05, total = a.r + b.r;
        a.x -= dx / gap * push * 2 * b.r / total; a.y -= dy / gap * push * 2 * b.r / total;
        b.x += dx / gap * push * 2 * a.r / total; b.y += dy / gap * push * 2 * a.r / total;
        moved = true;
      }
      if (size) live.forEach((node) => {
        if (node.home.x < 0 || node.home.y < 0 || node.home.x > size.width || node.home.y > size.height) return;
        node.x = Math.max(node.r + 4, Math.min(size.width - node.r - 4, node.x)); node.y = Math.max(node.r + 4, Math.min(size.height - node.r - 4, node.y));
      });
      if (!moved) break;
    }
    const out = {}; list.forEach((node) => { out[node.code] = node; }); return out;
  }
  function drawFlowLeads(ctx, spots, colors) {
    ctx.save(); ctx.strokeStyle = colors.ink; ctx.fillStyle = colors.ink; ctx.globalAlpha = 0.4; ctx.lineWidth = 1;
    Object.values(spots).forEach((node) => {
      if (!node.visible || Math.hypot(node.x - node.home.x, node.y - node.home.y) < node.r * 0.7) return;
      ctx.beginPath(); ctx.moveTo(node.home.x, node.home.y); ctx.lineTo(node.x, node.y); ctx.stroke();
      ctx.beginPath(); ctx.arc(node.home.x, node.home.y, 2, 0, Math.PI * 2); ctx.fill();
    });
    ctx.restore();
  }
  /* Rings first, then labels: the most important countries keep their label, the rest get theirs back when zoomed in. */
  function drawFlowNodes(ctx, nodes, locate, colors, size) {
    const placed = [], drawn = [];
    const list = Object.keys(nodes || {}).map((code) => ({ code, ...nodes[code], at: locate(code) }))
      .filter((node) => node.at && node.at.visible !== false && node.at.x > -20 && node.at.y > -20 && node.at.x < size.width + 20 && node.at.y < size.height + 20)
      .sort((a, b) => (b.rank || 0) - (a.rank || 0));
    ctx.save(); ctx.shadowBlur = 0;
    list.slice().reverse().forEach((node) => {
      const total = (node.in || 0) + (node.out || 0) + (node.same || 0) + (node.only || 0), radius = node.radius || 8, width = Math.max(2.5, radius * 0.26);
      ctx.globalAlpha = node.dim ? 0.35 : 1;
      ctx.fillStyle = node.hot ? "#d02f4a" : colors.plate;
      ctx.beginPath(); ctx.arc(node.at.x, node.at.y, radius, 0, Math.PI * 2); ctx.fill();
      ctx.lineWidth = width; ctx.lineCap = "butt";
      let start = -Math.PI / 2;
      [["in", colors.in], ["out", colors.out], ["same", colors.same], ["only", colors.only]].forEach(([key, color]) => {
        const share = total ? (node[key] || 0) / total : (key === "only" ? 1 : 0);
        if (!share) return;
        ctx.strokeStyle = color; ctx.beginPath(); ctx.arc(node.at.x, node.at.y, radius, start, start + share * Math.PI * 2); ctx.stroke();
        start += share * Math.PI * 2;
      });
      if (node.text !== "" && node.text != null && radius >= 8) {
        ctx.fillStyle = node.hot ? "#ffffff" : colors.ink; ctx.font = `700 ${Math.round(Math.max(radius < 10 ? 10.5 : 12, radius * 0.86))}px system-ui, sans-serif`;
        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(String(node.text), node.at.x, node.at.y + 0.5);
      }
      drawn.push({ x: node.at.x - radius - 1, y: node.at.y - radius - 1, w: radius * 2 + 2, h: radius * 2 + 2, code: node.code });
    });
    const clear = (box, code) => box.x >= 2 && box.y >= 2 && box.x + box.w <= size.width - 2 && box.y + box.h <= size.height - 2
      && !placed.some((o) => box.x < o.x + o.w && o.x < box.x + box.w && box.y < o.y + o.h && o.y < box.y + box.h)
      && !drawn.some((o) => o.code !== code && box.x < o.x + o.w && o.x < box.x + box.w && box.y < o.y + o.h && o.y < box.y + box.h);
    ctx.textBaseline = "alphabetic"; ctx.lineJoin = "round";
    list.filter((node) => !node.dim).forEach((node) => {
      const parts = (node.parts || []).filter((part) => part && part.text), radius = (node.radius || 8) + 5;
      ctx.font = "600 13px system-ui, sans-serif";
      const nameWidth = ctx.measureText(node.name || node.code).width;
      const partWidth = parts.reduce((sum, part) => sum + ctx.measureText(part.text).width + 5, 0);
      const w = Math.max(nameWidth, partWidth), h = parts.length ? 32 : 17;
      const spots = [[radius, -h / 2, "left"], [-radius - w, -h / 2, "left"], [-w / 2, radius - 1, "left"], [-w / 2, -radius - h + 2, "left"]];
      const spot = spots.map(([x, y]) => ({ x: node.at.x + x, y: node.at.y + y, w, h })).find((box) => clear(box, node.code));
      if (!spot) return;
      placed.push(spot);
      ctx.textAlign = "left"; ctx.lineWidth = 3.5; ctx.strokeStyle = colors.plate; ctx.globalAlpha = 1;
      ctx.strokeText(node.name || node.code, spot.x, spot.y + 13); ctx.fillStyle = colors.ink; ctx.fillText(node.name || node.code, spot.x, spot.y + 13);
      let x = spot.x;
      parts.forEach((part) => {
        ctx.strokeText(part.text, x, spot.y + 28); ctx.fillStyle = colors[part.tone] || colors.ink; ctx.fillText(part.text, x, spot.y + 28);
        x += ctx.measureText(part.text).width + 5;
      });
    });
    ctx.restore();
    return placed.length;
  }

  function normalizeTopic(value) { return String(value || "").trim().replace(/\s+/g, " ").toLowerCase(); }

  /* Arc network derived from observed data only:
   *  - "shared": markets where the SAME topic was observed together (cross_market_topics
   *    or identical trend topics across markets); never labelled as a causal route.
   *  - "focus": the selected market's shared-topic partners only.
   * There are no synthetic hub links: a line is drawn only when a country pair has an
   * observed shared topic, so the map never shows an inferred route. */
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
    /* Meaningful lines (2026-12-21): each pair carries every shared topic name,
       its topic count (line thickness) and, when the observation times allow it,
       a direction from the market that saw the shared topics first to the one that
       saw them later (arrowhead). Without times the line stays undirected. */
    const firstSeen = new Map();
    trends.forEach((trend) => {
      const code = String(trend.country_code || trend.region || "").toUpperCase();
      const topic = normalizeTopic(trend.topic);
      const at = Date.parse(trend.first_seen_at || trend.observed_at || trend.published_at || "");
      if (!code || !topic || !Number.isFinite(at)) return;
      const key = code + "|" + topic;
      if (!firstSeen.has(key) || at < firstSeen.get(key)) firstSeen.set(key, at);
    });
    const LEAD_MIN_MS = 30 * 60 * 1000;
    shared.forEach((pair) => {
      pair.topicCount = Math.max(1, pair.topics.size);
      let firstA = Infinity, firstB = Infinity;
      pair.topics.forEach((topic) => {
        const key = normalizeTopic(topic);
        const a = firstSeen.get(pair.from + "|" + key), b = firstSeen.get(pair.to + "|" + key);
        if (Number.isFinite(a) && a < firstA) firstA = a;
        if (Number.isFinite(b) && b < firstB) firstB = b;
      });
      pair.directed = false; pair.leadMs = 0;
      if (Number.isFinite(firstA) && Number.isFinite(firstB) && Math.abs(firstA - firstB) >= LEAD_MIN_MS) {
        if (firstB < firstA) { const swap = pair.from; pair.from = pair.to; pair.to = swap; }
        pair.directed = true; pair.leadMs = Math.abs(firstA - firstB);
      }
    });
    // Only observed multi-market co-occurrence produces ambient arcs. A strongest
    // hub is NOT linked to every other market: that link had no observed evidence.
    const ambient = [...shared.values()];

    const focus = [];
    if (selectedRegion && resolve(selectedRegion)) {
      const targets = new Map();
      shared.forEach((pair) => {
        if (pair.from === selectedRegion || pair.to === selectedRegion) {
          const other = pair.from === selectedRegion ? pair.to : pair.from;
          const weight = Number(pair.weight) || 1;
          if (!targets.has(other) || weight > targets.get(other).weight) targets.set(other, { weight, topic: [...pair.topics][0] || "", pair });
        }
      });
      targets.forEach((meta, code) => {
        const pair = meta.pair;
        const from = pair.directed ? pair.from : selectedRegion, to = pair.directed ? pair.to : code;
        focus.push({ id: "focus:" + selectedRegion + ":" + code, from, to, kind: "focus", weight: meta.weight, topic: meta.topic, topics: pair.topics, topicCount: pair.topicCount, directed: pair.directed, leadMs: pair.leadMs });
      });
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
    /* One particle every ~4.6 CSS pixels: fine enough to draw the coastline, far
       enough apart that each dot stays a separate spark instead of merging into a
       solid cyan landmass. */
    const dotStepFor = (pixelWidth, zoom = 1) => {
      const ratio = VIEW_WIDTH / Math.max(1, pixelWidth * Math.max(1, zoom));
      return Math.max(0.55, Math.min(6.4, 4.0 * ratio));
    };
    /* Zoom & pan view: 1.0x–4.0x, offsets in CSS pixels of the map stage. The dot
       canvas, the SVG country layer and the floating labels all share this view so a
       click always lands on the country, hub or arc the user actually sees. */
    const MIN_ZOOM = 1, MAX_ZOOM = 4;
    const view = { k: 1, tx: 0, ty: 0 };
    /* `goal` is where smooth zoom gestures (wheel / buttons / elastic snap-back) are
       heading; the frame loop eases `view` toward it. Drag and pinch write both
       directly so the map tracks the finger 1:1 without any smoothing lag. */
    const goal = { k: 1, tx: 0, ty: 0 };
    /* Zoom level the cached static bitmap was drawn for. Panning only blits this
       bitmap at an offset (no redraw per frame); a zoom change blits it scaled
       while the gesture is live and redraws it crisply once the zoom settles. */
    let staticK = 1;
    /* Part of the zoom-space world the cached bitmap covers (CSS px at staticK).
       At 1x it is the whole map; zoomed in it is the viewport plus a pan margin,
       so the bitmap keeps full device-pixel sharpness instead of being squeezed
       into one capped whole-world texture (which blurred the map when zoomed). */
    let staticRegion = { x: 0, y: 0, w: 0, h: 0 };
    let dotStep = dotStepFor(0);
    let dots = landDots(state.countries, dotStep);
    const shapeByCode = new Map(countryShapes(state.countries).map((shape) => [shape.code, shape]));
    const pointByCode = new Map(state.points.map((point) => [String(point.code).toUpperCase(), point]));
    const resolvePoint = (code) => {
      const key = String(code || "").toUpperCase();
      return pointByCode.get(key) || state.extraPoints[key] || null;
    };
    const statusOf = (code) => String(options.statusByCode?.[String(code || "").toUpperCase()] || pointByCode.get(String(code || "").toUpperCase())?.status || "");

    /* The map skin follows the active NEXUS visual theme: every colour below is a
       CSS variable defined per theme in frontend/global-intelligence.css. */
    const readCanvasVar = (name) => {
      try {
        const styles = typeof window !== "undefined" && window.getComputedStyle ? window.getComputedStyle(canvas) : null;
        return styles ? styles.getPropertyValue(name) : "";
      } catch (_) { return ""; }
    };
    const loadPalette = () => readPalette(readCanvasVar, currentThemeId(typeof document !== "undefined" ? document : null));
    let palette = loadPalette();

    const sx = (x) => (x / VIEW_WIDTH) * width * view.k + view.tx;
    const sy = (y) => (y / VIEW_HEIGHT) * height * view.k + view.ty;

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
      /* The cached bitmap covers the WHOLE map at the current static zoom (not just
         the viewport), in zoom-space coordinates with no translation. Panning then
         only blits this bitmap at (tx, ty): no dot sampling or path filling per
         pointer move, so dragging stays smooth at 60fps. */
      const worldW = Math.max(1, width * staticK), worldH = Math.max(1, height * staticK);
      let rx = 0, ry = 0, rw = worldW, rh = worldH;
      if (staticK > 1.001) {
        const s = staticK / Math.max(MIN_ZOOM, view.k || 1);
        const vx = -view.tx * s, vy = -view.ty * s, vw = width * s, vh = height * s;
        const mx = width * 0.5, my = height * 0.5;
        rx = Math.max(0, Math.floor(vx - mx)); ry = Math.max(0, Math.floor(vy - my));
        rw = Math.min(worldW, Math.ceil(vx + vw + mx)) - rx;
        rh = Math.min(worldH, Math.ceil(vy + vh + my)) - ry;
        if (rw < 1 || rh < 1) { rx = 0; ry = 0; rw = worldW; rh = worldH; }
      }
      staticRegion = { x: rx, y: ry, w: rw, h: rh };
      const layerCap = 6144, layerArea = 16000000;
      const layerScale = Math.max(0.25, Math.min(dpr, layerCap / rw, layerCap / rh, Math.sqrt(layerArea / (rw * rh))));
      staticLayer.width = Math.max(1, Math.round(rw * layerScale));
      staticLayer.height = Math.max(1, Math.round(rh * layerScale));
      const layer = staticLayer.getContext("2d");
      if (!layer) return;
      layer.setTransform(layerScale, 0, 0, layerScale, -rx * layerScale, -ry * layerScale);
      const wx = (x) => (x / VIEW_WIDTH) * worldW;
      const wy = (y) => (y / VIEW_HEIGHT) * worldH;

      // Ocean field behind the map: the theme decides whether this is deep navy
      // (dark themes) or a pale daylight plate (clean-light).
      const ocean = layer.createRadialGradient(worldW * 0.5, worldH * 0.46, worldH * 0.05, worldW * 0.5, worldH * 0.5, worldW * 0.62);
      ocean.addColorStop(0, palette.ocean1);
      ocean.addColorStop(0.55, palette.ocean2);
      ocean.addColorStop(1, palette.ocean3);
      layer.fillStyle = ocean;
      layer.fillRect(0, 0, worldW, worldH);

      // Two soft nebula sweeps (top-left, right) for depth, tinted by the theme.
      const nebulaA = layer.createRadialGradient(worldW * 0.22, worldH * 0.18, 0, worldW * 0.22, worldH * 0.18, worldW * 0.34);
      nebulaA.addColorStop(0, hexToRgba(palette.nebulaA, palette.isLight ? 0.16 : 0.11));
      nebulaA.addColorStop(1, hexToRgba(palette.nebulaA, 0));
      layer.fillStyle = nebulaA; layer.fillRect(0, 0, worldW, worldH);
      const nebulaB = layer.createRadialGradient(worldW * 0.8, worldH * 0.3, 0, worldW * 0.8, worldH * 0.3, worldW * 0.3);
      nebulaB.addColorStop(0, hexToRgba(palette.nebulaB, palette.isLight ? 0.12 : 0.1));
      nebulaB.addColorStop(1, hexToRgba(palette.nebulaB, 0));
      layer.fillStyle = nebulaB; layer.fillRect(0, 0, worldW, worldH);

      // Far star field for the dark command-centre backdrop (skipped when the
      // theme sets --ngi-map-star-alpha:0, for example the light theme).
      if (palette.starAlpha > 0.01) {
        const starCount = Math.round(260 * Math.max(1, Math.min(MAX_ZOOM, staticK)));
        for (let s = 0; s < starCount; s += 1) {
          const h = hashString("star" + s);
          const px = ((h % 10000) / 10000) * worldW;
          const py = (((h >>> 13) % 10000) / 10000) * worldH * 0.94;
          const size = 0.4 + ((h >>> 7) % 10) / 22;
          layer.fillStyle = `rgba(${170 + (h % 60)},${210 + (h % 40)},255,${(0.12 + ((h >>> 3) % 40) / 260) * palette.starAlpha})`;
          layer.beginPath(); layer.arc(px, py, size, 0, Math.PI * 2); layer.fill();
        }
      }

      /* Mint continent silhouettes under the particle field — the surface the
         approved artwork was liked for. The outlines are filled with the theme's
         land gradient and a soft outer glow, so continents read as glowing shapes
         instead of only a sprinkle of dots. */
      const mapScaleX = worldW / VIEW_WIDTH;
      const mapScaleY = worldH / VIEW_HEIGHT;
      if (palette.landAlpha > 0.01) {
        layer.save();
        layer.setTransform(layerScale * mapScaleX, 0, 0, layerScale * mapScaleY, -rx * layerScale, -ry * layerScale);
        const landGradient = layer.createLinearGradient(60, 20, 940, 480);
        landGradient.addColorStop(0, hexToRgba(palette.land1, palette.landAlpha));
        landGradient.addColorStop(0.48, hexToRgba(palette.land2, palette.landAlpha * 0.94));
        landGradient.addColorStop(1, hexToRgba(palette.land3, palette.landAlpha * 0.86));
        layer.fillStyle = landGradient;
        layer.strokeStyle = hexToRgba(palette.coast, palette.isLight ? 0.5 : 0.28);
        layer.lineWidth = palette.isLight ? 1.1 : 0.8;
        layer.shadowColor = hexToRgba(palette.landGlow, palette.isLight ? 0.32 : 0.55);
        layer.shadowBlur = palette.isLight ? 9 : 20;
        shapeByCode.forEach((shape) => {
          try {
            const path = new Path2D(shape.d);
            layer.fill(path, "evenodd");
            layer.stroke(path);
          } catch (_) { /* skip malformed outline */ }
        });
        layer.restore();
        layer.shadowBlur = 0;
      }

      // Neon glow fields around each observed hub, coloured by the theme palette.
      const hubNeon = (index) => ({
        core: index % 3 === 0 ? palette.hub : index % 3 === 1 ? palette.arcA : palette.hubCore,
        halo: index % 3 === 0 ? palette.hub : index % 3 === 1 ? palette.arcB : palette.hub
      });
      const neonHubs = state.points
        .filter((point) => point && point.status === "observed")
        .map((point, index) => ({ ...point, neon: { ...hubNeon(index), dot: hexToRgbTuple(hubNeon(index).core) }, radius: (15 + Math.min(12, (Number(point.signals) || 1) * 3)) }))
        .concat(state.selectedRegion && state.extraPoints[state.selectedRegion]
          ? [{ ...state.extraPoints[state.selectedRegion], code: state.selectedRegion, status: "observed", signals: 1, neon: { ...hubNeon(2), dot: hexToRgbTuple(palette.hubCore) }, radius: 20 }]
          : []);
      neonHubs.forEach((hub) => {
        const px = wx(hub.x), py = wy(hub.y);
        const r = Math.max(28, hub.radius * Math.max(0.6, unit));
        const glow = layer.createRadialGradient(px, py, 0, px, py, r);
        glow.addColorStop(0, hexToRgba(hub.neon.core, palette.isLight ? 0.18 : 0.22));
        glow.addColorStop(0.35, hexToRgba(hub.neon.halo, palette.isLight ? 0.09 : 0.1));
        glow.addColorStop(0.72, hexToRgba(hub.neon.halo, 0.03));
        glow.addColorStop(1, hexToRgba(hub.neon.halo, 0));
        layer.fillStyle = glow;
        layer.beginPath(); layer.arc(px, py, r, 0, Math.PI * 2); layer.fill();
      });

      /* Land particle field: small, spaced, theme-tinted sparks over the continent
         glow. Each dot keeps its own deterministic brightness so the field shimmers
         without ever closing into a flat fill. */
      const radius = Math.max(0.8, Math.min(1.3, 1.12 * Math.max(0.78, unit)));
      const neonForDot = (dot) => {
        for (let h = 0; h < neonHubs.length; h += 1) {
          const hub = neonHubs[h];
          const distance = Math.hypot(dot.x - hub.x, dot.y - hub.y);
          if (distance < hub.radius * 0.85) return { neon: hub.neon, strength: 1 - distance / (hub.radius * 0.85) };
        }
        return null;
      };
      const baseAlpha = (palette.isLight ? 0.1 : 0.12) + palette.dotAlpha * 0.18;
      const sparkAlpha = (palette.isLight ? 0.3 : 0.34) + palette.dotAlpha * 0.3;
      const statusColors = {
        selected: palette.isLight ? "#0f5f6f" : "#e2fcff",
        observed: palette.isLight ? "#0f766e" : "#7effe2",
        stale_only: palette.isLight ? "#9a6a12" : "#f6cc7e",
        source_failed: palette.isLight ? "#b3243c" : "#ff8ea0",
        scanned_no_signals: palette.isLight ? "#3b6f96" : "#96d0ff",
        other: palette.isLight ? "#4a6b85" : "#96c4ff"
      };
      for (let i = 0; i < dots.length; i += 1) {
        const dot = dots[i];
        const seed = ((i * 2654435761) >>> 0);
        const spark = (seed % 1000) / 1000;
        // Sub-pixel jitter and a wider size spread break the sampling lattice so the
        // land reads as scattered sparks rather than a printed dot grid.
        const jitterX = (((seed >>> 10) % 100) / 100 - 0.5) * 1.7;
        const jitterY = (((seed >>> 17) % 100) / 100 - 0.5) * 1.7;
        const px = wx(dot.x) + jitterX, py = wy(dot.y) + jitterY;
        if (px < rx - 6 || py < ry - 6 || px > rx + rw + 6 || py > ry + rh + 6) continue;
        const tint = landTint(dot.x, dot.y, palette);
        let color = `rgba(${tint[0]},${tint[1]},${tint[2]},`;
        let alpha = baseAlpha + Math.pow(spark, 1.3) * sparkAlpha;
        let dotRadius = radius * (0.75 + spark * 0.7);
        let code = "";
        if (highlightCodes.length) {
          code = dotStateFor(dot);
          if (code) {
            const status = code === state.selectedRegion ? "selected" : statusOf(code);
            const statusKey = ["selected", "observed", "stale_only", "source_failed", "scanned_no_signals"].includes(status) ? status : "other";
            const rgb = hexToRgbTuple(statusColors[statusKey]);
            color = `rgba(${rgb[0]},${rgb[1]},${rgb[2]},`;
            if (statusKey === "selected") { alpha = 0.95; dotRadius = radius * 1.25; }
            else if (statusKey === "observed") { alpha = palette.isLight ? 0.9 : 0.82; dotRadius = radius * 1.15; }
            else if (statusKey === "stale_only") { alpha = 0.72; }
            else if (statusKey === "source_failed") { alpha = 0.7; }
            else if (statusKey === "scanned_no_signals") { alpha = 0.48; }
            else { alpha = 0.36; }
          }
        }
        const tinted = !code && neonForDot(dot);
        if (tinted) {
          const [nr, ng, nb] = tinted.neon.dot;
          color = `rgba(${nr},${ng},${nb},`;
          alpha = Math.min(1, alpha + 0.24 + tinted.strength * 0.42);
          dotRadius = radius * (1.1 + tinted.strength * 0.35);
        }
        layer.fillStyle = color + alpha.toFixed(2) + ")";
        layer.beginPath();
        layer.arc(px, py, dotRadius, 0, Math.PI * 2);
        layer.fill();
        // A soft halo only for the bright particles, so land keeps a fine sparkle
        // instead of a glowing wash.
        if (alpha > 0.62) {
          layer.fillStyle = color + (tinted ? "0.13)" : "0.06)");
          layer.beginPath();
          layer.arc(px, py, dotRadius * 2.4, 0, Math.PI * 2);
          layer.fill();
        }
      }
    }

    /* --------------------------------------------------------------- zoom/pan -- */
    const zoomStage = canvas.parentElement;
    /* A theme switch (data-nexus-theme / data-theme on <html>) re-reads the palette
       and repaints the whole static layer — ocean gradient, continent silhouettes,
       particle tint, hub glow and coastline — so the map never stays on the previous
       theme's plate. The observer covers in-page theme buttons and the pre-paint
       script; the custom event covers any host that applies a theme itself. */
    const refreshPalette = () => {
      if (disposed) return false;
      const next = loadPalette();
      const changed = ["ocean1", "ocean2", "land1", "land2", "dot", "hub", "arcA"].some((key) => next[key] !== palette[key])
        || next.isLight !== palette.isLight;
      palette = next;
      buildStatic();
      paint(0);
      return changed;
    };
    let themeObserver = null;
    if (typeof MutationObserver !== "undefined" && typeof document !== "undefined") {
      themeObserver = new MutationObserver((records) => {
        const themeChanged = records.some((record) => record.type === "attributes"
          && ["data-nexus-theme", "data-theme", "class", "style"].includes(record.attributeName));
        if (themeChanged) refreshPalette();
      });
      try {
        themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-nexus-theme", "data-theme", "class", "style"] });
      } catch (_) { themeObserver = null; }
    }
    if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
      document.addEventListener("nexus:theme-change", refreshPalette);
    }
    const overlayNodes = () => {
      const nodes = [];
      const svg = zoomStage?.querySelector?.(".ngi-world-map");
      if (svg) nodes.push(svg);
      const labels = zoomStage?.querySelector?.(".ngi-topic-labels");
      if (labels) nodes.push(labels);
      const frame = zoomStage?.parentElement;
      const bubbles = frame?.querySelector?.(".ngi-map-bubbles");
      if (bubbles) nodes.push(bubbles);
      return nodes;
    };
    function applyOverlayTransform() {
      const transform = `translate(${view.tx.toFixed(2)}px,${view.ty.toFixed(2)}px) scale(${view.k.toFixed(4)})`;
      overlayNodes().forEach((node) => {
        node.style.transformOrigin = "0 0";
        node.style.transform = view.k === 1 && !view.tx && !view.ty ? "" : transform;
      });
    }
    const OVERSCROLL = 56;
    function clampView(next, elastic = false) {
      const k = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, Number(next.k) || 1));
      const minTx = -(k - 1) * width, minTy = -(k - 1) * height;
      let tx = Number.isFinite(next.tx) ? next.tx : view.tx;
      let ty = Number.isFinite(next.ty) ? next.ty : view.ty;
      if (elastic && k > MIN_ZOOM + 0.001) {
        // Rubber-band: let a drag pull a little past the edge, then ease back.
        tx = Math.min(OVERSCROLL, Math.max(minTx - OVERSCROLL, tx));
        ty = Math.min(OVERSCROLL, Math.max(minTy - OVERSCROLL, ty));
      } else {
        tx = Math.min(0, Math.max(minTx, tx));
        ty = Math.min(0, Math.max(minTy, ty));
      }
      return { k, tx, ty };
    }
    let staticRebuildTimer = 0;
    let lastZoomNotified = 1;
    const notifyZoom = () => {
      if (Math.abs(goal.k - lastZoomNotified) < 0.001) return;
      lastZoomNotified = goal.k;
      options?.onZoom?.(goal.k);
    };
    function rebuildStaticNow(k) {
      if (staticRebuildTimer) { clearTimeout(staticRebuildTimer); staticRebuildTimer = 0; }
      staticK = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, Number(k) || 1));
      const nextStep = dotStepFor(width, staticK);
      if (Math.abs(nextStep - dotStep) > 0.02 || !dots.length) {
        dotStep = nextStep;
        dots = landDots(state.countries, dotStep);
      }
      buildStatic();
      paint();
    }
    function requestStaticRebuild(delay = 110) {
      if (staticRebuildTimer) clearTimeout(staticRebuildTimer);
      staticRebuildTimer = window.setTimeout(() => {
        staticRebuildTimer = 0;
        if (disposed) return;
        rebuildStaticNow(view.k);
      }, delay);
    }
    function syncViewToGoal(immediate = false) {
      const clamped = clampView(goal, false);
      goal.k = clamped.k; goal.tx = clamped.tx; goal.ty = clamped.ty;
      if (immediate || prefersReduced) {
        view.k = goal.k; view.tx = goal.tx; view.ty = goal.ty;
        applyOverlayTransform();
        notifyZoom();
        if (prefersReduced) rebuildStaticNow(view.k); else requestStaticRebuild(20);
        return;
      }
      notifyZoom();
    }
    function setGoal(next, immediate = false) {
      const clamped = clampView(next, false);
      goal.k = clamped.k; goal.tx = clamped.tx; goal.ty = clamped.ty;
      syncViewToGoal(immediate);
      return goal.k;
    }
    /* Zoom around a point given in CSS pixels of the map stage. The anchor is
       computed against the zoom goal so repeated wheel ticks accumulate while the
       view eases toward it. */
    function zoomGoalAt(factor, point) {
      const nextK = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, goal.k * factor));
      if (nextK === goal.k) return goal.k;
      const anchor = point || { x: width / 2, y: height / 2 };
      const ratio = nextK / goal.k;
      return setGoal({ k: nextK, tx: anchor.x - (anchor.x - goal.tx) * ratio, ty: anchor.y - (anchor.y - goal.ty) * ratio });
    }
    function zoomIn() { return zoomGoalAt(1.4); }
    function zoomOut() { return zoomGoalAt(1 / 1.4); }
    function zoomReset() {
      goal.k = 1; goal.tx = 0; goal.ty = 0;
      view.k = 1; view.tx = 0; view.ty = 0;
      applyOverlayTransform();
      notifyZoom();
      rebuildStaticNow(1);
      return 1;
    }
    /* Smooth ease of the displayed view toward the zoom goal. Called from the
       animation frame loop (or a timer when the host prefers reduced motion). */
    function easeViewTowardGoal() {
      if (view.k === goal.k && view.tx === goal.tx && view.ty === goal.ty) return false;
      const ease = 0.3;
      const kDiff = goal.k - view.k;
      let nk = Math.abs(kDiff) < 0.002 ? goal.k : view.k + kDiff * ease;
      let ntx = view.tx + (goal.tx - view.tx) * ease;
      let nty = view.ty + (goal.ty - view.ty) * ease;
      if (Math.abs(goal.tx - ntx) < 0.35) ntx = goal.tx;
      if (Math.abs(goal.ty - nty) < 0.35) nty = goal.ty;
      view.k = nk; view.tx = ntx; view.ty = nty;
      applyOverlayTransform();
      const settled = view.k === goal.k && view.tx === goal.tx && view.ty === goal.ty;
      if (settled && Math.abs(view.k - staticK) > 0.002) requestStaticRebuild(25);
      return true;
    }

    /* Unified pointer handling: one finger/mouse pans 1:1, two fingers pinch-zoom
       and pan around their midpoint, a tap without movement opens the hub/arc or
       falls through to the country click, and a drag never selects a country. */
    const activePointers = new Map();
    let dragState = null;
    let pinchState = null;
    let suppressClick = false;
    let suppressTimer = 0;
    const markClickSuppressed = () => {
      suppressClick = true;
      if (suppressTimer) clearTimeout(suppressTimer);
      suppressTimer = window.setTimeout(() => { suppressClick = false; }, 400);
    };
    const stagePoint = (event) => {
      const rect = canvas.getBoundingClientRect();
      return { x: event.clientX - rect.left, y: event.clientY - rect.top };
    };
    const pairGeometry = () => {
      if (activePointers.size < 2) return null;
      const rect = canvas.getBoundingClientRect();
      const [a, b] = [...activePointers.values()];
      const ax = a.x - rect.left, ay = a.y - rect.top;
      const bx = b.x - rect.left, by = b.y - rect.top;
      return {
        dist: Math.max(1, Math.hypot(ax - bx, ay - by)),
        mid: { x: (ax + bx) / 2, y: (ay + by) / 2 }
      };
    };
    const beginPinch = () => {
      const pair = pairGeometry();
      if (!pair) return;
      goal.k = view.k; goal.tx = view.tx; goal.ty = view.ty;
      pinchState = { baseK: view.k, baseTx: view.tx, baseTy: view.ty, startDist: pair.dist, startMid: pair.mid };
      dragState = null;
      markClickSuppressed();
      try { zoomStage?.classList.add("is-panning", "is-pinching"); } catch (_) {}
    };
    const onStageWheel = (event) => {
      if (!event.ctrlKey && Math.abs(event.deltaY) < 1) return;
      event.preventDefault();
      const delta = event.deltaMode === 1 ? event.deltaY * 16 : event.deltaMode === 2 ? event.deltaY * 120 : event.deltaY;
      // Trackpad pinch arrives as ctrl+wheel with small deltas: give it a stronger,
      // still bounded, step factor so the zoom follows the fingers.
      const factor = Math.exp(-delta * (event.ctrlKey ? 0.006 : 0.0018));
      zoomGoalAt(Math.max(0.55, Math.min(1.8, factor)), stagePoint(event));
    };
    const finishGestureClasses = () => {
      try { zoomStage?.classList.remove("is-panning", "is-pinching"); } catch (_) {}
    };
    const settleElastic = () => {
      const strict = clampView({ k: view.k, tx: view.tx, ty: view.ty });
      if (strict.tx !== view.tx || strict.ty !== view.ty || strict.k !== view.k) {
        goal.k = strict.k; goal.tx = strict.tx; goal.ty = strict.ty;
        if (prefersReduced) {
          view.k = strict.k; view.tx = strict.tx; view.ty = strict.ty;
          applyOverlayTransform();
          paint(0);
        }
      }
      if (Math.abs(view.k - staticK) > 0.002) requestStaticRebuild(25);
    };
    const onStagePointerDownPan = (event) => {
      if (event.pointerType === "mouse" && event.button !== 0) return;
      if (event.target instanceof Element && event.target.closest(".ngi-map-zoom")) return;
      /* Map controls and HTML/SVG labels layered on the stage keep their own click
         target: a tap on a market pill or callout card must select that market instead
         of hitting a different hub underneath (2026-12-19 KR mobile fix). They still
         take part in pan/pinch gestures, so only the hub hit-test is skipped. */
      const overlayControl = event.target instanceof Element && event.target.closest(".ngi-topic-label, .ngi-map-callout, .ngi-map-bubble, .ngi-map-word");
      activePointers.set(event.pointerId, { x: event.clientX, y: event.clientY, type: event.pointerType || "mouse" });
      if (activePointers.size >= 2) { beginPinch(); return; }
      if (pinchState) return;
      // Freeze any in-flight zoom animation at the currently visible frame so the
      // drag starts exactly under the pointer, then pan 1:1 from there.
      goal.k = view.k; goal.tx = view.tx; goal.ty = view.ty;
      dragState = {
        id: event.pointerId, pointerType: event.pointerType || "mouse",
        startX: event.clientX, startY: event.clientY,
        baseTx: view.tx, baseTy: view.ty, baseK: view.k,
        moved: false,
        hit: overlayControl ? null : hitTest(event.clientX, event.clientY)
      };
    };
    const onStagePointerMovePan = (event) => {
      if (!activePointers.has(event.pointerId)) return;
      activePointers.set(event.pointerId, { x: event.clientX, y: event.clientY, type: event.pointerType || "mouse" });
      if (pinchState && activePointers.size >= 2) {
        const pair = pairGeometry();
        if (!pair) return;
        const nextK = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, pinchState.baseK * (pair.dist / pinchState.startDist)));
        const ratio = nextK / pinchState.baseK;
        const tx = pair.mid.x - (pinchState.startMid.x - pinchState.baseTx) * ratio;
        const ty = pair.mid.y - (pinchState.startMid.y - pinchState.baseTy) * ratio;
        const clamped = clampView({ k: nextK, tx, ty }, true);
        view.k = goal.k = clamped.k; view.tx = goal.tx = clamped.tx; view.ty = goal.ty = clamped.ty;
        applyOverlayTransform();
        notifyZoom();
        if (prefersReduced) paint(0);
        return;
      }
      if (!dragState || dragState.id !== event.pointerId) return;
      const dx = event.clientX - dragState.startX, dy = event.clientY - dragState.startY;
      const threshold = dragState.pointerType === "mouse" ? 3 : 4;
      if (!dragState.moved) {
        if (Math.hypot(dx, dy) < threshold) return;
        dragState.moved = true;
        dragState.hit = null;
        markClickSuppressed();
        try { zoomStage.setPointerCapture(dragState.id); } catch (_) {}
        try { zoomStage.classList.add("is-panning"); } catch (_) {}
      }
      if (event.cancelable) { try { event.preventDefault(); } catch (_) {} }
      const clamped = clampView({ k: dragState.baseK, tx: dragState.baseTx + dx, ty: dragState.baseTy + dy }, dragState.baseK > MIN_ZOOM + 0.001);
      view.k = goal.k = clamped.k; view.tx = goal.tx = clamped.tx; view.ty = goal.ty = clamped.ty;
      applyOverlayTransform();
      if (prefersReduced) paint(0);
    };
    const onStagePointerUpPan = (event) => {
      const tracked = activePointers.delete(event.pointerId);
      try { zoomStage.releasePointerCapture?.(event.pointerId); } catch (_) {}
      if (pinchState) {
        if (activePointers.size >= 2) return;
        pinchState = null;
        settleElastic();
        if (activePointers.size === 1) {
          // One finger stays down after the pinch: keep panning from its position.
          const [id, pointer] = [...activePointers.entries()][0];
          dragState = {
            id, pointerType: pointer.type,
            startX: pointer.x, startY: pointer.y,
            baseTx: view.tx, baseTy: view.ty, baseK: view.k,
            moved: true, hit: null
          };
          markClickSuppressed();
          return;
        }
        finishGestureClasses();
        markClickSuppressed();
        return;
      }
      const state = dragState;
      if (state && state.id === event.pointerId) dragState = null;
      if (state) {
        try { zoomStage.classList.remove("is-panning"); } catch (_) {}
        try { zoomStage.classList.remove("is-pinching"); } catch (_) {}
      }
      if (!tracked && !state) return;
      if (!state || state.id !== event.pointerId) return;
      if (state.moved) {
        markClickSuppressed();
        settleElastic();
        return;
      }
      if (event.type === "pointercancel") return;
      // A tap (no movement): a hub/arc hit reports its clue and swallows the
      // country click underneath; otherwise the native country click proceeds.
      if (state.hit) {
        const hit = hitTest(event.clientX, event.clientY);
        const same = hit && hit.kind === state.hit.kind && (hit.kind === "hub"
          ? hit.code === state.hit.code
          : hit.from === state.hit.from && hit.to === state.hit.to);
        if (same) {
          markClickSuppressed();
          if (hit.kind === "arc") showArcTip(hit, event.clientX, event.clientY);
          if (flowsOn()) document.dispatchEvent(new CustomEvent("nexus:flow-hit", { detail: hit }));
          else options.onHit?.(hit);
        }
      }
    };
    /* Line tooltip: hovering (or tapping) a line shows which topics the two markets
       share, how many, and which market saw them first. */
    const tr = typeof options.tr === "function" ? options.tr : (value) => value;
    const nameOf = (code) => (typeof options.nameOf === "function" ? options.nameOf(code) : "") || code;
    let arcTip = null;
    const hideArcTip = () => { if (arcTip) arcTip.hidden = true; };
    const showArcTip = (hit, clientX, clientY) => {
      if (!zoomStage || !hit || hit.kind !== "arc") { hideArcTip(); return; }
      if (!arcTip) {
        arcTip = document.createElement("div");
        arcTip.className = "ngi-arc-tip";
        arcTip.setAttribute("role", "tooltip");
        zoomStage.appendChild(arcTip);
      }
      const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
      const topics = (hit.topics || []).filter(Boolean);
      const hours = hit.leadMs ? Math.max(1, Math.round(hit.leadMs / 3600000)) : 0;
      const glyph = hit.directed ? "→" : "↔";
      const lead = hit.directed
        ? `${esc(nameOf(hit.from))}${esc(tr("에서 먼저 관측"))} (${hours}${esc(tr("시간 앞섬"))})`
        : esc(tr("관측 시각 차이 없음 · 방향 없음"));
      arcTip.innerHTML = `<strong>${esc(nameOf(hit.from))} ${glyph} ${esc(nameOf(hit.to))}</strong>`
        + `<span>${esc(tr("공유 주제"))} ${topics.length}${esc(tr("개"))}</span>`
        + `<ul>${topics.slice(0, 5).map((topic) => `<li>${esc(topic)}</li>`).join("")}${topics.length > 5 ? `<li>+${topics.length - 5}</li>` : ""}</ul>`
        + `<small>${lead}</small>`;
      arcTip.hidden = false;
      const box = zoomStage.getBoundingClientRect();
      const left = Math.min(Math.max(8, clientX - box.left + 14), Math.max(8, box.width - 280));
      const top = Math.min(Math.max(8, clientY - box.top + 14), Math.max(8, box.height - 160));
      arcTip.style.left = left + "px";
      arcTip.style.top = top + "px";
    };
    if (zoomStage) {
      zoomStage.addEventListener("pointermove", (event) => {
        if (dragState || event.pointerType === "touch") return;
        const rect = canvas.getBoundingClientRect();
        const x = event.clientX - rect.left, y = event.clientY - rect.top;
        const hit = x >= 0 && y >= 0 && x <= rect.width && y <= rect.height ? arcHitAt(x, y) : null;
        showArcTip(hit, event.clientX, event.clientY);
        zoomStage.classList.toggle("is-arc-hover", Boolean(hit));
      });
      zoomStage.addEventListener("pointerleave", () => { hideArcTip(); zoomStage.classList.remove("is-arc-hover"); });
      zoomStage.addEventListener("wheel", onStageWheel, { passive: false });
      zoomStage.addEventListener("pointerdown", onStagePointerDownPan);
      zoomStage.addEventListener("click", (event) => {
        if (!suppressClick) return;
        suppressClick = false;
        event.stopPropagation();
        event.preventDefault();
      }, true);
      zoomStage.addEventListener("contextmenu", (event) => {
        if (dragState?.moved) event.preventDefault();
      });
      if (typeof window !== "undefined") {
        window.addEventListener("pointermove", onStagePointerMovePan, { passive: false });
        window.addEventListener("pointerup", onStagePointerUpPan);
        window.addEventListener("pointercancel", onStagePointerUpPan);
      }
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
      // The new stage size changes the pan bounds: keep the current view inside them.
      const bounded = clampView({ k: view.k, tx: view.tx, ty: view.ty });
      view.k = bounded.k; view.tx = bounded.tx; view.ty = bounded.ty;
      goal.k = view.k; goal.tx = view.tx; goal.ty = view.ty;
      staticK = view.k;
      const nextStep = dotStepFor(width, view.k);
      if (Math.abs(nextStep - dotStep) > 0.02 || !dots.length) {
        dotStep = nextStep;
        dots = landDots(state.countries, dotStep);
      }
      // Rebuild the highlight list only for codes that have a country outline.
      const codes = new Set();
      state.points.forEach((point) => { if (["observed", "stale_only", "source_failed", "scanned_no_signals"].includes(point.status)) codes.add(String(point.code).toUpperCase()); });
      if (state.selectedRegion) codes.add(state.selectedRegion);
      highlightCodes = [...codes].filter((code) => shapeByCode.has(code));
      buildStatic();
      applyOverlayTransform();
      return true;
    }

    function strokeArc(arc, time, focus) {
      const dimmed = Boolean(state.activeTopic) && !focus && !(arc.topics && typeof arc.topics.has === "function" && arc.topics.has(state.activeTopic));
      const from = resolvePoint(arc.from);
      const to = resolvePoint(arc.to);
      if (!from || !to) return;
      const curve = quadraticArc(from, to, { curvature: arc.kind === "focus" ? 0.32 : 0.28 });
      const x1 = sx(curve.from.x), y1 = sy(curve.from.y);
      const cx = sx(curve.control.x), cy = sy(curve.control.y);
      const x2 = sx(curve.to.x), y2 = sy(curve.to.y);

      const gradient = ctx.createLinearGradient(x1, y1, x2, y2);
      // Amber arc for the focused spread, theme arc colours for the ambient network.
      if (focus) {
        gradient.addColorStop(0, hexToRgba(palette.arcFocus2, 1));
        gradient.addColorStop(0.5, hexToRgba(palette.arcFocus, 1));
        gradient.addColorStop(1, hexToRgba(palette.arcFocus2, 0.98));
      } else if (arc.platform && arc.platform.color) {
        gradient.addColorStop(0, hexToRgba(arc.platform.color, 0.9));
        gradient.addColorStop(0.5, hexToRgba(arc.platform.color, 0.75));
        gradient.addColorStop(1, hexToRgba(arc.platform.color, 0.9));
      } else {
        gradient.addColorStop(0, hexToRgba(palette.arcA, 0.88));
        gradient.addColorStop(0.5, hexToRgba(palette.arcB, 0.8));
        gradient.addColorStop(1, hexToRgba(palette.arcFocus2, 0.55));
      }
      const path = new Path2D();
      path.moveTo(x1, y1);
      path.quadraticCurveTo(cx, cy, x2, y2);
      // More shared topics → thicker line (1 topic ×1 … 4+ topics ×2.35).
      const thick = 1 + Math.min(3, Math.max(0, (Number(arc.topicCount) || 1) - 1)) * 0.45;
      ctx.save();
      ctx.lineCap = "round";
      if (dimmed) ctx.globalAlpha = 0.12;
      // Layered halo → mid glow → bright core gives the reference's neon arc light.
      ctx.strokeStyle = focus ? hexToRgba(palette.arcFocus, 0.3) : (arc.kind === "network" ? hexToRgba(palette.arcNetwork, 0.2) : hexToRgba(palette.arcA, palette.isLight ? 0.22 : 0.28));
      ctx.lineWidth = (focus ? Math.max(7, unit * 8.5) : Math.max(4, unit * 5.2)) * thick;
      ctx.stroke(path);
      ctx.strokeStyle = focus ? hexToRgba(palette.arcFocus, 0.55) : (arc.kind === "network" ? hexToRgba(palette.arcNetwork, 0.42) : hexToRgba(palette.arcA, 0.5));
      ctx.lineWidth = (focus ? Math.max(3.4, unit * 4.2) : Math.max(2.2, unit * 2.6)) * thick;
      ctx.stroke(path);
      ctx.strokeStyle = gradient;
      ctx.lineWidth = (focus ? Math.max(2, unit * 2.6) : arc.kind === "network" ? Math.max(1.3, unit * 1.4) : Math.max(1.6, unit * 1.8)) * thick;
      ctx.shadowColor = focus ? hexToRgba(palette.arcFocus, 1) : hexToRgba(palette.arcA, 0.9);
      ctx.shadowBlur = focus ? 22 : 13;
      ctx.globalAlpha = 1;
      ctx.stroke(path);
      // Direction: arrowhead at the market that saw the shared topics later.
      if (arc.directed) {
        const tip = pointOnQuadratic(curve, 0.97), back = pointOnQuadratic(curve, 0.9);
        const tx = sx(tip.x), ty = sy(tip.y), bx = sx(back.x), by = sy(back.y);
        const angle = Math.atan2(ty - by, tx - bx);
        const size = Math.max(7, unit * 9) * Math.min(1.4, thick);
        ctx.shadowBlur = 0;
        ctx.fillStyle = focus ? hexToRgba(palette.arcFocus2, 1) : hexToRgba(palette.arcA, 0.95);
        ctx.beginPath();
        ctx.moveTo(tx, ty);
        ctx.lineTo(tx - size * Math.cos(angle - 0.45), ty - size * Math.sin(angle - 0.45));
        ctx.lineTo(tx - size * Math.cos(angle + 0.45), ty - size * Math.sin(angle + 0.45));
        ctx.closePath();
        ctx.fill();
      }
      ctx.restore();
      if (dimmed) return;

      // Endpoint nodes: a bright bead at both ends of every arc.
      [ { x: x1, y: y1, alpha: 0.75 }, { x: x2, y: y2, alpha: focus ? 1 : 0.85 } ].forEach((node) => {
        const bead = ctx.createRadialGradient(node.x, node.y, 0, node.x, node.y, Math.max(4, unit * 6));
        bead.addColorStop(0, focus ? hexToRgba(palette.arcFocus2, 0.95) : hexToRgba(palette.arcA, 0.9));
        bead.addColorStop(0.45, focus ? hexToRgba(palette.arcFocus, 0.5) : hexToRgba(palette.arcA, 0.45));
        bead.addColorStop(1, focus ? hexToRgba(palette.arcFocus, 0) : hexToRgba(palette.arcA, 0));
        ctx.fillStyle = bead;
        ctx.beginPath(); ctx.arc(node.x, node.y, Math.max(4, unit * 6), 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = `rgba(255,255,255,${node.alpha})`;
        ctx.beginPath(); ctx.arc(node.x, node.y, Math.max(1.2, unit * 1.6), 0, Math.PI * 2); ctx.fill();
      });

      // Flowing pulse particles along the bezier.
      const speed = focus ? 0.46 : 0.26;
      const particles = focus ? 5 : 4;
      const offset = (hashString(arc.id || arc.from + arc.to) % 1000) / 1000;
      const colors = focus ? [palette.arcFocus2, palette.arcFocus, palette.arcFocus] : [palette.arcA, palette.arcA, palette.arcB];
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
          ctx.shadowColor = focus ? palette.arcFocus : palette.arcA;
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
        ctx.strokeStyle = hexToRgba(palette.arcFocus2, 0.95);
        ctx.lineWidth = Math.max(1.4, unit * 1.8);
        ctx.arc(x2, y2, Math.max(4, unit * 5.5) + ring, 0, Math.PI * 2);
        ctx.stroke();
      }
    }

    /* Lines start and end at the edge of the rings, so an arrowhead is never hidden under a number. */
    /* the gesture handlers below keep their own local "state" (the drag), so they ask through this */
    function flowsOn() { return Boolean(state.flows); }
    function flowSpots() {
      const key = [view.k, view.tx, view.ty, width, height].map((value) => Math.round(value * 10)).join(",");
      if (state.flowSpotsFor !== state.flows || state.flowSpotsKey !== key) {
        state.flowSpots = spreadFlowNodes(state.flows.nodes, (code) => { const point = resolvePoint(code); return point ? { x: sx(point.x), y: sy(point.y) } : null; }, { width, height });
        state.flowSpotsFor = state.flows; state.flowSpotsKey = key;
      }
      return state.flowSpots;
    }
    function trimFlow(pts, arc) {
      const nodes = state.flows?.nodes || {}, r1 = (nodes[arc.from]?.radius || 6) + 3, r2 = (nodes[arc.to]?.radius || 6) + 4;
      const a = pts[0], b = pts[pts.length - 1];
      return pts.filter((point) => Math.hypot(point.x - a.x, point.y - a.y) >= r1 && Math.hypot(point.x - b.x, point.y - b.y) >= r2);
    }
    function flowPath(arc) {
      const spots = flowSpots(), from = spots[arc.from], to = spots[arc.to];
      if (!from || !to) return [];
      const curve = quadraticArc(from, to, { curvature: arc.same ? 0.06 : flowCurvature(from, to) }), pts = [];
      for (let step = 0; step <= 44; step += 1) pts.push(pointOnQuadratic(curve, step / 44));
      return trimFlow(pts, arc);
    }
    function drawHub(point, time) {
      const px = sx(point.x), py = sy(point.y);
      const selected = String(point.code).toUpperCase() === state.selectedRegion;
      const observed = point.status === "observed";
      if (!selected && !observed) return;
      const signals = Math.max(1, Number(point.signals) || 1);
      const base = (selected ? 34 : 22 + Math.min(12, signals * 2.5)) * Math.max(0.7, unit);
      const color = selected ? palette.hubCore : palette.hub;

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
      // Amber spread ring: the reference artwork pairs every market core with a warm
      // outer ripple, which is what makes the spread network read as "trending out".
      const warmPhase = ((time * 0.22 + (hashString(point.code) % 70) / 70) % 1 + 1) % 1;
      ctx.beginPath();
      ctx.strokeStyle = hexToRgba(palette.arcFocus, (1 - warmPhase) * (selected ? 0.42 : 0.3));
      ctx.lineWidth = Math.max(1.1, unit * (selected ? 2.2 : 1.6));
      ctx.arc(px, py, base * (0.5 + warmPhase * 2.05), 0, Math.PI * 2);
      ctx.stroke();
      // Core dot.
      ctx.beginPath();
      ctx.fillStyle = selected ? palette.hub : palette.hubCore;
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

    /* --------------------------------------------------- interactive network --
       The bezier spread arcs and the hub dots are real click targets: the stage
       captures the pointer, tests the drawn geometry and reports the trend behind
       the line, so a click on a moving arc opens its spread evidence instead of
       only reacting to the country polygon underneath. */
    function arcHitAt(cx, cy) {
      let best = null;
      if (state.flows) {
        (state.flows.arcs || []).filter((arc) => !arc.dim && !arc.same).forEach((arc) => flowPath(arc).forEach((point) => {
          const distance = Math.hypot(point.x - cx, point.y - cy);
          if (distance <= 9 && (!best || distance < best.distance)) best = { kind: "arc", distance, from: arc.from, to: arc.to, topic: arc.topics[0] || "", topics: arc.topics, directed: true, leadMs: Number(arc.leadMs) || 0, arcKind: "flow", platform: "" };
        }));
        return best;
      }
      const groups = [state.arcs.focus || [], state.arcs.ambient || []];
      groups.forEach((list) => {
        list.forEach((arc) => {
          const from = resolvePoint(arc.from);
          const to = resolvePoint(arc.to);
          if (!from || !to) return;
          const curve = quadraticArc(from, to, { curvature: arc.kind === "network" ? 0.22 : arc.kind === "focus" ? 0.32 : 0.28 });
          for (let step = 0; step <= 26; step += 1) {
            const point = pointOnQuadratic(curve, step / 26);
            const distance = Math.hypot(sx(point.x) - cx, sy(point.y) - cy);
            if (distance <= 9 && (!best || distance < best.distance)) {
              best = {
                kind: "arc", distance,
                from: String(arc.from || "").toUpperCase(), to: String(arc.to || "").toUpperCase(),
                topic: (arc.topics && typeof arc.topics.values === "function" ? [...arc.topics.values()][0] : arc.topic) || "",
                topics: arc.topics && typeof arc.topics.values === "function" ? [...arc.topics.values()] : (arc.topic ? [arc.topic] : []),
                directed: Boolean(arc.directed), leadMs: Number(arc.leadMs) || 0,
                arcKind: arc.kind || "shared",
                platform: arc.platform?.label || ""
              };
            }
          }
        });
      });
      return best;
    }
    function hubHitAt(cx, cy) {
      let best = null;
      if (state.flows) {
        Object.values(flowSpots()).forEach((node) => {
          const distance = Math.hypot(node.x - cx, node.y - cy);
          if (distance <= Math.max(13, node.r + 3) && (!best || distance < best.distance)) best = { kind: "hub", distance, code: node.code };
        });
        return best;
      }
      state.points.forEach((point) => {
        if (!point || !point.code) return;
        const distance = Math.hypot(sx(point.x) - cx, sy(point.y) - cy);
        if (distance <= Math.max(13, unit * 15) && (!best || distance < best.distance)) {
          best = { kind: "hub", distance, code: String(point.code).toUpperCase() };
        }
      });
      return best;
    }
    function hitTest(clientX, clientY) {
      const rect = canvas.getBoundingClientRect();
      const x = clientX - rect.left, y = clientY - rect.top;
      if (x < 0 || y < 0 || x > rect.width || y > rect.height) return null;
      return hubHitAt(x, y) || arcHitAt(x, y) || null;
    }
    /* Hub/arc taps are resolved by the unified gesture handler above, which only
       reports a clue when the pointer did not move (a drag is always a pan). */

    function paint(time) {
      if (!staticLayer) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);
      // Blit the cached zoom-space bitmap at the current pan offset and zoom scale.
      // Panning never rebuilds this layer, so dragging stays a single drawImage.
      const s = view.k / staticK;
      const region = staticRegion;
      const partial = region.x > 0 || region.y > 0 || region.w < width * staticK - 0.5 || region.h < height * staticK - 0.5;
      if (partial) {
        // Outside the cached region (mid-gesture) show the deep ocean, never a hole.
        ctx.fillStyle = palette.ocean2;
        ctx.fillRect(0, 0, width, height);
        const vx = -view.tx / s, vy = -view.ty / s, vw = width / s, vh = height / s;
        const covered = vx >= region.x - 1 && vy >= region.y - 1 && vx + vw <= region.x + region.w + 1 && vy + vh <= region.y + region.h + 1;
        if (!covered && !staticRebuildTimer) requestStaticRebuild(40);
      }
      ctx.drawImage(staticLayer, 0, 0, staticLayer.width, staticLayer.height, view.tx + region.x * s, view.ty + region.y * s, region.w * s, region.h * s);

      if (state.flows) {
        const colors = flowColors(palette);
        (state.flows.arcs || []).forEach((arc) => drawFlowLine(ctx, flowPath(arc), arc, time, colors, prefersReduced));
        const spots = flowSpots();
        drawFlowLeads(ctx, spots, colors);
        state.flowLabels = drawFlowNodes(ctx, state.flows.nodes, (code) => spots[code] || null, colors, { width, height });
        return;
      }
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
      easeViewTowardGoal();
      paint((now - started) / 1000);
      if (!prefersReduced) raf = window.requestAnimationFrame(frame);
    }
    function stop() {
      disposed = true;
      if (raf) window.cancelAnimationFrame(raf);
      raf = 0;
      if (staticRebuildTimer) { clearTimeout(staticRebuildTimer); staticRebuildTimer = 0; }
      if (suppressTimer) { clearTimeout(suppressTimer); suppressTimer = 0; }
      // A repaint replaces the canvas: drop the window-level gesture listeners so
      // detached map instances cannot linger between dashboard repaints.
      if (typeof window !== "undefined") {
        window.removeEventListener("pointermove", onStagePointerMovePan);
        window.removeEventListener("pointerup", onStagePointerUpPan);
        window.removeEventListener("pointercancel", onStagePointerUpPan);
      }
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
        if (zoomStage) {
          zoomStage.removeEventListener("wheel", onStageWheel);
          zoomStage.removeEventListener("pointerdown", onStagePointerDownPan);
        }
        if (typeof window !== "undefined") {
          window.removeEventListener("pointermove", onStagePointerMovePan);
          window.removeEventListener("pointerup", onStagePointerUpPan);
          window.removeEventListener("pointercancel", onStagePointerUpPan);
        }
        activePointers.clear();
        dragState = null;
        pinchState = null;
        try { zoomStage?.classList.remove("is-panning", "is-pinching"); } catch (_) {}
        stop();
        try { resizeObserver?.disconnect(); } catch (_) {}
        try { themeObserver?.disconnect(); } catch (_) {}
        try { document.removeEventListener?.("nexus:theme-change", refreshPalette); } catch (_) {}
      },
      hitTest,
      zoomIn, zoomOut, zoomReset,
      getZoom: () => goal.k,
      getView: () => ({ k: view.k, tx: view.tx, ty: view.ty }),
      setZoom: (value) => setGoal({ k: Number(value) || 1, tx: 0, ty: 0 }, true),
      getState() {
        return {
          dotCount: dots.length, width, height, zoom: view.k, tx: view.tx, ty: view.ty,
          goalZoom: goal.k, goalTx: goal.tx, goalTy: goal.ty, staticZoom: staticK,
          selectedRegion: state.selectedRegion, activeTopic: state.activeTopic || "",
          flowArcs: state.flows ? (state.flows.arcs || []).length : null, flowLabels: state.flowLabels || 0,
          ambientArcs: state.arcs.ambient || [], focusArcs: state.arcs.focus || [], reducedMotion: prefersReduced,
          theme: palette.themeId, isLight: palette.isLight,
          palette: {
            ocean1: palette.ocean1, ocean2: palette.ocean2, ocean3: palette.ocean3,
            land1: palette.land1, land2: palette.land2, land3: palette.land3,
            landAlpha: palette.landAlpha, dot: palette.dot, coast: palette.coast,
            hub: palette.hub, arcA: palette.arcA, arcFocus: palette.arcFocus
          }
        };
      },
      /* Re-read the theme palette and repaint (called by the theme observer, the
         nexus:theme-change event, or a host that swaps the theme attribute). */
      refreshTheme() { return refreshPalette(); },
      setTopic(topicKey) {
        state.activeTopic = String(topicKey || "");
        paint();
      },
      setFlows(flows) {
        state.flows = flows || null;
        ensureSize();
        if (prefersReduced) paint(0);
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
      },
      /* Center the view on a country anchor (configured hub or outline anchor) so the
         detail panel's "지도에서 국가 보기" can bring a dot-less country (e.g. RU) into focus. */
      focus(code) {
        const point = resolvePoint(code);
        if (!point) return false;
        ensureSize();
        const k = 2.2;
        setGoal({ k, tx: width / 2 - (point.x / VIEW_WIDTH) * width * k, ty: height / 2 - (point.y / VIEW_HEIGHT) * height * k });
        return true;
      }
    };
    canvas.__nexusMapHandle = handle;
    return handle;
  }

  /* ------------------------------------------------------------ globe view --
   * Optional "지구본" projection of the same map (2026-12-21): an orthographic globe
   * that reuses the country outlines, the market points, the shared-topic arcs
   * (thickness, direction arrow, topic tooltip) and the same theme palette. The flat
   * map stays the default; the dashboard only swaps which canvas is visible. */
  const MAP_LON = (x) => (x - 20) / 960 * 360 - 180;
  const MAP_LAT = (y) => 90 - (y - 18) / 464 * 180;
  const LON_X = (lon) => 20 + (lon + 180) / 360 * 960;
  const LAT_Y = (lat) => 18 + (90 - lat) / 180 * 464;
  const DEG = Math.PI / 180;
  function mapPointToLonLat(point) { return point ? { lon: MAP_LON(point.x), lat: MAP_LAT(point.y) } : null; }
  function lonLatToMapPoint(lon, lat) { return { x: LON_X(lon), y: LAT_Y(lat) }; }
  function unitVector(lon, lat) {
    const l = lon * DEG, p = lat * DEG;
    return [Math.cos(p) * Math.cos(l), Math.cos(p) * Math.sin(l), Math.sin(p)];
  }
  /* Great-circle samples between two lon/lat points (slerp on the unit sphere). */
  function greatCircle(a, b, steps = 32) {
    const u = unitVector(a.lon, a.lat), v = unitVector(b.lon, b.lat);
    const dot = Math.max(-1, Math.min(1, u[0] * v[0] + u[1] * v[1] + u[2] * v[2]));
    const omega = Math.acos(dot);
    const out = [];
    for (let i = 0; i <= steps; i += 1) {
      const t = i / steps;
      let w1 = 1 - t, w2 = t;
      if (omega > 1e-6) { w1 = Math.sin((1 - t) * omega) / Math.sin(omega); w2 = Math.sin(t * omega) / Math.sin(omega); }
      const x = w1 * u[0] + w2 * v[0], y = w1 * u[1] + w2 * v[1], z = w1 * u[2] + w2 * v[2];
      const n = Math.hypot(x, y, z) || 1;
      out.push({ t, v: [x / n, y / n, z / n] });
    }
    return { points: out, angle: omega };
  }
  /* Rotation + orthographic projection. Returns screen x/y and depth (z > 0 faces
     the viewer). `r` lifts a point above the surface (arcs fly over the globe). */
  function globeProject(vec, center, radius, cx, cy, r = 1) {
    const l0 = center.lon * DEG, p0 = center.lat * DEG;
    const cl = Math.cos(-l0), sl = Math.sin(-l0);
    const x1 = vec[0] * cl - vec[1] * sl, y1 = vec[0] * sl + vec[1] * cl, z1 = vec[2];
    const cp = Math.cos(p0), sp = Math.sin(p0);
    const depth = x1 * cp + z1 * sp;
    const up = -x1 * sp + z1 * cp;
    return { x: cx + y1 * radius * r, y: cy - up * radius * r, z: depth, r };
  }
  function globeInvert(px, py, center, radius, cx, cy) {
    const x = (px - cx) / radius, y = (cy - py) / radius;
    const rho = Math.hypot(x, y);
    if (rho > 1) return null;
    const c = Math.asin(rho);
    const p0 = center.lat * DEG;
    const lat = rho < 1e-9 ? p0 : Math.asin(Math.cos(c) * Math.sin(p0) + (y * Math.sin(c) * Math.cos(p0)) / rho);
    const lon = center.lon * DEG + Math.atan2(x * Math.sin(c), rho * Math.cos(p0) * Math.cos(c) - y * Math.sin(p0) * Math.sin(c));
    let lonDeg = lon / DEG;
    while (lonDeg > 180) lonDeg -= 360;
    while (lonDeg < -180) lonDeg += 360;
    return { lon: lonDeg, lat: lat / DEG };
  }
  /* View memory survives dashboard re-renders (a country click repaints the map). */
  const GLOBE_MEMORY = { lon: 127, lat: 24, k: 1, selected: "" };
  /* 자전과 같은 자동 회전: 경도축으로만 서→동(화면 왼쪽→오른쪽)으로 아주 느리게,
     About one revolution every three minutes (2°/s). A click or drag stops it. */
  const GLOBE_AUTO_ROTATE_DEG_PER_SEC = 2;
  let globeDotsCache = null;
  function globeLandDots(countries) {
    const list = Array.isArray(countries) ? countries : [];
    if (globeDotsCache && globeDotsCache.count === list.length) return globeDotsCache.dots;
    const raw = landDots(list, 2.2);
    const dots = [];
    raw.forEach((dot, index) => {
      const lat = MAP_LAT(dot.y);
      // Equirectangular rows crowd the poles: thin them by cos(lat) so the globe
      // keeps an even particle density.
      if ((hashString(String(index)) % 1000) / 1000 > Math.cos(lat * DEG) + 0.08) return;
      dots.push({ x: dot.x, y: dot.y, v: unitVector(MAP_LON(dot.x), lat), code: "" });
    });
    globeDotsCache = { count: list.length, dots };
    return dots;
  }

  function mountGlobe(canvas, options = {}) {
    if (!canvas || typeof canvas.getContext !== "function") return null;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    if (canvas.__nexusGlobeHandle && typeof canvas.__nexusGlobeHandle.dispose === "function") canvas.__nexusGlobeHandle.dispose();
    const state = {
      countries: options.countries || [],
      points: Array.isArray(options.points) ? options.points : [],
      extraPoints: options.extraPoints || {},
      arcs: options.arcs || { ambient: [], focus: [] },
      selectedRegion: String(options.selectedRegion || "").toUpperCase(),
      activeTopic: options.activeTopic || ""
    };
    const shapes = countryShapes(state.countries);
    const pointByCode = new Map(state.points.map((point) => [String(point.code).toUpperCase(), point]));
    const resolvePoint = (code) => {
      const key = String(code || "").toUpperCase();
      return pointByCode.get(key) || state.extraPoints[key] || null;
    };
    const tr = typeof options.tr === "function" ? options.tr : (value) => value;
    const nameOf = (code) => (typeof options.nameOf === "function" ? options.nameOf(code) : "") || code;
    const readVar = (name) => {
      try { return window.getComputedStyle(canvas).getPropertyValue(name); } catch (_) { return ""; }
    };
    let palette = readPalette(readVar, currentThemeId(typeof document !== "undefined" ? document : null));
    const dots = globeLandDots(state.countries);
    const landRings = shapes.map((shape) => ({ code: shape.code, rings: shape.rings.map((ring) => ring.map((p) => unitVector(MAP_LON(Array.isArray(p) ? p[0] : p.x), MAP_LAT(Array.isArray(p) ? p[1] : p.y)))) }));
    const litCodes = new Set();
    // Countries with collected data glow in the hub colour, like the flat map.
    function markLitDots() {
      const lit = new Set();
      state.points.forEach((point) => { if (["observed", "stale_only", "source_failed", "scanned_no_signals"].includes(point.status)) lit.add(String(point.code).toUpperCase()); });
      if (state.selectedRegion) lit.add(state.selectedRegion);
      litCodes.clear(); lit.forEach((code) => litCodes.add(code));
      const litShapes = shapes.filter((shape) => lit.has(shape.code));
      dots.forEach((dot) => {
        dot.code = "";
        for (let i = 0; i < litShapes.length; i += 1) {
          const b = litShapes[i].bbox;
          if (dot.x < b[0] || dot.x > b[2] || dot.y < b[1] || dot.y > b[3]) continue;
          if (pointInRings(dot.x, dot.y, litShapes[i].rings)) { dot.code = litShapes[i].code; break; }
        }
      });
    }
    markLitDots();

    const view = { lon: GLOBE_MEMORY.lon, lat: GLOBE_MEMORY.lat, k: GLOBE_MEMORY.k };
    let target = null;
    // A newly selected market that sits away from the centre turns to the front.
    if (state.selectedRegion && state.selectedRegion !== GLOBE_MEMORY.selected) {
      const ll = mapPointToLonLat(resolvePoint(state.selectedRegion));
      if (ll) target = { lon: ll.lon, lat: Math.max(-60, Math.min(60, ll.lat)) };
    }
    GLOBE_MEMORY.selected = state.selectedRegion;
    let width = 0, height = 0, dpr = 1, radius = 1, cx = 0, cy = 0;
    let active = false, raf = 0, disposed = false;
    let autoRotate = options.autoRotate !== false;
    let lastFrameAt = 0;
    const started = typeof performance !== "undefined" ? performance.now() : Date.now();
    const remember = () => { GLOBE_MEMORY.lon = view.lon; GLOBE_MEMORY.lat = view.lat; GLOBE_MEMORY.k = view.k; };
    const syncAutoRotate = () => { try { options.onAutoRotateChange?.(autoRotate); } catch (_) {} };

    function ensureSize() {
      const rect = canvas.getBoundingClientRect();
      const w = Math.max(1, Math.round(rect.width || 0)), h = Math.max(1, Math.round(rect.height || 0));
      const nextDpr = Math.min(2, (typeof window !== "undefined" && window.devicePixelRatio) || 1);
      if (w !== width || h !== height || nextDpr !== dpr) {
        width = w; height = h; dpr = nextDpr;
        canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
      }
      radius = Math.min(width, height) * 0.46 * view.k;
      cx = width / 2; cy = height / 2;
    }
    const project = (vec, r = 1) => globeProject(vec, view, radius, cx, cy, r);
    const visible = (p) => p.z > 0 || ((p.x - cx) ** 2 + (p.y - cy) ** 2) > (radius * radius);

    function arcPath(arc) {
      const a = mapPointToLonLat(resolvePoint(arc.from)), b = mapPointToLonLat(resolvePoint(arc.to));
      if (!a || !b) return null;
      const gc = greatCircle(a, b, 40);
      const lift = 0.03 + Math.min(0.1, gc.angle * 0.07);
      return gc.points.map((sample) => project(sample.v, 1 + lift * Math.sin(Math.PI * sample.t)));
    }

    let globeSpots = {};
    function globeFlowPath(arc) {
      /* bend each line toward the laid-out rings, so it still starts and ends at them */
      const full = arcPath(arc) || [], a0 = globeSpots[arc.from], b0 = globeSpots[arc.to], last = Math.max(1, full.length - 1);
      const shift = (spot, axis) => (spot ? spot[axis] - spot.home[axis] : 0);
      const path = full.map((point, index) => { const t = index / last; return { ...point, x: point.x + shift(a0, "x") * (1 - t) + shift(b0, "x") * t, y: point.y + shift(a0, "y") * (1 - t) + shift(b0, "y") * t, seen: visible(point) }; }).filter((point) => point.seen);
      if (path.length < 3) return [];
      const nodes = state.flows?.nodes || {}, a = path[0], b = path[path.length - 1];
      return path.filter((point) => Math.hypot(point.x - a.x, point.y - a.y) >= (nodes[arc.from]?.radius || 6) + 3 && Math.hypot(point.x - b.x, point.y - b.y) >= (nodes[arc.to]?.radius || 6) + 4);
    }

    function drawGlobeBase() {
      ctx.fillStyle = palette.ocean3;
      ctx.fillRect(0, 0, width, height);
      const halo = ctx.createRadialGradient(cx, cy, radius * 0.92, cx, cy, radius * 1.16);
      halo.addColorStop(0, hexToRgba(palette.arcA, palette.isLight ? 0.18 : 0.26));
      halo.addColorStop(1, hexToRgba(palette.arcA, 0));
      ctx.fillStyle = halo;
      ctx.beginPath(); ctx.arc(cx, cy, radius * 1.16, 0, Math.PI * 2); ctx.fill();
      const ocean = ctx.createRadialGradient(cx - radius * 0.35, cy - radius * 0.35, radius * 0.1, cx, cy, radius);
      ocean.addColorStop(0, palette.ocean1);
      ocean.addColorStop(0.7, palette.ocean2);
      ocean.addColorStop(1, palette.ocean3);
      ctx.fillStyle = ocean;
      ctx.beginPath(); ctx.arc(cx, cy, radius, 0, Math.PI * 2); ctx.fill();
      // Graticule every 30°: a quiet cue that the sphere turns.
      ctx.strokeStyle = hexToRgba(palette.coast, palette.isLight ? 0.14 : 0.08);
      ctx.lineWidth = 1;
      const line = (samples) => {
        let drawing = false;
        ctx.beginPath();
        samples.forEach((ll) => {
          const p = project(unitVector(ll[0], ll[1]));
          if (p.z <= 0) { drawing = false; return; }
          if (drawing) ctx.lineTo(p.x, p.y); else { ctx.moveTo(p.x, p.y); drawing = true; }
        });
        ctx.stroke();
      };
      for (let lon = -180; lon < 180; lon += 30) line(Array.from({ length: 37 }, (_, i) => [lon, -90 + i * 5]));
      for (let lat = -60; lat <= 60; lat += 30) line(Array.from({ length: 73 }, (_, i) => [-180 + i * 5, lat]));
      // Light theme: pale particles vanish on a pale ocean, so draw real continents
      // with borders. Points behind the sphere are pushed onto its edge.
      if (palette.isLight) {
        ctx.lineWidth = 0.8;
        ctx.lineJoin = "round";
        landRings.forEach((land) => {
          ctx.beginPath();
          land.rings.forEach((ring) => {
            const pts = ring.map((v) => project(v));
            if (!pts.some((p) => p.z > 0)) return;
            pts.forEach((p, i) => {
              let x = p.x, y = p.y;
              if (p.z <= 0) { const len = Math.hypot(x - cx, y - cy) || 1; x = cx + (x - cx) / len * radius; y = cy + (y - cy) / len * radius; }
              if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y);
            });
            ctx.closePath();
          });
          const picked = land.code === state.selectedRegion;
          ctx.fillStyle = picked ? hexToRgba(palette.arcFocus, 0.55) : litCodes.has(land.code) ? hexToRgba(palette.hub, 0.42) : hexToRgba(palette.land2, 0.95);
          ctx.fill("evenodd");
          ctx.strokeStyle = hexToRgba(palette.coast, 0.5);
          ctx.stroke();
        });
      }
      // Land particles, shaded towards the limb; countries with data glow.
      const size = Math.max(1.1, Math.min(2.6, radius / 170));
      const buckets = [[], [], [], []], litBucket = [], selBucket = [];
      (palette.isLight ? [] : dots).forEach((dot) => {
        const p = project(dot.v);
        if (p.z <= 0.02) return;
        if (dot.code && dot.code === state.selectedRegion) selBucket.push(p);
        else if (dot.code) litBucket.push(p);
        else buckets[Math.min(3, Math.floor(p.z * 4))].push(p);
      });
      const fillDots = (list, color, alpha) => {
        if (!list.length) return;
        ctx.fillStyle = hexToRgba(color, alpha);
        ctx.beginPath();
        list.forEach((p) => ctx.rect(p.x - size / 2, p.y - size / 2, size * (0.6 + 0.4 * p.z), size));
        ctx.fill();
      };
      buckets.forEach((list, i) => fillDots(list, palette.land1, (0.22 + i * 0.16) * Math.max(0.6, palette.landAlpha * 1.6)));
      fillDots(litBucket, palette.hub, 0.82);
      fillDots(selBucket, palette.arcFocus, 0.95);
      // Rim light.
      ctx.strokeStyle = hexToRgba(palette.arcA, palette.isLight ? 0.35 : 0.42);
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(cx, cy, radius, 0, Math.PI * 2); ctx.stroke();
    }

    function strokeGlobeArc(arc, time, focus) {
      const path = arcPath(arc);
      if (!path) return;
      const dimmed = Boolean(state.activeTopic) && !focus && !(arc.topics && typeof arc.topics.has === "function" && arc.topics.has(state.activeTopic));
      const thick = 1 + Math.min(3, Math.max(0, (Number(arc.topicCount) || 1) - 1)) * 0.45;
      const color = focus ? palette.arcFocus : (arc.platform && arc.platform.color) || palette.arcA;
      ctx.save();
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      if (dimmed) ctx.globalAlpha = 0.14;
      const trace = () => {
        ctx.beginPath();
        let drawing = false;
        path.forEach((p) => {
          if (!visible(p)) { drawing = false; return; }
          if (drawing) ctx.lineTo(p.x, p.y); else { ctx.moveTo(p.x, p.y); drawing = true; }
        });
      };
      trace();
      ctx.strokeStyle = hexToRgba(color, 0.28);
      ctx.lineWidth = (focus ? 7 : 4.5) * thick;
      ctx.stroke();
      ctx.strokeStyle = hexToRgba(color, 0.95);
      ctx.lineWidth = (focus ? 2.2 : 1.6) * thick;
      ctx.shadowColor = hexToRgba(color, 0.9);
      ctx.shadowBlur = focus ? 16 : 9;
      ctx.stroke();
      ctx.shadowBlur = 0;
      if (arc.directed) {
        const tip = path[Math.round(path.length * 0.96) - 1], back = path[Math.round(path.length * 0.88) - 1];
        if (tip && back && visible(tip)) {
          const angle = Math.atan2(tip.y - back.y, tip.x - back.x);
          const size = 8 * Math.min(1.4, thick);
          ctx.fillStyle = hexToRgba(focus ? palette.arcFocus2 : palette.arcA, 1);
          ctx.beginPath();
          ctx.moveTo(tip.x, tip.y);
          ctx.lineTo(tip.x - size * Math.cos(angle - 0.45), tip.y - size * Math.sin(angle - 0.45));
          ctx.lineTo(tip.x - size * Math.cos(angle + 0.45), tip.y - size * Math.sin(angle + 0.45));
          ctx.closePath(); ctx.fill();
        }
      }
      if (!dimmed) {
        const speed = focus ? 0.46 : 0.26;
        const offset = (hashString(arc.id || arc.from + arc.to) % 1000) / 1000;
        for (let n = 0; n < 3; n += 1) {
          const t = ((time * speed + offset + n / 3) % 1 + 1) % 1;
          const p = path[Math.min(path.length - 1, Math.round(t * (path.length - 1)))];
          if (!p || !visible(p)) continue;
          ctx.fillStyle = hexToRgba(focus ? palette.arcFocus2 : palette.arcA, 1);
          ctx.beginPath(); ctx.arc(p.x, p.y, focus ? 3 : 2.2, 0, Math.PI * 2); ctx.fill();
        }
      }
      ctx.restore();
    }

    function drawGlobeHub(point, time) {
      const ll = mapPointToLonLat(point);
      const p = project(unitVector(ll.lon, ll.lat));
      if (p.z <= 0.05) return;
      const code = String(point.code).toUpperCase();
      const selected = code === state.selectedRegion;
      const status = String(point.status || "");
      const live = status === "observed";
      const color = selected ? palette.arcFocus : live ? palette.hub : palette.arcB;
      const pulse = selected ? 6 + Math.sin(time * 3) * 2 : 0;
      ctx.save();
      ctx.globalAlpha = 0.4 + 0.6 * p.z;
      if (selected) {
        ctx.strokeStyle = hexToRgba(palette.arcFocus2, 0.9);
        ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.arc(p.x, p.y, 7 + pulse, 0, Math.PI * 2); ctx.stroke();
      }
      ctx.fillStyle = hexToRgba(color, live || selected ? 1 : 0.7);
      ctx.shadowColor = hexToRgba(color, 1);
      ctx.shadowBlur = live || selected ? 10 : 0;
      ctx.beginPath(); ctx.arc(p.x, p.y, selected ? 4.6 : live ? 3.6 : 2.6, 0, Math.PI * 2); ctx.fill();
      ctx.shadowBlur = 0;
      if (selected || (live && p.z > 0.35)) {
        ctx.font = `${selected ? 700 : 600} ${selected ? 12 : 10}px Inter, system-ui, sans-serif`;
        ctx.textAlign = "left"; ctx.textBaseline = "middle";
        const label = nameOf(code);
        ctx.lineWidth = 3;
        ctx.strokeStyle = hexToRgba(palette.ocean3, 0.85);
        ctx.strokeText(label, p.x + 7, p.y - 7);
        ctx.fillStyle = selected ? hexToRgba(palette.arcFocus2, 1) : hexToRgba(palette.coast, 0.92);
        ctx.fillText(label, p.x + 7, p.y - 7);
      }
      ctx.restore();
    }

    function paint(time) {
      ensureSize();
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      drawGlobeBase();
      if (state.flows) {
        const colors = flowColors(palette);
        globeSpots = spreadFlowNodes(state.flows.nodes, (code) => {
          const ll = mapPointToLonLat(resolvePoint(code)); if (!ll) return null;
          const p = project(unitVector(ll.lon, ll.lat)); return { x: p.x, y: p.y, visible: p.z > 0.05 };
        });
        (state.flows.arcs || []).forEach((arc) => drawFlowLine(ctx, globeFlowPath(arc), arc, time, colors, false));
        drawFlowLeads(ctx, globeSpots, colors);
        drawFlowNodes(ctx, state.flows.nodes, (code) => globeSpots[code] || null, colors, { width, height });
        return;
      }
      (state.arcs.ambient || []).forEach((arc) => strokeGlobeArc(arc, time, false));
      (state.arcs.focus || []).forEach((arc) => strokeGlobeArc(arc, time, true));
      state.points.forEach((point) => drawGlobeHub(point, time));
      if (state.selectedRegion && !pointByCode.has(state.selectedRegion) && state.extraPoints[state.selectedRegion]) {
        const c = state.extraPoints[state.selectedRegion];
        drawGlobeHub({ code: state.selectedRegion, x: c.x, y: c.y, status: "observed" }, time);
      }
    }
    function step() {
      if (target) {
        let dLon = target.lon - view.lon;
        while (dLon > 180) dLon -= 360;
        while (dLon < -180) dLon += 360;
        const dLat = target.lat - view.lat;
        view.lon += dLon * 0.12; view.lat += dLat * 0.12;
        if (Math.abs(dLon) < 0.05 && Math.abs(dLat) < 0.05) { view.lon = target.lon; view.lat = target.lat; target = null; }
        remember();
      }
    }
    function frame(now) {
      if (disposed || !canvas.isConnected) { stopLoop(); return; }
      if (!active) { raf = 0; return; }
      const dt = lastFrameAt ? Math.min(0.1, Math.max(0, (now - lastFrameAt) / 1000)) : 0;
      lastFrameAt = now;
      step();
      /* 자전: latitude stays fixed; only the longitude turns, slowly and steadily,
         in the Earth's rotation direction (surface flows west → east across the view). */
      if (autoRotate && !drag && !target && dt > 0) {
        let lon = view.lon - dt * GLOBE_AUTO_ROTATE_DEG_PER_SEC;
        while (lon > 180) lon -= 360;
        while (lon < -180) lon += 360;
        view.lon = lon;
        remember();
      }
      paint((now - started) / 1000);
      raf = window.requestAnimationFrame(frame);
    }
    function stopLoop() { if (raf) window.cancelAnimationFrame(raf); raf = 0; }
    function startLoop() { if (!raf && active && !disposed) raf = window.requestAnimationFrame(frame); }

    /* Hit testing: market point → arc → country under the cursor. */
    function hubAt(x, y) {
      let best = null;
      if (state.flows) {
        Object.values(globeSpots).forEach((node) => {
          const d = Math.hypot(node.x - x, node.y - y);
          if (node.visible && d <= Math.max(12, node.r + 3) && (!best || d < best.distance)) best = { kind: "hub", distance: d, code: node.code };
        });
        return best;
      }
      const list = state.points.slice();
      if (state.selectedRegion && !pointByCode.has(state.selectedRegion) && state.extraPoints[state.selectedRegion]) {
        list.push({ code: state.selectedRegion, ...state.extraPoints[state.selectedRegion] });
      }
      list.forEach((point) => {
        const ll = mapPointToLonLat(point);
        if (!ll) return;
        const p = project(unitVector(ll.lon, ll.lat));
        if (p.z <= 0.05) return;
        const d = Math.hypot(p.x - x, p.y - y);
        if (d <= 12 && (!best || d < best.distance)) best = { kind: "hub", distance: d, code: String(point.code).toUpperCase() };
      });
      return best;
    }
    function arcAt(x, y) {
      let best = null;
      if (state.flows) {
        (state.flows.arcs || []).filter((arc) => !arc.dim && !arc.same).forEach((arc) => globeFlowPath(arc).forEach((p) => {
          const d = Math.hypot(p.x - x, p.y - y);
          if (d <= 8 && (!best || d < best.distance)) best = { kind: "arc", distance: d, from: arc.from, to: arc.to, topic: arc.topics[0] || "", topics: arc.topics, directed: true, leadMs: Number(arc.leadMs) || 0, arcKind: "flow", platform: "" };
        }));
        return best;
      }
      [state.arcs.focus || [], state.arcs.ambient || []].forEach((list) => list.forEach((arc) => {
        const path = arcPath(arc);
        if (!path) return;
        path.forEach((p) => {
          if (!visible(p)) return;
          const d = Math.hypot(p.x - x, p.y - y);
          if (d <= 8 && (!best || d < best.distance)) {
            const topics = arc.topics && typeof arc.topics.values === "function" ? [...arc.topics.values()] : (arc.topic ? [arc.topic] : []);
            best = { kind: "arc", distance: d, from: String(arc.from || "").toUpperCase(), to: String(arc.to || "").toUpperCase(),
              topic: topics[0] || "", topics, directed: Boolean(arc.directed), leadMs: Number(arc.leadMs) || 0,
              arcKind: arc.kind || "shared", platform: arc.platform?.label || "" };
          }
        });
      }));
      return best;
    }
    function countryAt(x, y) {
      const ll = globeInvert(x, y, view, radius, cx, cy);
      if (!ll) return "";
      const m = lonLatToMapPoint(ll.lon, ll.lat);
      for (let i = 0; i < shapes.length; i += 1) {
        const b = shapes[i].bbox;
        if (m.x < b[0] || m.x > b[2] || m.y < b[1] || m.y > b[3]) continue;
        if (pointInRings(m.x, m.y, shapes[i].rings)) return shapes[i].code;
      }
      return "";
    }
    function hitTest(clientX, clientY) {
      const rect = canvas.getBoundingClientRect();
      const x = clientX - rect.left, y = clientY - rect.top;
      ensureSize();
      const hit = hubAt(x, y) || arcAt(x, y);
      if (hit) return hit;
      const code = countryAt(x, y);
      return code ? { kind: "country", code } : null;
    }

    const stage = canvas.parentElement;
    let tip = null;
    const hideTip = () => { if (tip) tip.hidden = true; };
    const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
    function showTip(hit, clientX, clientY) {
      if (!stage || !hit || hit.kind !== "arc") { hideTip(); return; }
      if (!tip) {
        tip = document.createElement("div");
        tip.className = "ngi-arc-tip ngi-globe-tip";
        tip.setAttribute("role", "tooltip");
        stage.appendChild(tip);
      }
      const topics = (hit.topics || []).filter(Boolean);
      const hours = hit.leadMs ? Math.max(1, Math.round(hit.leadMs / 3600000)) : 0;
      const lead = hit.directed
        ? `${esc(nameOf(hit.from))}${esc(tr("에서 먼저 관측"))} (${hours}${esc(tr("시간 앞섬"))})`
        : esc(tr("관측 시각 차이 없음 · 방향 없음"));
      tip.innerHTML = `<strong>${esc(nameOf(hit.from))} ${hit.directed ? "→" : "↔"} ${esc(nameOf(hit.to))}</strong>`
        + `<span>${esc(tr("공유 주제"))} ${topics.length}${esc(tr("개"))}</span>`
        + `<ul>${topics.slice(0, 5).map((topic) => `<li>${esc(topic)}</li>`).join("")}${topics.length > 5 ? `<li>+${topics.length - 5}</li>` : ""}</ul>`
        + `<small>${lead}</small>`;
      tip.hidden = false;
      const box = stage.getBoundingClientRect();
      tip.style.left = Math.min(Math.max(8, clientX - box.left + 14), Math.max(8, box.width - 280)) + "px";
      tip.style.top = Math.min(Math.max(8, clientY - box.top + 14), Math.max(8, box.height - 160)) + "px";
    }

    let drag = null;
    const onDown = (event) => {
      if (event.button !== undefined && event.button !== 0) return;
      stopAutoRotate();
      target = null;
      drag = { id: event.pointerId, x: event.clientX, y: event.clientY, lon: view.lon, lat: view.lat, moved: false };
      try { canvas.setPointerCapture(event.pointerId); } catch (_) {}
      canvas.classList.add("is-dragging");
      // The flat map pans from the same stage: keep its gesture handlers out.
      event.stopPropagation();
      event.preventDefault();
    };
    const onMove = (event) => {
      event.stopPropagation();
      if (drag && event.pointerId === drag.id) {
        const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
        if (Math.hypot(dx, dy) > 4) drag.moved = true;
        const perPx = 180 / Math.PI / Math.max(40, radius);
        view.lon = drag.lon - dx * perPx;
        view.lat = Math.max(-80, Math.min(80, drag.lat + dy * perPx));
        remember();
        hideTip();
        if (!active || !raf) paint(0);
        return;
      }
      if (event.pointerType === "touch") return;
      const hit = hitTest(event.clientX, event.clientY);
      showTip(hit && hit.kind === "arc" ? hit : null, event.clientX, event.clientY);
      canvas.style.cursor = hit ? "pointer" : "grab";
    };
    const onUp = (event) => {
      if (!drag || event.pointerId !== drag.id) return;
      stopAutoRotate();
      const wasDrag = drag.moved;
      drag = null;
      canvas.classList.remove("is-dragging");
      try { canvas.releasePointerCapture(event.pointerId); } catch (_) {}
      if (wasDrag || event.type === "pointercancel") return;
      const hit = hitTest(event.clientX, event.clientY);
      if (!hit) return;
      if (state.flows) { if (hit.kind === "arc") showTip(hit, event.clientX, event.clientY); document.dispatchEvent(new CustomEvent("nexus:flow-hit", { detail: hit })); return; }
      if (hit.kind === "arc") { showTip(hit, event.clientX, event.clientY); options.onHit?.(hit); return; }
      options.onSelect?.(hit.code);
    };
    const onWheel = (event) => {
      event.preventDefault();
      event.stopPropagation();
      stopAutoRotate();
      view.k = Math.max(0.7, Math.min(3.2, view.k * Math.exp(-event.deltaY * 0.0015)));
      remember();
      if (!raf) paint(0);
    };
    const onLeave = () => { if (!drag) hideTip(); };
    function setAutoRotate(on) {
      autoRotate = Boolean(on);
      lastFrameAt = 0;
      syncAutoRotate();
      if (autoRotate) startLoop();
      else if (!raf && active) paint(0);
      return autoRotate;
    }
    function stopAutoRotate() {
      if (!autoRotate) return false;
      autoRotate = false;
      syncAutoRotate();
      return true;
    }
    canvas.addEventListener("pointerdown", onDown);
    canvas.addEventListener("pointermove", onMove);
    canvas.addEventListener("pointerup", onUp);
    canvas.addEventListener("pointercancel", onUp);
    canvas.addEventListener("pointerleave", onLeave);
    canvas.addEventListener("wheel", onWheel, { passive: false });
    const refreshTheme = () => { palette = readPalette(readVar, currentThemeId(document)); if (active) paint(0); };
    try { document.addEventListener("nexus:theme-change", refreshTheme); } catch (_) {}

    const zoomBy = (factor) => { view.k = Math.max(0.7, Math.min(3.2, view.k * factor)); remember(); if (!raf) paint(0); };
    const handle = {
      setActive(on) {
        active = Boolean(on);
        lastFrameAt = 0;
        if (active) { palette = readPalette(readVar, currentThemeId(document)); paint(0); startLoop(); } else { stopLoop(); hideTip(); }
      },
      setAutoRotate(on) { return setAutoRotate(on); },
      toggleAutoRotate() { return setAutoRotate(!autoRotate); },
      stopAutoRotate() { return stopAutoRotate(); },
      zoomIn() { zoomBy(1.3); },
      zoomOut() { zoomBy(1 / 1.3); },
      zoomReset() { view.k = 1; remember(); if (!raf) paint(0); },
      select(code) {
        state.selectedRegion = String(code || "").toUpperCase();
        if (Array.isArray(options.crossMarket) || Array.isArray(options.trends)) {
          state.arcs = buildArcs({ points: state.points, crossMarket: options.crossMarket || [], trends: options.trends || [], selectedRegion: state.selectedRegion, extraPoints: state.extraPoints, platformByTopic: options.platformByTopic || {} });
        }
        markLitDots();
        GLOBE_MEMORY.selected = state.selectedRegion;
        const ll = mapPointToLonLat(resolvePoint(state.selectedRegion));
        if (ll) handle.rotateTo(ll.lon, Math.max(-60, Math.min(60, ll.lat)));
        else if (active) paint(0);
      },
      setTopic(topicKey) { state.activeTopic = String(topicKey || ""); if (active && !raf) paint(0); },
      setFlows(flows) { state.flows = flows || null; if (active && !raf) paint(0); },
      rotateTo(lon, lat) { target = { lon: Number(lon) || 0, lat: Math.max(-80, Math.min(80, Number(lat) || 0)) }; startLoop(); },
      hitTest,
      refreshTheme,
      getState() {
        return { active, lon: view.lon, lat: view.lat, zoom: view.k, radius, width, height, dotCount: dots.length, autoRotate,
          autoRotateDegPerSec: GLOBE_AUTO_ROTATE_DEG_PER_SEC,
          selectedRegion: state.selectedRegion, ambientArcs: (state.arcs.ambient || []).length, focusArcs: (state.arcs.focus || []).length };
      },
      project(code) {
        const ll = mapPointToLonLat(resolvePoint(code));
        if (!ll) return null;
        ensureSize();
        const rect = canvas.getBoundingClientRect();
        const p = project(unitVector(ll.lon, ll.lat));
        return { x: rect.left + p.x, y: rect.top + p.y, visible: p.z > 0 };
      },
      dispose() {
        disposed = true;
        stopLoop();
        canvas.removeEventListener("pointerdown", onDown);
        canvas.removeEventListener("pointermove", onMove);
        canvas.removeEventListener("pointerup", onUp);
        canvas.removeEventListener("pointercancel", onUp);
        canvas.removeEventListener("pointerleave", onLeave);
        canvas.removeEventListener("wheel", onWheel);
        try { document.removeEventListener("nexus:theme-change", refreshTheme); } catch (_) {}
        try { tip?.remove(); } catch (_) {}
      }
    };
    canvas.__nexusGlobeHandle = handle;
    return handle;
  }

  const api = {
    VIEW_WIDTH, VIEW_HEIGHT, DOT_STEP,
    THEME_PALETTE_VARS, DEFAULT_PALETTE, readPalette, currentThemeId, landTint,
    parsePathRings, pointInRing, pointInRings, ringsBBox, countryShapes, countryCenters, countryAnchors,
    buildLandDots, rasterLandDots, quadraticArc, pointOnQuadratic, buildArcs,
    sparkline, waveformPeaks, mountCanvas,
    mountGlobe, greatCircle, globeProject, globeInvert, mapPointToLonLat, lonLatToMapPoint, GLOBE_AUTO_ROTATE_DEG_PER_SEC
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) global.NEXUS_COMMAND_MAP = api;
})(typeof window !== "undefined" ? window : (typeof globalThis !== "undefined" ? globalThis : this));
