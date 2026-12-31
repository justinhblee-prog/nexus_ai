/* NEXUS Studio NLE — multi-track timeline editor, program monitor and AI draft.
 *
 * Pure timeline helpers (buildAiDraftTimeline, moveClip, trimClip, splitClip,
 * deleteClip, activeClipAt, timelineToSrt, parseTimeline, projectToTimeline …)
 * run in Node for unit checks. mount({root, …}) wires the workspace Studio
 * screen to the canvas program monitor and the DOM timeline.
 */
(function (global) {
  "use strict";
  const FPS = 30;
  const MIN_CLIP_MS = 300;
  const MAX_TIMELINE_MS = 600000;
  const LANE_HEAD = 84;
  const TRANSITIONS = ["fade", "slide", "zoom"];
  const SHOT_PALETTES = 5;
  let uidCounter = 0;

  function newId(prefix) {
    uidCounter += 1;
    return `${prefix}-${Date.now().toString(36)}-${uidCounter.toString(36)}`;
  }
  function esc(value) {
    return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }
  function hashString(value) {
    let hash = 2166136261;
    const text = String(value === null || value === undefined ? "" : value);
    for (let i = 0; i < text.length; i += 1) { hash ^= text.charCodeAt(i); hash = Math.imul(hash, 16777619); }
    return hash >>> 0;
  }
  function clamp(value, min, max) { return Math.max(min, Math.min(max, value)); }

  /* ------------------------------------------------------------ formatting -- */
  function formatTimecode(ms) {
    const tenths = Math.max(0, Math.floor((Number(ms) || 0) / 100));
    const minutes = Math.floor(tenths / 600);
    const seconds = Math.floor((tenths % 600) / 10);
    return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}.${tenths % 10}`;
  }
  function formatRuler(ms) {
    const total = Math.max(0, Math.round((Number(ms) || 0) / 1000));
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
  }
  function srtTime(ms) {
    const total = Math.max(0, Math.round(Number(ms) || 0));
    const hours = String(Math.floor(total / 3600000)).padStart(2, "0");
    const minutes = String(Math.floor((total % 3600000) / 60000)).padStart(2, "0");
    const seconds = String(Math.floor((total % 60000) / 1000)).padStart(2, "0");
    const millis = String(total % 1000).padStart(3, "0");
    return `${hours}:${minutes}:${seconds},${millis}`;
  }

  /* ------------------------------------------------------- script parsing -- */
  const SCRIPT_LABELS = /^(hook|body|payoff|intro|outro|cta|opening|closing)$/i;
  function stripScriptLabel(line) {
    return String(line || "").replace(/^\s*(hook|body|payoff|intro|outro|cta|opening|closing)\s*[:：\-–]?\s*/i, "").trim();
  }
  /* Auto-drafted studio scripts carry bracketed meta labels ([후킹 · 0~2초],
     [장면 1 · 0~3초 | 후킹 컷], [캡션 · 해시태그]) plus 화면:/자막: lines.
     Only the spoken hook and caption sentences belong in the shorts kit, so
     the labels, screen directions, section headers and hashtag lines are
     dropped here before sentences and captions are split. */
  const META_LABEL_LINE = /^\s*\[(?:[^\]]*(?:후킹|장면|캡션|해시태그|hook|body|payoff|scene|shot|cta|intro|outro|opening|closing)[^\]]*)\]\s*/i;
  const META_DROP_LINE = /^\s*\[(?:[^\]]*(?:근거|해시태그|evidence|hashtags?)[^\]]*)\]/i;
  const VISUAL_DIRECTION_LINE = /^\s*(?:화면|장면\s*메모|컷|비주얼|visual|screen|b-?roll|shot\s*note)\s*[:：]/i;
  const CAPTION_LABEL_PREFIX = /^\s*(?:자막|대사|나레이션|내레이션|caption|voice\s*over|vo|narration)\s*[:：]\s*/i;
  const SECTION_HEADER_ONLY = /^(?:hook|body|payoff|intro|outro|cta|opening|closing|제목|도입|본문|마무리|요약|근거|캡션|해시태그)$/i;
  const HASHTAG_ONLY_LINE = /^(?:#[^\s#]+\s*)+$/;
  function cleanNarrationLine(raw) {
    let line = String(raw || "").trim();
    if (!line) return "";
    if (META_DROP_LINE.test(line)) return "";
    let hadLabel = false;
    while (META_LABEL_LINE.test(line)) { line = line.replace(META_LABEL_LINE, "").trim(); hadLabel = true; }
    if (hadLabel && !line) return "";
    line = line.replace(/\[[^\]]*\]/g, " ").replace(/\s+/g, " ").trim();
    if (!line || VISUAL_DIRECTION_LINE.test(line)) return "";
    line = line.replace(CAPTION_LABEL_PREFIX, "").trim();
    line = line.replace(/^["'“”‘’]+|["'“”‘’]+$/g, "").trim();
    line = stripScriptLabel(line);
    if (!line || SECTION_HEADER_ONLY.test(line) || HASHTAG_ONLY_LINE.test(line)) return "";
    return line;
  }
  function splitSentences(text) {
    const lines = String(text || "").split(/\r?\n/).map(cleanNarrationLine).filter(Boolean);
    const sentences = [];
    const pushChunk = (chunk) => {
      const clean = String(chunk || "").trim();
      if (!clean) return;
      if ([...clean].length <= 46) { sentences.push(clean); return; }
      const pieces = clean.split(/(?<=[,，、])\s*/).map((part) => part.trim()).filter(Boolean);
      let buffer = "";
      pieces.forEach((piece) => {
        if (buffer && [...(buffer + " " + piece)].length > 46) { sentences.push(buffer); buffer = piece; }
        else buffer = buffer ? buffer + " " + piece : piece;
      });
      if (buffer) {
        if ([...buffer].length <= 60) sentences.push(buffer);
        else { const chars = [...buffer]; while (chars.length) sentences.push(chars.splice(0, 46).join("").trim()); }
      }
    };
    lines.forEach((line) => {
      const parts = line.split(/(?<=[.!?。！？])\s+/).map((part) => part.trim()).filter(Boolean);
      (parts.length ? parts : [line]).forEach(pushChunk);
    });
    return sentences.filter(Boolean).slice(0, 24);
  }
  function cleanSceneLabel(value) {
    return String(value || "")
      .replace(/\[[^\]]*\]/g, " ")
      .replace(/\d+(?:\.\d+)?\s*(?:~|-|–)\s*\d+(?:\.\d+)?\s*초/g, " ")
      .replace(/\s+/g, " ")
      .replace(/^[·/|\-–:\s]+|[·/|\-–:\s]+$/g, "")
      .trim();
  }
  function splitScenes(text) {
    return String(text || "").split(/\r?\n/).map((line) => line.trim()).filter(Boolean).map((line, index) => {
      const cleaned = line.replace(/^\s*(장면|scene|shot)\s*\d+\s*[·:：\-–]?\s*/i, "").trim();
      const parts = cleaned.split(/\s*[\/|]\s*/);
      const label = (cleanSceneLabel(parts[0]) || `장면 ${index + 1}`).trim().slice(0, 26);
      const note = parts.slice(1).join(" / ").trim().slice(0, 80);
      return { label, note };
    }).filter((scene) => scene.label || scene.note);
  }

  /* ------------------------------------------------------ shorts kit ------
     실전 숏폼 제작 보조: 첫 2초 후킹 문장 + 장면별 대본·자막 세트.
     후킹만 교체(hookIndex 순환)하거나 톤을 바꾸면 같은 소재에서 새 세트를
     결정론적으로 만든다. AI 초안(타임라인)의 기본 동작은 건드리지 않는다. */
  const SHORTS_TONES = {
    hooking: "후킹 강조",
    review: "담백 리뷰",
    friendly: "친근한 말투",
    info: "정보형 정리"
  };
  function normalizeShortsTone(tone) {
    const key = String(tone || "").trim().toLowerCase();
    return Object.prototype.hasOwnProperty.call(SHORTS_TONES, key) ? key : "hooking";
  }
  function shortsTopicOf(input = {}) {
    const trendTopic = input.trend && (input.trend.topic || input.trend.title);
    return String(input.topic || (trendTopic || "") || input.title || "이 주제").trim().slice(0, 40) || "이 주제";
  }
  function shortsHookVariants(input = {}) {
    const topic = shortsTopicOf(input);
    const tone = normalizeShortsTone(input.tone);
    const firstSentence = splitSentences(input.script)[0] || "";
    const templates = {
      hooking: [
        `${topic}, 아직도 모르면 손해입니다!`,
        `${topic} 3초 만에 끝내는 방법`,
        `지금 ${topic}, 안 보면 후회합니다`,
        `${topic} 이거 하나만 확인하세요`
      ],
      review: [
        `${topic}, 솔직하게 정리해 봤습니다`,
        `${topic} 써보고 느낀 3가지`,
        `${topic} 고르기 전 꼭 보세요`,
        `${topic} 실제 사용 후기입니다`
      ],
      friendly: [
        `${topic}, 같이 한번 볼까요?`,
        `${topic} 이게 진짜 핵심이에요`,
        `${topic}, 오늘 딱 하나만 기억하세요`,
        `${topic} 해보고 깜짝 놀랐어요`
      ],
      info: [
        `${topic}, 30초 핵심 정리`,
        `${topic} 꼭 알아야 할 3가지`,
        `${topic} 한눈에 비교 정리`,
        `${topic} 핵심만 빠르게`
      ]
    };
    const candidates = (templates[tone] || templates.hooking).slice();
    if (tone === "hooking" && firstSentence && [...firstSentence].length <= 34) candidates.unshift(firstSentence);
    return [...new Set(candidates.map((line) => String(line).trim()).filter(Boolean))].slice(0, 5);
  }
  function shortsCaptionOf(text) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    if (!clean) return "";
    const chars = [...clean];
    if (chars.length <= 22) return clean;
    return chars.slice(0, 21).join("").trim() + "…";
  }
  function buildShortsKit(input = {}) {
    const topic = shortsTopicOf(input);
    const tone = normalizeShortsTone(input.tone);
    const hookIndex = Math.max(0, Math.floor(Number(input.hookIndex) || 0));
    const hooks = shortsHookVariants(input);
    const hook = hooks[hookIndex % Math.max(1, hooks.length)] || `${topic}, 3초 핵심 정리`;
    const durationMs = clamp(Math.round((Number(input.durationMs) || 30000) / 100) * 100, 5000, 60000);
    /* A short first sentence is the user's own hook source: it is kept out of
       the body scenes for every hook variant so "후킹만 교체" leaves the
       scene scripts/captions untouched. */
    const rawSentences = splitSentences(input.script);
    const firstSentenceIsHook = tone === "hooking" && Boolean(rawSentences.length && [...rawSentences[0]].length <= 34);
    const sentences = (firstSentenceIsHook ? rawSentences.slice(1) : rawSentences).filter((line) => line !== hook);
    const sceneDefs = splitScenes(input.scenes);
    const fallbackLabels = ["핵심", "근거", "사례", "마무리"];
    let labels = sceneDefs.map((scene) => scene.label).filter(Boolean);
    if (!labels.length) {
      const chain = sentences.length ? sentences : ["핵심 내용을 정리합니다.", "근거를 확인합니다.", "마무리합니다."];
      const sceneCount = clamp(Math.ceil(chain.length / 2), 3, 4);
      labels = Array.from({ length: sceneCount }, (_, index) => fallbackLabels[index] || `장면 ${index + 1}`);
    }
    labels = labels.slice(0, 6);
    const bodySentences = sentences.length ? sentences : [input.script || "", "핵심 내용을 정리합니다.", "마무리합니다."].filter(Boolean);
    const perScene = Math.max(1, Math.ceil(bodySentences.length / labels.length));
    const hookDuration = Math.min(2000, Math.round(durationMs * 0.15 / 100) * 100);
    const restDuration = Math.max(1000, durationMs - hookDuration);
    const eachScene = Math.max(600, Math.floor(restDuration / labels.length / 100) * 100);
    const scenes = [{
      index: 0, is_hook: true, label: "후킹 · 0~2초", script: hook, caption: shortsCaptionOf(hook),
      start_ms: 0, duration_ms: hookDuration
    }];
    let cursor = hookDuration;
    labels.forEach((label, index) => {
      const chunk = bodySentences.slice(index * perScene, (index + 1) * perScene);
      const scriptText = chunk.join(" ") || (sceneDefs[index]?.note || label);
      const last = index === labels.length - 1;
      const sceneDuration = last ? Math.max(600, durationMs - cursor) : Math.min(eachScene, Math.max(600, durationMs - cursor));
      scenes.push({
        index: index + 1, is_hook: false, label,
        script: scriptText,
        caption: shortsCaptionOf(chunk[0] || scriptText),
        start_ms: cursor, duration_ms: sceneDuration
      });
      cursor += sceneDuration;
    });
    const kit = {
      tone, tone_label: SHORTS_TONES[tone], hook, hooks, hook_index: hookIndex % Math.max(1, hooks.length),
      topic, duration_ms: durationMs, scenes
    };
    kit.script_text = shortsKitToScript(kit);
    kit.scenes_text = shortsKitToScenes(kit);
    return kit;
  }
  function shortsKitToScript(kit) {
    if (!kit) return "";
    const body = (kit.scenes || []).filter((scene) => !scene.is_hook).map((scene) => scene.script).filter(Boolean).join("\n");
    return `Hook\n${kit.hook}\n\nBody\n${body}\n\nPayoff\n저장해두고 다음 편도 확인하세요.`.trim();
  }
  function shortsKitToScenes(kit) {
    if (!kit) return "";
    return (kit.scenes || []).map((scene, index) => `장면 ${index + 1} · ${scene.label} / ${scene.caption || scene.script}`).join("\n");
  }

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

  /* -------------------------------------------------------- timeline model -- */
  function emptyTimeline(options = {}) {
    const duration = clamp(Math.round((Number(options.durationMs) || 30000) / 100) * 100, 1000, MAX_TIMELINE_MS);
    return {
      version: 1, id: newId("tl"),
      title: String(options.title || "NEXUS Studio Draft").slice(0, 120),
      ratio: options.ratio === "16:9" ? "16:9" : "9:16",
      style: ["nexus", "minimal", "high_contrast"].includes(options.style) ? options.style : "nexus",
      fps: FPS, duration_ms: duration,
      created_at: new Date().toISOString(),
      source: options.source || null,
      tracks: [
        { id: "track-video", kind: "video", name: "Video", clips: [] },
        { id: "track-audio", kind: "audio", name: "Audio", clips: [] },
        { id: "track-caption", kind: "caption", name: "Caption", clips: [] }
      ]
    };
  }
  const TRACK_IDS = { video: "track-video", audio: "track-audio", caption: "track-caption" };
  const TRACK_NAMES = { video: "Video", audio: "Audio", caption: "Caption" };

  function clone(value) { return JSON.parse(JSON.stringify(value)); }
  function trackOf(timeline, kind) { return (timeline?.tracks || []).find((track) => track.kind === kind) || null; }
  function findClip(timeline, clipId) {
    if (!timeline || !clipId) return null;
    for (const track of timeline.tracks || []) {
      const clip = (track.clips || []).find((item) => item.id === clipId);
      if (clip) return { track, clip };
    }
    return null;
  }
  function allClips(timeline) {
    const list = [];
    (timeline?.tracks || []).forEach((track) => (track.clips || []).forEach((clip) => list.push({ trackId: track.id, kind: track.kind, clip })));
    return list;
  }
  function clipEnd(clip) { return (Number(clip?.start_ms) || 0) + Math.max(0, Number(clip?.duration_ms) || 0); }
  function timelineEnd(timeline) {
    return Math.max(0, ...allClips(timeline).map((entry) => clipEnd(entry.clip)));
  }
  function timelineStats(timeline) {
    const stats = { clips: 0, video: 0, audio: 0, caption: 0, end: 0 };
    allClips(timeline).forEach(({ kind, clip }) => { stats.clips += 1; if (stats[kind] !== undefined) stats[kind] += 1; stats.end = Math.max(stats.end, clipEnd(clip)); });
    return stats;
  }

  function distributeCaptions(texts, durationMs, style, seed) {
    const list = texts.filter(Boolean);
    if (!list.length) return [];
    const weights = list.map((text) => Math.max(6, [...text].length));
    const totalWeight = weights.reduce((sum, value) => sum + value, 0);
    const leadIn = Math.min(400, Math.round(durationMs * 0.02));
    const tailOut = Math.min(400, Math.round(durationMs * 0.02));
    const usable = Math.max(1200, durationMs - leadIn - tailOut);
    const gap = list.length > 1 ? Math.min(120, Math.floor(usable * 0.02)) : 0;
    const content = usable - gap * (list.length - 1);
    const clips = [];
    let cursor = leadIn;
    list.forEach((text, index) => {
      const raw = content * weights[index] / totalWeight;
      const duration = Math.max(700, Math.round(raw / 100) * 100);
      clips.push({ id: newId("c"), kind: "caption", label: text, text, start_ms: Math.round(cursor / 10) * 10, duration_ms: duration, style });
      cursor += duration + gap;
    });
    const kept = clips.filter((clip) => clip.start_ms < durationMs);
    kept.forEach((clip, index) => {
      const nextStart = index + 1 < kept.length ? kept[index + 1].start_ms - gap : durationMs;
      clip.duration_ms = Math.max(MIN_CLIP_MS, Math.min(clip.duration_ms, nextStart - clip.start_ms));
    });
    return kept;
  }

  /* Deterministic AI draft: script sentences become caption cues, scenes become
   * video shots (AI Studio assets when provided), and each shot gets a voice
   * segment on the audio track. No network or external model call. */
  function buildAiDraftTimeline(input = {}) {
    const durationMs = clamp(Math.round((Number(input.durationMs) || 30000) / 100) * 100, 5000, 60000);
    const ratio = input.ratio === "16:9" ? "16:9" : "9:16";
    const style = ["nexus", "minimal", "high_contrast"].includes(input.style) ? input.style : "nexus";
    const sentences = splitSentences(input.script);
    let scenes = splitScenes(input.scenes);
    const title = String(input.title || (input.trend && input.trend.topic) || "NEXUS Studio Draft").trim().slice(0, 120) || "NEXUS Studio Draft";
    if (!scenes.length) {
      const count = clamp(sentences.length ? Math.ceil(sentences.length / 2) : 3, 2, 5);
      const names = ["오프닝", "핵심", "근거", "사례", "마무리"];
      scenes = Array.from({ length: count }, (_, index) => ({ label: names[index] || `장면 ${index + 1}`, note: "" }));
    }
    scenes = scenes.slice(0, 8);
    const assets = (Array.isArray(input.assets) ? input.assets : []).filter((asset) => asset && asset.asset_id && !asset.sample);
    const seed = hashString(title + "|" + sentences.join("|") + "|" + scenes.map((scene) => scene.label).join("|"));

    const videoClips = [];
    const sceneCount = scenes.length;
    const baseDuration = Math.floor(durationMs / sceneCount / 100) * 100;
    let cursor = 0;
    scenes.forEach((scene, index) => {
      const last = index === sceneCount - 1;
      const clipDuration = last ? Math.max(MIN_CLIP_MS, durationMs - cursor) : Math.max(MIN_CLIP_MS, baseDuration);
      const asset = assets.length ? assets[index % assets.length] : null;
      const clip = {
        id: newId("v"), kind: "video", label: scene.label || `장면 ${index + 1}`, text: scene.note || "",
        start_ms: cursor, duration_ms: clipDuration,
        transition: { type: index === 0 ? "none" : TRANSITIONS[(index - 1 + seed) % TRANSITIONS.length] },
        source: asset
          ? { type: "asset", asset_id: asset.asset_id, label: asset.label || asset.asset_id, palette: (hashString(asset.asset_id) + index) % SHOT_PALETTES }
          : { type: "shot", palette: (index + seed) % SHOT_PALETTES, note: scene.note || scene.label },
        asset_id: asset ? asset.asset_id : null
      };
      videoClips.push(clip);
      cursor += clipDuration;
    });

    let captionTexts = sentences.slice(0, 24);
    if (!captionTexts.length) captionTexts = scenes.map((scene) => (scene.note ? `${scene.label} · ${scene.note}` : scene.label)).filter(Boolean);
    if (!captionTexts.length) captionTexts = [title];
    const captionClips = distributeCaptions(captionTexts, durationMs, style, seed);

    const audioClips = scenes.map((scene, index) => {
      const videoClip = videoClips[index];
      return {
        id: newId("a"), kind: "audio", label: `보이스 · ${scene.label || `장면 ${index + 1}`}`,
        start_ms: videoClip.start_ms, duration_ms: videoClip.duration_ms,
        source: { type: "voice", voice: input.voiceProfile || "ko-KR-SunHiNeural", text: scene.note || scene.label || "" },
        waveform: waveformPeaks(seed + index * 17, 32)
      };
    });

    return {
      version: 1, id: newId("tl"), title, ratio, style, fps: FPS, duration_ms: durationMs,
      created_at: new Date().toISOString(),
      source: { trend: input.trend ? { region: input.trend.region || "", topic: input.trend.topic || "" } : null },
      tracks: [
        { id: TRACK_IDS.video, kind: "video", name: TRACK_NAMES.video, clips: videoClips },
        { id: TRACK_IDS.audio, kind: "audio", name: TRACK_NAMES.audio, clips: audioClips },
        { id: TRACK_IDS.caption, kind: "caption", name: TRACK_NAMES.caption, clips: captionClips }
      ]
    };
  }

  function snapTimes(timeline, excludeClipId, extra = []) {
    const times = new Set([0, Number(timeline?.duration_ms) || 0]);
    allClips(timeline).forEach(({ clip }) => {
      if (!clip || clip.id === excludeClipId) return;
      times.add(Math.round(Number(clip.start_ms) || 0));
      times.add(Math.round(clipEnd(clip)));
    });
    (Array.isArray(extra) ? extra : []).forEach((value) => { if (Number.isFinite(Number(value))) times.add(Math.round(Number(value))); });
    return [...times].sort((a, b) => a - b);
  }
  function snapValue(ms, candidates, threshold = 240) {
    let best = ms, bestDistance = threshold + 0.001;
    (candidates || []).forEach((candidate) => {
      const distance = Math.abs(candidate - ms);
      if (distance < bestDistance) { bestDistance = distance; best = candidate; }
    });
    return best;
  }

  function moveClip(timeline, clipId, startMs, options = {}) {
    const next = clone(timeline);
    const found = findClip(next, clipId);
    if (!found) return next;
    const { clip } = found;
    const duration = Math.max(1000, Number(next.duration_ms) || 60000);
    const length = Math.max(MIN_CLIP_MS, Number(clip.duration_ms) || MIN_CLIP_MS);
    let start = clamp(Number(startMs) || 0, 0, Math.max(0, duration - length));
    if (options.snap !== false) {
      const threshold = Number(options.threshold) || 240;
      const candidates = snapTimes(next, clipId, options.extra || []);
      const snappedStart = snapValue(start, candidates, threshold);
      if (snappedStart !== start) start = snappedStart;
      else {
        const snappedEnd = snapValue(start + length, candidates, threshold) - length;
        if (Math.abs(snappedEnd - start) <= threshold) start = snappedEnd;
      }
    }
    clip.start_ms = Math.round(clamp(start, 0, Math.max(0, duration - length)));
    return next;
  }

  function trimClip(timeline, clipId, edge, deltaMs, options = {}) {
    const next = clone(timeline);
    const found = findClip(next, clipId);
    if (!found) return next;
    const { clip } = found;
    const duration = Math.max(1000, Number(next.duration_ms) || 60000);
    const start = Number(clip.start_ms) || 0;
    const end = start + Math.max(MIN_CLIP_MS, Number(clip.duration_ms) || MIN_CLIP_MS);
    const delta = Number(deltaMs) || 0;
    const candidates = options.snap === false ? [] : snapTimes(next, clipId, options.extra || []);
    const threshold = Number(options.threshold) || 240;
    if (edge === "start") {
      let newStart = clamp(start + delta, 0, end - MIN_CLIP_MS);
      if (options.snap !== false) newStart = clamp(snapValue(newStart, candidates, threshold), 0, end - MIN_CLIP_MS);
      clip.start_ms = Math.round(newStart);
      clip.duration_ms = Math.round(end - newStart);
      if (Number.isFinite(Number(clip.source_in_ms))) clip.source_in_ms = Math.max(0, Math.round(Number(clip.source_in_ms) + (clip.start_ms - start)));
    } else {
      let newEnd = clamp(end + delta, start + MIN_CLIP_MS, duration);
      if (options.snap !== false) newEnd = clamp(snapValue(newEnd, candidates, threshold), start + MIN_CLIP_MS, duration);
      clip.duration_ms = Math.round(newEnd - start);
    }
    return next;
  }

  function splitClip(timeline, clipId, atMs) {
    const next = clone(timeline);
    const found = findClip(next, clipId);
    if (!found) return next;
    const { track, clip } = found;
    const start = Number(clip.start_ms) || 0;
    const end = clipEnd(clip);
    const cut = Math.round(Number(atMs) || 0);
    if (cut <= start + MIN_CLIP_MS || cut >= end - MIN_CLIP_MS) return next;
    const firstDuration = cut - start;
    const secondDuration = end - cut;
    const originalWave = Array.isArray(clip.waveform) ? clip.waveform.slice() : null;
    const second = clone(clip);
    second.id = newId(clip.kind === "caption" ? "c" : clip.kind === "audio" ? "a" : "v") + "-b";
    second.start_ms = cut;
    second.duration_ms = secondDuration;
    if (Number.isFinite(Number(clip.source_in_ms))) second.source_in_ms = Number(clip.source_in_ms) + firstDuration;
    if (clip.kind === "caption") {
      const words = String(clip.text || clip.label || "").trim().split(/\s+/).filter(Boolean);
      if (words.length >= 2) {
        const ratioFirst = firstDuration / (firstDuration + secondDuration);
        const firstWords = clamp(Math.round(words.length * ratioFirst), 1, words.length - 1);
        clip.text = words.slice(0, firstWords).join(" ");
        clip.label = clip.text;
        second.text = words.slice(firstWords).join(" ");
        second.label = second.text;
      } else {
        second.label = `${clip.label || clip.text || "자막"} (${formatTimecode(cut)})`;
        second.text = second.label;
      }
    } else {
      second.label = `${clip.label || "클립"} B`;
    }
    if (originalWave && originalWave.length > 1) {
      const splitIndex = clamp(Math.round(originalWave.length * firstDuration / (firstDuration + secondDuration)), 1, originalWave.length - 1);
      clip.waveform = originalWave.slice(0, splitIndex);
      second.waveform = originalWave.slice(splitIndex);
    }
    clip.duration_ms = firstDuration;
    const position = track.clips.indexOf(clip);
    track.clips.splice(position + 1, 0, second);
    return next;
  }

  function deleteClip(timeline, clipId) {
    const next = clone(timeline);
    (next.tracks || []).forEach((track) => { track.clips = (track.clips || []).filter((clip) => clip.id !== clipId); });
    return next;
  }

  function updateClip(timeline, clipId, patch = {}) {
    const next = clone(timeline);
    const found = findClip(next, clipId);
    if (!found) return next;
    const { clip } = found;
    if (patch.label !== undefined) clip.label = String(patch.label).slice(0, 160);
    if (patch.text !== undefined) clip.text = String(patch.text).slice(0, 2000);
    if (clip.kind === "caption" && patch.text !== undefined && patch.label === undefined) clip.label = clip.text.slice(0, 160);
    if (patch.style !== undefined && ["nexus", "minimal", "high_contrast"].includes(patch.style)) clip.style = patch.style;
    if (patch.transition !== undefined) clip.transition = { type: ["none", "fade", "slide", "zoom"].includes(patch.transition) ? patch.transition : "none" };
    if (patch.start_ms !== undefined || patch.duration_ms !== undefined) {
      const duration = Math.max(1000, Number(next.duration_ms) || 60000);
      const newStart = clamp(patch.start_ms !== undefined ? Math.round(Number(patch.start_ms) || 0) : Number(clip.start_ms) || 0, 0, duration - MIN_CLIP_MS);
      const maxLength = duration - newStart;
      const newLength = clamp(patch.duration_ms !== undefined ? Math.round(Number(patch.duration_ms) || 0) : Number(clip.duration_ms) || MIN_CLIP_MS, MIN_CLIP_MS, Math.max(MIN_CLIP_MS, maxLength));
      clip.start_ms = newStart;
      clip.duration_ms = newLength;
    }
    return next;
  }

  function addClip(timeline, kind, clip) {
    const next = clone(timeline);
    let track = trackOf(next, kind);
    if (!track) {
      track = { id: TRACK_IDS[kind] || newId("track"), kind, name: TRACK_NAMES[kind] || kind, clips: [] };
      next.tracks.push(track);
    }
    const id = clip.id || newId(kind === "caption" ? "c" : kind === "audio" ? "a" : "v");
    track.clips.push({ ...clip, id, kind });
    track.clips.sort((a, b) => (Number(a.start_ms) || 0) - (Number(b.start_ms) || 0));
    return next;
  }

  function setTimelineMeta(timeline, patch = {}) {
    const next = clone(timeline);
    if (patch.title !== undefined) next.title = String(patch.title).slice(0, 120);
    if (patch.style !== undefined && ["nexus", "minimal", "high_contrast"].includes(patch.style)) next.style = patch.style;
    if (patch.ratio === "9:16" || patch.ratio === "16:9") next.ratio = patch.ratio;
    if (patch.duration_ms !== undefined) {
      const duration = clamp(Math.round((Number(patch.duration_ms) || 0) / 100) * 100, 1000, MAX_TIMELINE_MS);
      next.duration_ms = duration;
      allClips(next).forEach(({ clip }) => {
        if (Number(clip.start_ms) >= duration) clip.start_ms = Math.max(0, duration - MIN_CLIP_MS);
        clip.duration_ms = Math.max(MIN_CLIP_MS, Math.min(Number(clip.duration_ms) || MIN_CLIP_MS, duration - Number(clip.start_ms)));
      });
    }
    return next;
  }

  function activeClipAt(timeline, kind, ms) {
    const track = trackOf(timeline, kind);
    if (!track) return null;
    const time = Number(ms) || 0;
    return (track.clips || []).find((clip) => time >= Number(clip.start_ms) && time < clipEnd(clip)) || null;
  }
  function activeCaptionAt(timeline, ms) { return activeClipAt(timeline, "caption", ms); }

  function timelineToSrt(timeline) {
    const track = trackOf(timeline, "caption");
    const clips = (track?.clips || []).slice().sort((a, b) => Number(a.start_ms) - Number(b.start_ms));
    return clips.map((clip, index) => `${index + 1}\n${srtTime(clip.start_ms)} --> ${srtTime(clipEnd(clip))}\n${String(clip.text || clip.label || "").trim() || " "}\n`).join("\n");
  }
  function timelineToJson(timeline) { return JSON.stringify(timeline, null, 2); }

  /* 만들어진 영상 파일 편집: SRT 읽기, 영상 타임라인 구성, 구간 잘라내기(뒤를 당김). */
  function parseSrt(text) {
    const toMs = (t) => {
      const m = /(\d+):(\d{2}):(\d{2})[,.](\d{1,3})/.exec(t);
      return m ? (+m[1] * 3600 + +m[2] * 60 + +m[3]) * 1000 + +m[4].padEnd(3, "0") : null;
    };
    return String(text || "").replace(/^\uFEFF/, "").replace(/\r/g, "").split(/\n{2,}/).map((block) => {
      const lines = block.split("\n");
      const at = lines.findIndex((line) => line.includes("-->"));
      if (at < 0) return null;
      const [a, b] = lines[at].split("-->");
      const start = toMs(a), end = toMs(b || "");
      const body = lines.slice(at + 1).join(" ").replace(/<[^>]+>/g, "").trim();
      return start === null || end === null || end <= start || !body ? null : { start_ms: start, end_ms: end, text: body };
    }).filter(Boolean);
  }

  function buildMediaTimeline({ mediaId, name, durationMs, ratio, cues = [] }) {
    let timeline = emptyTimeline({ title: name, ratio, durationMs });
    timeline.source = { kind: "media-file", name: String(name || "") };
    const total = timeline.duration_ms;
    timeline = addClip(timeline, "video", { start_ms: 0, duration_ms: total, source_in_ms: 0, label: String(name || "video"), source: { media_id: mediaId } });
    cues.forEach((cue) => {
      if (cue.start_ms >= total) return;
      timeline = addClip(timeline, "caption", { start_ms: cue.start_ms, duration_ms: Math.max(MIN_CLIP_MS, Math.min(total, cue.end_ms) - cue.start_ms), text: cue.text, label: cue.text });
    });
    return timeline;
  }

  function rippleDelete(timeline, clipId) {
    const next = clone(timeline);
    const found = findClip(next, clipId);
    if (!found) return next;
    const from = Number(found.clip.start_ms) || 0;
    const to = clipEnd(found.clip);
    const length = to - from;
    const move = (ms) => (ms <= from ? ms : ms >= to ? ms - length : from);
    next.tracks.forEach((track) => {
      track.clips = track.clips.filter((clip) => clip.id !== clipId).map((clip) => {
        const start = move(Number(clip.start_ms) || 0);
        return { ...clip, start_ms: start, duration_ms: move(clipEnd(clip)) - start };
      }).filter((clip) => clip.duration_ms >= MIN_CLIP_MS);
    });
    next.duration_ms = Math.max(1000, (Number(next.duration_ms) || 0) - length);
    return next;
  }

  function ensureTimeline(raw) {
    if (!raw || typeof raw !== "object" || !Array.isArray(raw.tracks)) throw new Error("타임라인 JSON 형식이 올바르지 않습니다.");
    const base = emptyTimeline({ title: raw.title, ratio: raw.ratio, style: raw.style, durationMs: raw.duration_ms });
    base.id = typeof raw.id === "string" ? raw.id.slice(0, 80) : base.id;
    base.fps = Number(raw.fps) || FPS;
    base.created_at = typeof raw.created_at === "string" ? raw.created_at : base.created_at;
    base.source = raw.source && typeof raw.source === "object" ? raw.source : null;
    const kinds = ["video", "audio", "caption"];
    const extraTracks = [];
    raw.tracks.forEach((track) => {
      if (!track || typeof track !== "object") return;
      const kind = String(track.kind || "");
      if (!kinds.includes(kind)) return;
      const target = trackOf(base, kind);
      (Array.isArray(track.clips) ? track.clips : track.kind === "caption" && Array.isArray(track.cues) ? track.cues.map((cue) => ({ ...cue, text: cue.text, duration_ms: cue.duration_ms ?? (Number(cue.end_ms) - Number(cue.start_ms)) })) : []).forEach((clip) => {
        if (!clip || typeof clip !== "object") return;
        const start = Math.max(0, Math.round(Number(clip.start_ms) || 0));
        const length = clamp(Math.round(Number(clip.duration_ms) || 0), MIN_CLIP_MS, MAX_TIMELINE_MS);
        target.clips.push({
          ...clip,
          id: typeof clip.id === "string" && clip.id ? clip.id.slice(0, 120) : newId(kind === "caption" ? "c" : kind === "audio" ? "a" : "v"),
          kind, start_ms: start, duration_ms: length,
          label: String(clip.label || clip.text || kind).slice(0, 160),
          text: clip.text !== undefined ? String(clip.text).slice(0, 2000) : undefined
        });
      });
    });
    if (raw.tracks.some((track) => track && track.kind && !kinds.includes(track.kind))) extraTracks.length = 0;
    return base;
  }

  function parseTimeline(text) {
    let parsed;
    try { parsed = JSON.parse(String(text || "")); } catch (_) { throw new Error("타임라인 JSON 형식이 올바르지 않습니다."); }
    return ensureTimeline(parsed);
  }

  /* Convert a hosted Studio project (tracks/clips/cues) into the NLE timeline. */
  function projectToTimeline(project, context = {}) {
    if (!project || !Array.isArray(project.tracks)) return null;
    const video = [], audio = [], caption = [];
    let maxEnd = 0;
    const clipLength = (clip) => Math.max(MIN_CLIP_MS, Math.round((Number(clip?.source_out_ms || 0) - Number(clip?.source_in_ms || 0)) / Math.max(0.01, Number(clip?.rate) || 1)));
    project.tracks.forEach((track) => {
      const kind = String(track?.kind || "");
      if (kind === "caption") {
        (track.cues || []).forEach((cue) => {
          const start = Math.max(0, Math.round(Number(cue.start_ms) || 0));
          const length = Math.max(MIN_CLIP_MS, Math.round(Number(cue.end_ms) - Number(cue.start_ms)) || MIN_CLIP_MS);
          maxEnd = Math.max(maxEnd, start + length);
          caption.push({ id: newId("c"), kind: "caption", label: String(cue.text || "자막").slice(0, 160), text: String(cue.text || ""), start_ms: start, duration_ms: length, style: "nexus" });
        });
      } else if (kind === "audio" || kind === "video" || kind === "image") {
        (track.clips || []).forEach((clip) => {
          const start = Math.max(0, Math.round(Number(clip.timeline_start_ms) || 0));
          const length = clipLength(clip);
          maxEnd = Math.max(maxEnd, start + length);
          const assetShort = String(clip.asset_id || "").slice(0, 8) || "asset";
          if (kind === "audio") {
            audio.push({ id: newId("a"), kind: "audio", label: `오디오 · ${assetShort}`, start_ms: start, duration_ms: length, asset_id: clip.asset_id || null, source: { type: "asset", asset_id: clip.asset_id || null, palette: hashString(clip.asset_id || clip.id) % SHOT_PALETTES }, source_in_ms: clip.source_in_ms, source_out_ms: clip.source_out_ms, rate: clip.rate || 1, waveform: waveformPeaks(clip.asset_id || clip.id || "audio", 32) });
          } else {
            video.push({ id: newId("v"), kind: "video", label: `${kind === "image" ? "이미지" : "영상"} · ${assetShort}`, text: "", start_ms: start, duration_ms: length, asset_id: clip.asset_id || null, source: { type: kind === "image" ? "image" : "video", asset_id: clip.asset_id || null, palette: hashString(clip.asset_id || clip.id) % SHOT_PALETTES }, transition: { type: "none" } });
          }
        });
      }
    });
    if (!video.length && !audio.length && !caption.length) return null;
    const duration = clamp(Math.max(Math.round((Number(project.duration_ms) || 0) / 100) * 100, Math.ceil(maxEnd / 100) * 100, 1000), 1000, MAX_TIMELINE_MS);
    video.sort((a, b) => a.start_ms - b.start_ms); audio.sort((a, b) => a.start_ms - b.start_ms); caption.sort((a, b) => a.start_ms - b.start_ms);
    return {
      version: 1, id: newId("tl"),
      title: String(context.title || project.title || "NEXUS 프로젝트 타임라인").slice(0, 120),
      ratio: "9:16", style: "nexus", fps: FPS, duration_ms: duration, created_at: new Date().toISOString(),
      source: { project_job_id: context.jobId || null, revision: project.revision ?? null },
      tracks: [
        { id: TRACK_IDS.video, kind: "video", name: TRACK_NAMES.video, clips: video },
        { id: TRACK_IDS.audio, kind: "audio", name: TRACK_NAMES.audio, clips: audio },
        { id: TRACK_IDS.caption, kind: "caption", name: TRACK_NAMES.caption, clips: caption }
      ]
    };
  }

  /* ----------------------------------------------------- canvas rendering -- */
  const PALETTES = [
    ["#0b2f5a", "#1d6fd0", "#63d8ff"],
    ["#23124d", "#5b3fd4", "#b79cff"],
    ["#08343a", "#0f8f8a", "#6ff4e2"],
    ["#3a1d0c", "#c2631f", "#ffc56b"],
    ["#34102a", "#b3316c", "#ff9ec7"]
  ];
  function roundRect(ctx, x, y, w, h, r) {
    const radius = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.arcTo(x + w, y, x + w, y + h, radius);
    ctx.arcTo(x + w, y + h, x, y + h, radius);
    ctx.arcTo(x, y + h, x, y, radius);
    ctx.arcTo(x, y, x + w, y, radius);
    ctx.closePath();
  }
  function wrapText(ctx, text, maxWidth) {
    const words = String(text || "").split(/\s+/).filter(Boolean);
    const lines = [];
    let line = "";
    const push = () => { if (line) { lines.push(line); line = ""; } };
    words.forEach((word) => {
      if (!line) { line = word; return; }
      if (ctx.measureText(line + " " + word).width <= maxWidth) line += " " + word;
      else { push(); if (ctx.measureText(word).width <= maxWidth) line = word; else { let chunk = ""; for (const char of word) { if (ctx.measureText(chunk + char).width > maxWidth) { lines.push(chunk); chunk = char; } else chunk += char; } line = chunk; } }
    });
    push();
    return lines.slice(0, 4);
  }

  function drawShot(ctx, W, H, clip, timeline, timeMs) {
    const index = Math.max(0, (trackOf(timeline, "video")?.clips || []).indexOf(clip));
    const palette = PALETTES[((clip.source && clip.source.palette) || index) % PALETTES.length];
    const gradient = ctx.createLinearGradient(0, 0, W, H);
    gradient.addColorStop(0, palette[0]);
    gradient.addColorStop(0.62, palette[1]);
    gradient.addColorStop(1, "#040a14");
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, W, H);

    // Soft light bloom + diagonal light streaks + film-frame ticks.
    const glow = ctx.createRadialGradient(W * 0.74, H * 0.22, 0, W * 0.74, H * 0.22, W * 0.72);
    glow.addColorStop(0, palette[2] + "66");
    glow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, H);
    ctx.save();
    ctx.globalAlpha = 0.22;
    ctx.strokeStyle = palette[2];
    ctx.lineWidth = 2;
    for (let i = 0; i < 7; i += 1) {
      const x = (i / 7) * W + ((timeMs * 0.02) % (W / 7));
      ctx.beginPath(); ctx.moveTo(x, H * 0.55); ctx.lineTo(x + W * 0.16, H * 0.08); ctx.stroke();
    }
    ctx.restore();

    // Grid texture.
    ctx.save();
    ctx.globalAlpha = 0.1;
    ctx.strokeStyle = "#d8f4ff";
    ctx.lineWidth = 1;
    for (let x = 0; x < W; x += W / 12) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
    for (let y = 0; y < H; y += W / 12) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
    ctx.restore();

    // Shot number + scene label.
    const big = Math.round(W * 0.052);
    ctx.fillStyle = "rgba(240,250,255,0.82)";
    ctx.font = `800 ${Math.round(W * 0.03)}px "Pretendard", system-ui, sans-serif`;
    ctx.textAlign = "left";
    ctx.fillText(`SHOT ${String(index + 1).padStart(2, "0")}`, W * 0.075, H * 0.3);
    ctx.fillStyle = "#f5fbff";
    ctx.font = `800 ${big}px "Pretendard", system-ui, sans-serif`;
    const titleLines = wrapText(ctx, clip.label || "장면", W * 0.8).slice(0, 2);
    titleLines.forEach((line, lineIndex) => ctx.fillText(line, W * 0.075, H * 0.3 + big * 1.35 * (lineIndex + 1)));
    if (clip.text || (clip.source && clip.source.note)) {
      ctx.fillStyle = "rgba(214,238,255,0.78)";
      ctx.font = `500 ${Math.round(W * 0.026)}px "Pretendard", system-ui, sans-serif`;
      const noteLines = wrapText(ctx, clip.text || clip.source.note, W * 0.8).slice(0, 2);
      noteLines.forEach((line, i) => ctx.fillText(line, W * 0.075, H * 0.3 + big * 1.35 * (titleLines.length + 1) + Math.round(W * 0.042) * (i + 1)));
    }
    if (clip.source && clip.source.type === "asset") {
      const chip = `AI STUDIO · ${String(clip.source.asset_id || "").slice(0, 10)}`;
      ctx.font = `700 ${Math.round(W * 0.022)}px ui-monospace, monospace`;
      const width = ctx.measureText(chip).width + W * 0.05;
      ctx.fillStyle = "rgba(4,14,26,0.72)";
      roundRect(ctx, W * 0.075, H * 0.11, width, H * 0.045, H * 0.02); ctx.fill();
      ctx.fillStyle = palette[2];
      ctx.fillText(chip, W * 0.075 + W * 0.025, H * 0.11 + H * 0.032);
    }
  }

  function drawBackdrop(ctx, W, H, ratio01) {
    const gradient = ctx.createLinearGradient(0, 0, W, H);
    gradient.addColorStop(0, "#06101f");
    gradient.addColorStop(1, "#0b1c33");
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, W, H);
    ctx.save();
    ctx.globalAlpha = 0.35;
    ctx.strokeStyle = "#2d5f96";
    ctx.lineWidth = 1;
    for (let i = 0; i < 9; i += 1) {
      const y = H * (0.2 + i * 0.08) + Math.sin(ratio01 * 6 + i) * 6;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.bezierCurveTo(W * 0.3, y - 18, W * 0.7, y + 18, W, y); ctx.stroke();
    }
    ctx.restore();
  }

  function drawCaption(ctx, W, H, caption, timeline) {
    const style = caption.style || timeline.style || "nexus";
    const text = String(caption.text || caption.label || "").trim();
    if (!text) return;
    const portrait = H > W;
    const fontSize = Math.round(W * (portrait ? 0.062 : 0.045));
    ctx.save();
    ctx.font = `800 ${fontSize}px "Pretendard", "Apple SD Gothic Neo", system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const maxWidth = W * 0.82;
    const lines = wrapText(ctx, text, maxWidth - fontSize * 1.2);
    const lineHeight = Math.round(fontSize * 1.28);
    const boxWidth = Math.min(maxWidth, Math.max(...lines.map((line) => ctx.measureText(line).width)) + fontSize * 1.4);
    const boxHeight = lines.length * lineHeight + fontSize * 0.8;
    const cx = W / 2;
    const bottom = H * (portrait ? 0.84 : 0.86);
    const top = bottom - boxHeight;
    if (style === "high_contrast") {
      ctx.fillStyle = "#ffe45e";
      roundRect(ctx, cx - boxWidth / 2, top, boxWidth, boxHeight, fontSize * 0.22); ctx.fill();
      ctx.fillStyle = "#0a0a0a";
    } else if (style === "minimal") {
      ctx.shadowColor = "rgba(0,0,0,0.85)";
      ctx.shadowBlur = 12;
      ctx.fillStyle = "#ffffff";
    } else {
      ctx.fillStyle = "rgba(4,12,24,0.78)";
      roundRect(ctx, cx - boxWidth / 2, top, boxWidth, boxHeight, fontSize * 0.3); ctx.fill();
      ctx.strokeStyle = "rgba(120,220,255,0.55)";
      ctx.lineWidth = 1.5;
      roundRect(ctx, cx - boxWidth / 2, top, boxWidth, boxHeight, fontSize * 0.3); ctx.stroke();
      ctx.fillStyle = "#7fe9ff";
      roundRect(ctx, cx - boxWidth / 2, top + boxHeight * 0.16, Math.max(3, fontSize * 0.12), boxHeight * 0.68, 2); ctx.fill();
      ctx.fillStyle = "#f6fbff";
    }
    lines.forEach((line, index) => {
      ctx.fillText(line, cx, top + fontSize * 0.4 + lineHeight * (index + 0.5));
    });
    ctx.restore();
  }

  function drawAudioStrip(ctx, W, H, audio, elapsed) {
    const peaks = Array.isArray(audio.waveform) && audio.waveform.length ? audio.waveform : waveformPeaks(audio.id || "audio", 32);
    const stripHeight = Math.round(H * 0.055);
    const y = H - stripHeight - Math.round(H * 0.025);
    const x = Math.round(W * 0.07);
    const width = Math.round(W * 0.86);
    ctx.save();
    ctx.fillStyle = "rgba(4,14,26,0.56)";
    roundRect(ctx, x, y, width, stripHeight, stripHeight / 2); ctx.fill();
    const barWidth = width / peaks.length;
    const progress = Math.max(0, Math.min(1, elapsed / Math.max(1, audio.duration_ms)));
    peaks.forEach((peak, index) => {
      const active = index / peaks.length <= progress;
      ctx.fillStyle = active ? "rgba(111,244,226,0.95)" : "rgba(91,148,196,0.55)";
      const barHeight = Math.max(2, peak * stripHeight * 0.72);
      ctx.fillRect(x + index * barWidth + barWidth * 0.22, y + (stripHeight - barHeight) / 2, Math.max(1, barWidth * 0.56), barHeight);
    });
    ctx.restore();
  }

  function drawHud(ctx, W, H, timeline, timeMs) {
    const portrait = H > W;
    const pad = Math.round(W * 0.05);
    ctx.save();
    ctx.textBaseline = "top";
    ctx.font = `700 ${Math.round(W * 0.024)}px ui-monospace, "SFMono-Regular", monospace`;
    ctx.fillStyle = "rgba(190,228,255,0.82)";
    ctx.textAlign = "left";
    ctx.fillText("NEXUS STUDIO PRO", pad, pad);
    ctx.textAlign = "right";
    ctx.fillText(`${timeline.ratio} · ${formatTimecode(timeMs)}`, W - pad, pad);
    // Progress bar.
    const barY = H - pad * 0.6;
    ctx.fillStyle = "rgba(120,180,230,0.25)";
    ctx.fillRect(pad, barY, W - pad * 2, Math.max(2, H * 0.005));
    ctx.fillStyle = "#7fe9ff";
    ctx.fillRect(pad, barY, (W - pad * 2) * clamp(timeMs / Math.max(1, timeline.duration_ms), 0, 1), Math.max(2, H * 0.005));
    if (portrait) {
      ctx.textAlign = "left";
      ctx.fillStyle = "rgba(190,228,255,0.55)";
      ctx.fillText("9:16 SHORTS", pad, pad + Math.round(W * 0.04));
    }
    ctx.restore();
  }

  function drawIdle(ctx, W, H) {
    const gradient = ctx.createLinearGradient(0, 0, W, H);
    gradient.addColorStop(0, "#05101f"); gradient.addColorStop(1, "#0a1c33");
    ctx.fillStyle = gradient; ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = "rgba(110,190,255,0.16)"; ctx.lineWidth = 1;
    for (let x = 0; x < W; x += W / 10) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }
    for (let y = 0; y < H; y += W / 10) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }
    ctx.fillStyle = "rgba(235,247,255,0.9)";
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.font = `800 ${Math.round(W * 0.06)}px "Pretendard", system-ui, sans-serif`;
    ctx.fillText("타임라인 준비", W / 2, H * 0.44);
    ctx.fillStyle = "rgba(160,205,240,0.75)";
    ctx.font = `500 ${Math.round(W * 0.034)}px "Pretendard", system-ui, sans-serif`;
    ctx.fillText("AI 자동 초안을 생성하거나 소재를 추가하세요", W / 2, H * 0.52);
  }

  /* ------------------------------------------------------------- UI mount -- */
  function mount(options = {}) {
    const root = options.root;
    if (!root) return null;
    if (root.__nexusNleHandle) return root.__nexusNleHandle;
    const $ = (id) => root.querySelector("#" + id) || document.getElementById(id);
    const canvas = $("nle-preview-canvas");
    if (!canvas) return null;
    const ctx = canvas.getContext("2d");

    const state = {
      timeline: null,
      selectedClipId: null,
      playMs: 0,
      playing: false,
      zoom: 60,
      snap: true,
      ratio: "9:16",
      transitionOverride: "auto",
      undo: [],
      redo: [],
      project: null,
      assets: [],
      raf: 0,
      lastTick: 0,
      rendering: false,
      shortsKit: null
    };
    const media = new Map();
    let audioContext = null;
    let audioOut = null;
    const mediaClips = () => (trackOf(state.timeline, "video")?.clips || []).filter((clip) => clip.source?.media_id);

    function pauseMedia(except) {
      media.forEach((item) => { if (item !== except && !item.video.paused) item.video.pause(); });
    }
    function syncMedia(clip, timeMs) {
      const item = clip?.source?.media_id ? media.get(clip.source.media_id) : null;
      pauseMedia(item);
      if (!item) return null;
      const video = item.video;
      const want = ((Number(clip.source_in_ms) || 0) + timeMs - clip.start_ms) / 1000;
      if (state.playing || state.rendering) {
        if (Math.abs(video.currentTime - want) > 0.25) video.currentTime = want;
        if (video.paused) video.play().catch(() => {});
      } else {
        if (!video.paused) video.pause();
        if (Math.abs(video.currentTime - want) > 0.03) video.currentTime = want;
      }
      return item;
    }
    function drawMedia(W, H, item) {
      ctx.fillStyle = "#000";
      ctx.fillRect(0, 0, W, H);
      if (!item) {
        ctx.fillStyle = "#cfe8ff";
        ctx.textAlign = "center";
        ctx.font = `600 ${Math.round(W * 0.045)}px sans-serif`;
        ctx.fillText("영상 파일을 다시 불러오세요", W / 2, H / 2);
        return;
      }
      const video = item.video;
      if (video.readyState < 2) return;
      const scale = Math.max(W / video.videoWidth, H / video.videoHeight);
      const w = video.videoWidth * scale, h = video.videoHeight * scale;
      ctx.drawImage(video, (W - w) / 2, (H - h) / 2, w, h);
    }
    function mediaAudioTrack() {
      if (!mediaClips().length) return null;
      if (!audioContext) {
        audioContext = new AudioContext();
        audioOut = audioContext.createMediaStreamDestination();
      }
      media.forEach((item) => {
        if (item.node) return;
        item.node = audioContext.createMediaElementSource(item.video);
        item.node.connect(audioContext.destination);
        item.node.connect(audioOut);
      });
      audioContext.resume();
      return audioOut.stream.getAudioTracks()[0] || null;
    }
    async function loadMediaFiles(files) {
      const list = Array.from(files || []);
      const videoFile = list.find((file) => file.type.startsWith("video/") || /\.(mp4|webm|mov)$/i.test(file.name));
      const srtFile = list.find((file) => /\.srt$/i.test(file.name));
      if (!videoFile && !srtFile) { notify("영상(mp4·webm) 또는 자막(srt) 파일을 선택하세요."); return; }
      try {
        const cues = srtFile ? parseSrt(await srtFile.text()) : [];
        if (srtFile && !cues.length) { notify("자막 파일에서 읽을 수 있는 자막이 없습니다."); return; }
        pause();
        if (!videoFile) {
          if (!state.timeline) { notify("먼저 영상 파일을 불러오세요."); return; }
          let next = clone(state.timeline);
          const track = trackOf(next, "caption");
          if (track) track.clips = [];
          cues.forEach((cue) => { if (cue.start_ms < next.duration_ms) next = addClip(next, "caption", { start_ms: cue.start_ms, duration_ms: Math.min(next.duration_ms, cue.end_ms) - cue.start_ms, text: cue.text, label: cue.text }); });
          applyTimeline(next);
          notify(`자막 ${cues.length}개를 불러왔습니다.`);
          return;
        }
        const video = document.createElement("video");
        const url = URL.createObjectURL(videoFile);
        video.preload = "auto";
        video.playsInline = true;
        video.src = url;
        await new Promise((resolve, reject) => {
          video.onloadeddata = resolve;
          video.onerror = () => reject(new Error("이 브라우저에서 열 수 없는 영상입니다."));
        });
        const mediaId = newId("media");
        media.set(mediaId, { video, url, node: null });
        video.onseeked = () => { if (!state.playing && !state.rendering) drawPreview(); };
        const ratio = video.videoWidth > video.videoHeight ? "16:9" : "9:16";
        const next = buildMediaTimeline({ mediaId, name: videoFile.name, durationMs: video.duration * 1000, ratio, cues });
        state.ratio = ratio;
        state.playMs = 0;
        state.selectedClipId = null;
        applyTimeline(next);
        notify(`영상을 불러왔습니다 · ${formatTimecode(next.duration_ms)} · 자막 ${cues.length}개`);
      } catch (error) {
        notify(error?.message || "파일을 불러오지 못했습니다.");
      }
    }

    const notify = (text) => {
      const status = $("nle-render-status");
      if (status) status.textContent = text;
      try { options.onStatus?.(text); } catch (_) {}
    };

    function syncRatioButtons() {
      root.querySelectorAll("[data-nle-ratio]").forEach((button) => {
        const active = button.dataset.nleRatio === state.ratio;
        button.classList.toggle("is-active", active);
        button.setAttribute("aria-pressed", String(active));
      });
      const long = mediaClips().length ? 1280 : 960;
      const [w, h] = state.ratio === "16:9" ? [long, long * 9 / 16] : [long * 9 / 16, long];
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      canvas.dataset.ratio = state.ratio;
    }

    function drawPreview() {
      if (!ctx) return;
      const W = canvas.width, H = canvas.height;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, W, H);
      const timeline = state.timeline;
      if (!timeline) { drawIdle(ctx, W, H); return; }
      const time = clamp(state.playMs, 0, timeline.duration_ms);
      const videoClips = trackOf(timeline, "video")?.clips || [];
      const video = activeClipAt(timeline, "video", time);
      const index = video ? videoClips.indexOf(video) : -1;
      const previous = index > 0 ? videoClips[index - 1] : null;
      const transition = state.transitionOverride !== "auto" ? state.transitionOverride : (video?.transition?.type || "none");
      const transitionMs = 620;
      const progress = video && transition !== "none" ? clamp((time - video.start_ms) / transitionMs, 0, 1) : 1;

      const isMedia = Boolean(video?.source?.media_id);
      const item = syncMedia(video, time);
      if (isMedia) {
        drawMedia(W, H, item);
        const cue = activeCaptionAt(timeline, time);
        if (cue) drawCaption(ctx, W, H, cue, timeline);
        return;
      }

      if (previous && progress < 1) drawShot(ctx, W, H, previous, timeline, 0);
      else if (!video) drawBackdrop(ctx, W, H, time / Math.max(1, timeline.duration_ms));
      if (video) {
        ctx.save();
        if (transition === "fade") ctx.globalAlpha = progress;
        else if (transition === "slide") ctx.translate((1 - progress) * W * 0.35, 0);
        else if (transition === "zoom") { const scale = 1.12 - 0.12 * progress; ctx.translate(W / 2, H / 2); ctx.scale(scale, scale); ctx.translate(-W / 2, -H / 2); ctx.globalAlpha = progress; }
        drawShot(ctx, W, H, video, timeline, time - video.start_ms);
        ctx.restore();
      }
      const audio = activeClipAt(timeline, "audio", time);
      if (audio) drawAudioStrip(ctx, W, H, audio, time - audio.start_ms);
      const caption = activeCaptionAt(timeline, time);
      if (caption) drawCaption(ctx, W, H, caption, timeline);
      drawHud(ctx, W, H, timeline, time);
    }

    function clampPlayhead() {
      const duration = Math.max(1000, state.timeline?.duration_ms || 30000);
      state.playMs = clamp(state.playMs, 0, duration);
    }

    function updateTransport() {
      const duration = Math.max(1000, state.timeline?.duration_ms || 30000);
      const timecode = $("nle-timecode");
      if (timecode) timecode.textContent = `${formatTimecode(state.playMs)} / ${formatTimecode(duration)}`;
      const scrubber = $("nle-scrubber");
      if (scrubber) { scrubber.max = String(duration); scrubber.value = String(Math.round(state.playMs)); }
      const play = $("nle-play");
      if (play) { play.textContent = state.playing ? "⏸" : "▶"; play.setAttribute("aria-label", state.playing ? "일시정지" : "재생"); play.setAttribute("aria-pressed", String(state.playing)); }
      const pxPerMs = state.zoom / 1000;
      const playhead = $("nle-playhead");
      if (playhead) playhead.style.left = `${LANE_HEAD + Math.round(state.playMs * pxPerMs)}px`;
      const sceneChip = $("nle-preview-scene");
      if (sceneChip) {
        const videoClips = trackOf(state.timeline, "video")?.clips || [];
        const index = videoClips.findIndex((clip) => state.playMs >= clip.start_ms && state.playMs < clipEnd(clip));
        sceneChip.textContent = index >= 0 ? `SCENE ${String(index + 1).padStart(2, "0")} / ${String(videoClips.length).padStart(2, "0")}` : "SCENE 00";
      }
      const stats = state.timeline ? timelineStats(state.timeline) : { clips: 0 };
      const summary = $("nle-tl-summary");
      if (summary) summary.textContent = `${stats.clips} 클립 · ${formatTimecode(duration)}`;
      const undo = $("nle-undo"), redo = $("nle-redo");
      if (undo) undo.disabled = !state.undo.length;
      if (redo) redo.disabled = !state.redo.length;
    }

    function renderTracks() {
      const inner = $("nle-tl-inner");
      const ruler = $("nle-tl-ruler");
      const tracksHost = $("nle-tl-tracks");
      if (!inner || !ruler || !tracksHost) return;
      const timeline = state.timeline;
      const duration = Math.max(1000, timeline?.duration_ms || 30000);
      const pxPerMs = state.zoom / 1000;
      const widthPx = Math.max(260, Math.round(duration * pxPerMs));
      inner.style.width = `${LANE_HEAD + widthPx}px`;

      // Ruler ticks.
      const steps = [250, 500, 1000, 2000, 5000, 10000, 15000, 30000, 60000];
      const step = steps.find((value) => value * pxPerMs >= 54) || 60000;
      let ticks = "";
      for (let ms = 0; ms <= duration; ms += step) {
        const major = ms % (step * 2) === 0 || ms === 0;
        const left = Math.round(ms * pxPerMs);
        ticks += `<span class="nle-tick${major ? " is-major" : ""}" style="left:${left}px"><i></i>${major ? `<b>${formatRuler(ms)}</b>` : ""}</span>`;
      }
      ruler.innerHTML = ticks;

      const laneDefs = [
        ["video", "V1", "VIDEO"],
        ["audio", "A1", "AUDIO"],
        ["caption", "C1", "CAPTION"]
      ];
      tracksHost.innerHTML = laneDefs.map(([kind, code, name]) => {
        const track = trackOf(timeline, kind);
        const clips = track?.clips || [];
        const blocks = clips.map((clip) => {
          const start = Math.max(0, Number(clip.start_ms) || 0);
          const length = Math.max(MIN_CLIP_MS * 0.5, Number(clip.duration_ms) || MIN_CLIP_MS);
          const left = Math.round(start * pxPerMs);
          const width = Math.max(10, Math.round(length * pxPerMs));
          const selected = clip.id === state.selectedClipId;
          const label = clip.kind === "caption" ? (clip.text || clip.label || "자막") : (clip.label || clip.kind);
          let body = "";
          if (kind === "audio") {
            const peaks = Array.isArray(clip.waveform) && clip.waveform.length ? clip.waveform : waveformPeaks(clip.id || "a", 24);
            body = `<span class="nle-clip-wave" aria-hidden="true">${peaks.map((peak) => `<i style="height:${Math.max(8, Math.round(peak * 100))}%"></i>`).join("")}</span><span class="nle-clip-label">${esc(label)}</span>`;
          } else if (kind === "video") {
            const palette = ((clip.source && clip.source.palette) || 0) % PALETTES.length;
            body = `<span class="nle-clip-thumb palette-${palette}" aria-hidden="true"></span><span class="nle-clip-label">${esc(label)}</span>${clip.transition && clip.transition.type && clip.transition.type !== "none" ? `<em class="nle-clip-badge">${esc(clip.transition.type)}</em>` : ""}`;
          } else {
            body = `<span class="nle-clip-caption-mark" aria-hidden="true">T</span><span class="nle-clip-label">${esc(label)}</span>`;
          }
          return `<div class="nle-clip kind-${kind}${selected ? " is-selected" : ""}${clip.asset_id ? " has-asset" : ""}" data-nle-clip="${esc(clip.id)}" data-kind="${kind}" role="button" tabindex="0" aria-pressed="${selected}" aria-label="${esc(label)} · ${formatTimecode(start)} · ${formatTimecode(length)}" style="left:${left}px;width:${width}px">
            <span class="nle-trim nle-trim-start" data-nle-trim="start" aria-hidden="true"></span>
            ${body}
            <span class="nle-trim nle-trim-end" data-nle-trim="end" aria-hidden="true"></span>
          </div>`;
        }).join("");
        const count = clips.length;
        return `<div class="nle-lane" data-nle-lane="${kind}">
          <div class="nle-lane-head"><b>${code}</b><small>${name} · ${count}</small></div>
          <div class="nle-lane-rail" data-nle-rail="${kind}" style="width:${widthPx}px">${blocks || `<span class="nle-lane-empty">${state.timeline ? (kind === "caption" ? "자막 없음 · AI 초안을 생성하거나 + 자막" : kind === "audio" ? "오디오 없음 · AI 초안 또는 + 오디오" : "비디오 클립 없음 · AI 초안을 생성하거나 + 빈 샷") : "타임라인이 비어 있습니다 · AI 자동 초안 생성"}</span>`}</div>
        </div>`;
      }).join("");

      updateTransport();
    }

    function renderInspector() {
      const host = $("nle-inspector");
      const chip = $("nle-selection-state");
      if (!host) return;
      const timeline = state.timeline;
      const scriptValue = String(options.getSource?.().script || "");
      const scriptBlock = `<details class="nle-script-edit"><summary>대본 편집 (편집기와 동기화)</summary><label class="nle-field">대본<textarea id="nle-meta-script" rows="4" maxlength="12000" placeholder="Hook / Body / Payoff 형식으로 입력하면 AI 초안이 문장별 자막과 장면을 배치합니다.">${esc(scriptValue)}</textarea></label></details>`;
      if (!timeline) {
        host.innerHTML = '<p class="nle-empty">타임라인에서 클립을 선택하면 라벨·전환·자막 스타일·대본을 편집할 수 있습니다.</p>' + scriptBlock;
        if (chip) chip.textContent = "선택 없음";
        bindScriptEditor();
        return;
      }
      const found = state.selectedClipId ? findClip(timeline, state.selectedClipId) : null;
      if (!found) {
        if (chip) chip.textContent = "선택 없음";
        host.innerHTML = `<div class="nle-meta-form">
            <label class="nle-field">프로젝트 제목<input id="nle-meta-title" maxlength="120" value="${esc(timeline.title || "")}"></label>
            <label class="nle-field">기본 자막 스타일<select id="nle-meta-style">
              <option value="nexus"${timeline.style === "nexus" ? " selected" : ""}>NEXUS 기본</option>
              <option value="minimal"${timeline.style === "minimal" ? " selected" : ""}>Minimal · 미니멀</option>
              <option value="high_contrast"${timeline.style === "high_contrast" ? " selected" : ""}>High Contrast · 고대비</option>
            </select></label>
            <label class="nle-field">타임라인 길이(ms)<input id="nle-meta-duration" type="number" min="1000" max="600000" step="500" value="${timeline.duration_ms}"></label>
            <button class="btn" type="button" id="nle-meta-apply">프로젝트 설정 적용</button>
          </div>
          <p class="nle-empty">클립을 선택하면 클립 단위 편집이 여기에 표시됩니다.</p>` + scriptBlock;
        bindScriptEditor();
        return;
      }
      const { clip } = found;
      if (chip) chip.textContent = clip.kind === "video" ? "VIDEO 클립" : clip.kind === "audio" ? "AUDIO 클립" : "CAPTION 자막";
      const kindLabel = clip.kind === "caption" ? "자막 텍스트" : clip.kind === "video" ? "장면 메모" : "구간 설명";
      host.innerHTML = `<div class="nle-clip-form" data-nle-kind="${clip.kind}">
          <label class="nle-field">라벨<input id="nle-clip-label" maxlength="160" value="${esc(clip.label || "")}"></label>
          <label class="nle-field">${kindLabel}<textarea id="nle-clip-text" rows="3" maxlength="1000">${esc(clip.text || "")}</textarea></label>
          <div class="nle-field-row">
            <label class="nle-field">시작(ms)<input id="nle-clip-start" type="number" min="0" step="100" value="${clip.start_ms}"></label>
            <label class="nle-field">길이(ms)<input id="nle-clip-duration" type="number" min="300" step="100" value="${clip.duration_ms}"></label>
          </div>
          ${clip.kind === "video" ? `<label class="nle-field">트랜지션<select id="nle-clip-transition">
              <option value="none"${clip.transition?.type === "none" || !clip.transition ? " selected" : ""}>하드 컷</option>
              <option value="fade"${clip.transition?.type === "fade" ? " selected" : ""}>페이드</option>
              <option value="slide"${clip.transition?.type === "slide" ? " selected" : ""}>슬라이드</option>
              <option value="zoom"${clip.transition?.type === "zoom" ? " selected" : ""}>줌</option>
            </select></label>` : ""}
          ${clip.kind === "caption" ? `<label class="nle-field">자막 스타일<select id="nle-clip-style">
              <option value="nexus"${(clip.style || timeline.style) === "nexus" ? " selected" : ""}>NEXUS 기본</option>
              <option value="minimal"${clip.style === "minimal" ? " selected" : ""}>Minimal · 미니멀</option>
              <option value="high_contrast"${clip.style === "high_contrast" ? " selected" : ""}>High Contrast · 고대비</option>
            </select></label>` : ""}
          <div class="nle-inspector-actions">
            <button class="btn primary" type="button" id="nle-clip-apply">변경 적용</button>
            <button class="btn" type="button" id="nle-clip-delete">클립 삭제</button>
          </div>
        </div>` + scriptBlock;
      bindScriptEditor();
      const apply = $("nle-clip-apply");
      if (apply) apply.onclick = () => {
        const patch = {
          label: $("nle-clip-label")?.value ?? clip.label,
          text: $("nle-clip-text")?.value ?? clip.text,
          start_ms: Number($("nle-clip-start")?.value),
          duration_ms: Number($("nle-clip-duration")?.value)
        };
        const transition = $("nle-clip-transition")?.value;
        if (transition) patch.transition = transition;
        const style = $("nle-clip-style")?.value;
        if (style) patch.style = style;
        applyTimeline(updateClip(state.timeline, clip.id, patch), { label: "클립 편집" });
        notify("클립 변경을 적용했습니다.");
      };
      const remove = $("nle-clip-delete");
      if (remove) remove.onclick = () => deleteSelectedClip();
    }

    function bindScriptEditor() {
      const node = $("nle-meta-script");
      if (!node) return;
      node.oninput = () => { try { options.onScriptChange?.(node.value); } catch (_) {} };
    }

    function shortsSourceForKit() {
      const source = options.getSource?.() || {};
      return {
        title: String(source.title || "").trim(),
        topic: String((source.trend && source.trend.topic) || source.title || "").trim(),
        trend: source.trend || null,
        script: String(source.script || ""),
        scenes: String(source.scenes || ""),
        durationMs: Number($("nle-duration")?.value) || 30000,
        tone: $("nle-shorts-tone")?.value || "hooking",
        style: source.style || "nexus",
        voiceProfile: source.voiceProfile
      };
    }
    function renderShortsKit() {
      const kit = state.shortsKit;
      const hookNode = $("nle-shorts-hook");
      const meta = $("nle-shorts-hook-meta");
      const list = $("nle-shorts-scenes");
      const status = $("nle-shorts-kit-state");
      const applyBtn = $("nle-shorts-apply");
      if (status) status.textContent = kit ? `세트 · ${kit.scenes.length}장면` : "세트 없음";
      if (applyBtn) applyBtn.disabled = !kit;
      if (hookNode) hookNode.textContent = kit ? kit.hook : "“장면별 대본·자막 만들기”를 누르면 첫 2초 후킹 문장을 제안합니다.";
      if (meta) meta.textContent = kit ? `${kit.tone_label} · 후킹 ${kit.hook_index + 1}/${Math.max(1, kit.hooks.length)} · 0~2초` : "";
      if (list) {
        list.innerHTML = kit
          ? kit.scenes.map((scene) => `<li data-nle-shorts-scene="${scene.index}"${scene.is_hook ? ' class="is-hook"' : ""}><b>${scene.is_hook ? "🎯 " : String(scene.index).padStart(2, "0") + " "}${esc(scene.label)}</b><span class="nle-shorts-caption">자막 · ${esc(scene.caption)}</span><small>${esc(scene.script)}</small></li>`).join("")
          : '<li class="nle-empty">대본과 장면 메모를 채운 뒤 세트를 만들면 장면별 대본·자막이 여기에 표시됩니다.</li>';
      }
    }
    function buildShortsSet(hookIndex) {
      const source = shortsSourceForKit();
      if (!String(source.title || source.script || source.scenes).trim()) {
        notify("대본이나 장면 메모를 먼저 입력하면 쇼츠 후킹·장면 세트를 만듭니다.");
        return null;
      }
      const kit = buildShortsKit({ ...source, hookIndex });
      state.shortsKit = kit;
      renderShortsKit();
      return kit;
    }

    function renderAssets() {
      const host = $("nle-ai-assets");
      if (host) {
        const assets = (state.assets || []).filter((asset) => asset && asset.asset_id);
        host.innerHTML = assets.length ? assets.map((asset) => `<div class="nle-asset-item">
            <div><strong>${esc(asset.label || asset.asset_id)}</strong><small>${esc(asset.sample ? "샘플 프리뷰" : (asset.media_type || "image"))} · ${esc(String(asset.asset_id).slice(0, 12))}</small></div>
            <button class="btn nle-mini" type="button" data-nle-add-asset="${esc(asset.asset_id)}"${asset.sample ? " disabled title=SAMPLE" : ""}>+ 영상 클립</button>
          </div>`).join("") : '<span class="nle-empty">AI Studio 자산을 불러오면 클립 소재로 추가할 수 있습니다.</span>';
      }
      const mediaHost = $("nle-project-media");
      const count = $("nle-project-media-count");
      const projectClips = [];
      (state.project?.tracks || []).forEach((track) => {
        (track.clips || []).forEach((clip) => projectClips.push({ kind: track.kind, asset_id: clip.asset_id, start: clip.timeline_start_ms, duration: clip.source_out_ms - clip.source_in_ms }));
        (track.cues || []).forEach((cue) => projectClips.push({ kind: "caption", text: cue.text, start: cue.start_ms, duration: cue.end_ms - cue.start_ms }));
      });
      if (count) count.textContent = String(projectClips.length);
      if (mediaHost) mediaHost.innerHTML = projectClips.length ? projectClips.slice(0, 12).map((clip) => `<div class="nle-asset-item is-static"><div><strong>${esc(clip.kind === "caption" ? (clip.text || "자막") : (clip.asset_id || clip.kind))}</strong><small>${esc(clip.kind)} · ${formatTimecode(clip.start)} · ${formatTimecode(Math.max(0, clip.duration))}</small></div></div>`).join("") : '<span class="nle-empty">프로젝트를 불러오면 클립이 여기에 표시됩니다.</span>';
      const loadButton = $("nle-load-project");
      if (loadButton) loadButton.disabled = projectClips.length === 0;
    }

    function renderJsonView() {
      const view = $("nle-json-view");
      if (view) view.textContent = state.timeline ? timelineToJson(state.timeline) : "";
    }

    function renderAll() {
      syncRatioButtons();
      renderTracks();
      renderInspector();
      renderAssets();
      renderJsonView();
      const draftState = $("nle-draft-state");
      if (draftState) draftState.textContent = state.timeline ? `초안 · ${timelineStats(state.timeline).clips} 클립` : "초안 없음";
      drawPreview();
    }

    function applyTimeline(next, options2 = {}) {
      if (!next) return;
      if (options2.pushUndo !== false && state.timeline) {
        state.undo.push(clone(state.timeline));
        if (state.undo.length > 80) state.undo.shift();
        state.redo = [];
      }
      state.timeline = next;
      if (next.ratio === "9:16" || next.ratio === "16:9") state.ratio = next.ratio;
      if (state.selectedClipId && !findClip(next, state.selectedClipId)) state.selectedClipId = null;
      clampPlayhead();
      renderAll();
    }

    function pause() {
      state.playing = false;
      if (!state.rendering) pauseMedia();
      if (state.raf) { cancelAnimationFrame(state.raf); state.raf = 0; }
      updateTransport();
    }
    function play() {
      if (!state.timeline) return;
      if (state.playing) { pause(); return; }
      const duration = state.timeline.duration_ms;
      if (state.playMs >= duration - 30) state.playMs = 0;
      state.playing = true;
      state.lastTick = performance.now();
      const tick = (now) => {
        if (!state.playing) return;
        const delta = now - state.lastTick;
        state.lastTick = now;
        state.playMs = Math.min(duration, state.playMs + delta);
        if (state.playMs >= duration) { pause(); drawPreview(); return; }
        updateTransport();
        drawPreview();
        state.raf = requestAnimationFrame(tick);
      };
      state.raf = requestAnimationFrame(tick);
      updateTransport();
    }

    function deleteSelectedClip() {
      const target = state.selectedClipId && state.timeline ? findClip(state.timeline, state.selectedClipId) : null;
      if (target?.clip.source?.media_id) {
        pause();
        const next = rippleDelete(state.timeline, state.selectedClipId);
        state.selectedClipId = null;
        applyTimeline(next);
        notify("선택한 구간을 잘라내고 뒤를 당겼습니다.");
        return;
      }
      if (!state.timeline || !state.selectedClipId) { notify("삭제할 클립을 먼저 선택하세요."); return; }
      const id = state.selectedClipId;
      applyTimeline(deleteClip(state.timeline, id), { label: "클립 삭제" });
      state.selectedClipId = null;
      notify("선택한 클립을 삭제했습니다.");
    }

    function splitAtPlayhead() {
      if (!state.timeline) { notify("분할할 타임라인이 없습니다."); return; }
      const time = Math.round(state.playMs);
      let targetId = null;
      const selected = state.selectedClipId ? findClip(state.timeline, state.selectedClipId) : null;
      if (selected && time > selected.clip.start_ms + MIN_CLIP_MS && time < clipEnd(selected.clip) - MIN_CLIP_MS) targetId = selected.clip.id;
      if (!targetId) {
        for (const kind of ["video", "audio", "caption"]) {
          const clip = activeClipAt(state.timeline, kind, time);
          if (clip && time > clip.start_ms + MIN_CLIP_MS && time < clipEnd(clip) - MIN_CLIP_MS) { targetId = clip.id; break; }
        }
      }
      if (!targetId) { notify("재생헤드가 클립 내부에 있을 때만 분할할 수 있습니다."); return; }
      const next = splitClip(state.timeline, targetId, time);
      if (JSON.stringify(next) === JSON.stringify(state.timeline)) { notify("분할 위치가 클립 경계에 너무 가깝습니다."); return; }
      applyTimeline(next, { label: "분할" });
      notify(`${formatTimecode(time)} 위치에서 클립을 분할했습니다.`);
    }

    function undo() {
      if (!state.undo.length) return;
      state.redo.push(clone(state.timeline));
      state.timeline = state.undo.pop();
      clampPlayhead();
      renderAll();
      notify("실행 취소했습니다.");
    }
    function redo() {
      if (!state.redo.length) return;
      state.undo.push(clone(state.timeline));
      state.timeline = state.redo.pop();
      clampPlayhead();
      renderAll();
      notify("다시 실행했습니다.");
    }

    function downloadFile(name, content, type) {
      const blob = content instanceof Blob ? content : new Blob([content], { type: type || "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url; link.download = name; link.rel = "noopener";
      document.body.appendChild(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    async function renderWebm() {
      if (!state.timeline) { notify("렌더할 타임라인이 없습니다."); return; }
      if (state.rendering) { state.rendering = false; pause(); notify("영상 렌더를 취소했습니다."); return; }
      if (typeof MediaRecorder === "undefined" || typeof canvas.captureStream !== "function") {
        notify("이 브라우저는 WebM 렌더(MediaRecorder)를 지원하지 않습니다. PNG 프레임 내보내기를 이용하세요.");
        return;
      }
      const mime = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"].find((type) => MediaRecorder.isTypeSupported(type));
      if (!mime) { notify("이 브라우저에서 지원하는 WebM 코덱이 없습니다."); return; }
      const duration = state.timeline.duration_ms;
      const stream = canvas.captureStream(FPS);
      const audioTrack = mediaAudioTrack();
      if (audioTrack) stream.addTrack(audioTrack);
      const recorder = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: audioTrack ? 6000000 : 2500000 });
      const chunks = [];
      recorder.ondataavailable = (event) => { if (event.data && event.data.size) chunks.push(event.data); };
      const done = new Promise((resolve) => { recorder.onstop = () => resolve(new Blob(chunks, { type: mime })); });
      state.rendering = true;
      state.playMs = 0;
      drawPreview();
      recorder.start(250);
      notify("영상 렌더 중… 0%");
      state.lastTick = performance.now();
      pause();
      await new Promise((resolve) => {
        const tick = (now) => {
          if (!state.rendering) { resolve(); return; }
          const delta = now - state.lastTick;
          state.lastTick = now;
          state.playMs = Math.min(duration, state.playMs + delta);
          updateTransport();
          drawPreview();
          const percent = Math.round(state.playMs / Math.max(1, duration) * 100);
          const status = $("nle-render-status");
          if (status && percent % 5 === 0) status.textContent = `영상 렌더 중… ${percent}%`;
          if (state.playMs >= duration) { resolve(); return; }
          requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
      });
      try { if (recorder.state !== "inactive") recorder.stop(); } catch (_) {}
      const blob = await done;
      state.rendering = false;
      pauseMedia();
      const bytes = blob.size || 0;
      if (!bytes) { notify("영상 렌더 결과가 비어 있습니다."); return; }
      downloadFile(`nexus-timeline-${Date.now()}.webm`, blob, "video/webm");
      notify(`WebM 렌더 완료 · ${formatTimecode(duration)} · ${(bytes / 1024 / 1024).toFixed(1)}MB (실시간 캔버스 렌더)`);
    }

    function addAssetClip(assetId) {
      const asset = (state.assets || []).find((item) => item && item.asset_id === assetId && !item.sample);
      if (!asset) return;
      let timeline = state.timeline || emptyTimeline({ title: options.getSource?.().title || "NEXUS Studio Draft", durationMs: 30000, ratio: state.ratio });
      const videoTrack = trackOf(timeline, "video");
      const start = Math.round(state.playMs / 100) * 100;
      const length = 3000;
      const palette = hashString(asset.asset_id) % SHOT_PALETTES;
      timeline = addClip(timeline, "video", {
        label: asset.label || `AI Studio · ${String(asset.asset_id).slice(0, 8)}`, text: "", start_ms: start, duration_ms: length,
        transition: { type: "fade" }, asset_id: asset.asset_id,
        source: { type: "asset", asset_id: asset.asset_id, label: asset.label || asset.asset_id, palette }
      });
      applyTimeline(timeline, { label: "에셋 클립" });
      notify(`AI Studio 에셋을 ${formatTimecode(start)} 위치에 영상 클립으로 추가했습니다.`);
    }

    function addBasicClip(kind) {
      let timeline = state.timeline || emptyTimeline({ title: options.getSource?.().title || "NEXUS Studio Draft", durationMs: 30000, ratio: state.ratio });
      const start = Math.round(state.playMs / 100) * 100;
      const base = { start_ms: start, duration_ms: kind === "caption" ? 1800 : 2500 };
      let clip;
      if (kind === "video") clip = { ...base, label: "새 장면", text: "", transition: { type: "fade" }, source: { type: "shot", palette: hashString("shot" + start) % SHOT_PALETTES } };
      else if (kind === "audio") clip = { ...base, label: "새 오디오 구간", source: { type: "voice" }, waveform: waveformPeaks("audio" + start, 24) };
      else clip = { ...base, label: "새 자막", text: "새 자막을 입력하세요", style: timeline.style || "nexus" };
      applyTimeline(addClip(timeline, kind, clip), { label: "클립 추가" });
      notify(`${kind === "video" ? "영상" : kind === "audio" ? "오디오" : "자막"} 클립을 추가했습니다.`);
    }

    /* ------------------------------------------------------- drag handling -- */
    let drag = null;
    const tracksHost = $("nle-tl-tracks");
    const inner = $("nle-tl-inner");
    const timelineScroll = $("nle-tl-scroll");
    function msFromClientX(clientX) {
      const rect = inner.getBoundingClientRect();
      return Math.max(0, (clientX - rect.left - LANE_HEAD) / (state.zoom / 1000));
    }
    function setPlayhead(ms) {
      clampPlayhead();
      state.playMs = clamp(Math.round(ms), 0, state.timeline?.duration_ms || 30000);
      updateTransport();
      drawPreview();
    }

    tracksHost?.addEventListener("pointerdown", (event) => {
      const target = event.target;
      const clipEl = target.closest?.("[data-nle-clip]");
      if (!clipEl || !state.timeline) {
        if (inner) { setPlayhead(msFromClientX(event.clientX)); startScrub(event); }
        return;
      }
      const clipId = clipEl.dataset.nleClip;
      const found = findClip(state.timeline, clipId);
      if (!found) return;
      pause();
      state.selectedClipId = clipId;
      renderTracks();
      renderInspector();
      drawPreview();
      const trimEl = target.closest?.("[data-nle-trim]");
      const snapshot = clone(state.timeline);
      const zoom = state.zoom / 1000;
      const liveElement = tracksHost.querySelector(`[data-nle-clip="${String(clipId).replace(/"/g, '\\"')}"]`) || clipEl;
      if (trimEl) {
        drag = { mode: "trim", edge: trimEl.dataset.nleTrim, clipId, startX: event.clientX, snapshot, moved: false, element: liveElement, originalStart: found.clip.start_ms, originalDuration: found.clip.duration_ms, zoom };
      } else {
        drag = { mode: "move", clipId, startX: event.clientX, snapshot, moved: false, element: liveElement, originalStart: found.clip.start_ms, originalDuration: found.clip.duration_ms, zoom };
      }
      event.preventDefault();
    });

    function startScrub(event) {
      scrub = { active: true };
      const move = (ev) => { if (scrub?.active) setPlayhead(msFromClientX(ev.clientX)); };
      const up = () => { scrub = null; window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    }
    let scrub = null;

    window.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const dx = event.clientX - drag.startX;
      if (Math.abs(dx) > 2) drag.moved = true;
      const deltaMs = dx / drag.zoom;
      const duration = state.timeline?.duration_ms || 30000;
      const element = drag.element;
      if (!element) return;
      if (drag.mode === "move") {
        let nextStart = clamp(drag.originalStart + deltaMs, 0, Math.max(0, duration - drag.originalDuration));
        if (state.snap) {
          const candidates = snapTimes(drag.snapshot, drag.clipId, [state.playMs]);
          const snapped = snapValue(nextStart, candidates, 240);
          if (snapped !== nextStart) nextStart = snapped;
          else {
            const snappedEnd = snapValue(nextStart + drag.originalDuration, candidates, 240) - drag.originalDuration;
            if (Math.abs(snappedEnd - nextStart) <= 240) nextStart = snappedEnd;
          }
        }
        nextStart = clamp(nextStart, 0, Math.max(0, duration - drag.originalDuration));
        drag.pendingStart = Math.round(nextStart);
        element.style.left = `${Math.round(drag.pendingStart * drag.zoom)}px`;
      } else if (drag.mode === "trim") {
        if (drag.edge === "start") {
          const end = drag.originalStart + drag.originalDuration;
          const nextStart = clamp(drag.originalStart + deltaMs, 0, end - MIN_CLIP_MS);
          drag.pendingStart = Math.round(nextStart);
          drag.pendingDuration = Math.round(end - nextStart);
          element.style.left = `${Math.round(drag.pendingStart * drag.zoom)}px`;
          element.style.width = `${Math.max(10, Math.round(drag.pendingDuration * drag.zoom))}px`;
        } else {
          const nextDuration = clamp(drag.originalDuration + deltaMs, MIN_CLIP_MS, duration - drag.originalStart);
          drag.pendingDuration = Math.round(nextDuration);
          element.style.width = `${Math.max(10, Math.round(drag.pendingDuration * drag.zoom))}px`;
        }
      }
    });

    window.addEventListener("pointerup", () => {
      if (!drag) return;
      const finished = drag;
      drag = null;
      if (!finished.moved) return;
      if (finished.mode === "move" && Number.isFinite(finished.pendingStart)) {
        const next = moveClip(finished.snapshot, finished.clipId, finished.pendingStart, { snap: state.snap, extra: [state.playMs] });
        applyTimeline(next, { label: "클립 이동" });
        notify(`클립을 ${formatTimecode(findClip(next, finished.clipId)?.clip.start_ms || 0)} 위치로 이동했습니다.`);
      } else if (finished.mode === "trim") {
        const edge = finished.edge;
        const delta = edge === "start" ? (finished.pendingStart - finished.originalStart) : (finished.pendingDuration - finished.originalDuration);
        if (Number.isFinite(delta) && delta !== 0) {
          const next = trimClip(finished.snapshot, finished.clipId, edge, delta, { snap: state.snap });
          applyTimeline(next, { label: edge === "start" ? "시작 트림" : "끝 트림" });
          notify(`클립 ${edge === "start" ? "시작" : "끝"} 트림을 적용했습니다.`);
        } else renderTracks();
      }
    });

    // Ruler click/drag also scrubs the playhead.
    const ruler = $("nle-tl-ruler");
    ruler?.addEventListener("pointerdown", (event) => {
      pause();
      setPlayhead(msFromClientX(event.clientX));
      startScrub(event);
    });
    timelineScroll?.addEventListener("pointerdown", (event) => {
      if (event.target === timelineScroll) { pause(); setPlayhead(msFromClientX(event.clientX)); startScrub(event); }
    });

    // Keyboard shortcuts on the editor (ignored while typing in fields).
    root.addEventListener("keydown", (event) => {
      const tag = String(event.target?.tagName || "").toLowerCase();
      if (["input", "textarea", "select"].includes(tag)) return;
      if (event.key === " ") { event.preventDefault(); play(); }
      else if (event.key === "Delete" || event.key === "Backspace") { event.preventDefault(); deleteSelectedClip(); }
      else if (event.key.toLowerCase() === "s") { event.preventDefault(); splitAtPlayhead(); }
      else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") { event.preventDefault(); if (event.shiftKey) redo(); else undo(); }
      else if (event.key === "ArrowLeft") { event.preventDefault(); pause(); setPlayhead(state.playMs - (event.shiftKey ? 1000 : 100)); }
      else if (event.key === "ArrowRight") { event.preventDefault(); pause(); setPlayhead(state.playMs + (event.shiftKey ? 1000 : 100)); }
    });

    // Transport and toolbar controls.
    $("nle-play") && ($("nle-play").onclick = play);
    $("nle-stop") && ($("nle-stop").onclick = () => { pause(); setPlayhead(0); });
    $("nle-scrubber") && ($("nle-scrubber").oninput = (event) => { const value = Number(event.target.value); pause(); setPlayhead(value); });
    root.querySelectorAll("[data-nle-ratio]").forEach((button) => {
      button.onclick = () => {
        state.ratio = button.dataset.nleRatio === "16:9" ? "16:9" : "9:16";
        if (state.timeline) state.timeline = setTimelineMeta(state.timeline, { ratio: state.ratio });
        syncRatioButtons();
        drawPreview();
        renderJsonView();
      };
    });
    $("nle-transition-preview") && ($("nle-transition-preview").onchange = (event) => { state.transitionOverride = event.target.value || "auto"; drawPreview(); });
    $("nle-split") && ($("nle-split").onclick = splitAtPlayhead);
    $("nle-delete-clip") && ($("nle-delete-clip").onclick = deleteSelectedClip);
    $("nle-undo") && ($("nle-undo").onclick = undo);
    $("nle-redo") && ($("nle-redo").onclick = redo);
    $("nle-snap-toggle") && ($("nle-snap-toggle").onclick = () => {
      state.snap = !state.snap;
      const button = $("nle-snap-toggle");
      button.setAttribute("aria-pressed", String(state.snap));
      button.textContent = state.snap ? "스냅 ON" : "스냅 OFF";
    });
    $("nle-zoom") && ($("nle-zoom").oninput = (event) => { state.zoom = clamp(Number(event.target.value) || 60, 24, 240); renderTracks(); drawPreview(); });
    $("nle-zoom-in") && ($("nle-zoom-in").onclick = () => { state.zoom = clamp(state.zoom + 12, 24, 240); if ($("nle-zoom")) $("nle-zoom").value = String(state.zoom); renderTracks(); });
    $("nle-zoom-out") && ($("nle-zoom-out").onclick = () => { state.zoom = clamp(state.zoom - 12, 24, 240); if ($("nle-zoom")) $("nle-zoom").value = String(state.zoom); renderTracks(); });

    $("nle-ai-draft") && ($("nle-ai-draft").onclick = () => {
      const source = options.getSource?.() || {};
      const title = String(source.title || "").trim();
      const script = String(source.script || "").trim();
      const scenes = String(source.scenes || "").trim();
      if (!title && !script && !scenes) {
        notify("대본이나 장면 메모를 먼저 입력하면 AI가 타임라인 초안을 자동 배치합니다.");
        return;
      }
      const durationMs = Number($("nle-duration")?.value) || 30000;
      const assets = (state.assets || []).filter((asset) => asset && asset.asset_id && !asset.sample);
      const next = buildAiDraftTimeline({
        title, script, scenes, trend: source.trend || null, assets, durationMs,
        ratio: state.ratio, style: source.style || "nexus", voiceProfile: source.voiceProfile
      });
      state.ratio = next.ratio;
      applyTimeline(next, { label: "AI 초안" });
      state.playMs = 0;
      state.selectedClipId = next.tracks[0].clips[0]?.id || null;
      renderAll();
      notify(`AI 자동 초안 생성 완료 · ${timelineStats(next).clips}개 클립 · ${formatTimecode(next.duration_ms)} 타임라인`);
    });

    $("nle-load-project") && ($("nle-load-project").onclick = () => {
      const project = options.getProject?.() || state.project;
      const source = options.getSource?.() || {};
      const next = projectToTimeline(project, { title: source.title || project?.title, jobId: options.getProjectJobId?.() });
      if (!next) { notify("불러온 프로젝트에 타임라인 클립이나 자막이 없습니다."); return; }
      applyTimeline(next, { label: "프로젝트 불러오기" });
      state.playMs = 0;
      notify(`프로젝트에서 ${timelineStats(next).clips}개 클립을 불러왔습니다.`);
    });

    $("nle-add-shot") && ($("nle-add-shot").onclick = () => addBasicClip("video"));
    $("nle-add-audio") && ($("nle-add-audio").onclick = () => addBasicClip("audio"));
    $("nle-add-caption") && ($("nle-add-caption").onclick = () => addBasicClip("caption"));
    const assetHost = $("nle-ai-assets");
    assetHost?.addEventListener("click", (event) => {
      const button = event.target.closest?.("[data-nle-add-asset]");
      if (button && !button.disabled) addAssetClip(button.dataset.nleAddAsset);
    });
    $("nle-assets-refresh") && ($("nle-assets-refresh").onclick = () => { try { options.onLoadAssets?.(); } catch (_) {} });
    $("nle-json-export") && ($("nle-json-export").onclick = () => {
      if (!state.timeline) { notify("내보낼 타임라인이 없습니다."); return; }
      downloadFile(`nexus-timeline-${Date.now()}.json`, timelineToJson(state.timeline), "application/json;charset=utf-8");
      notify("타임라인 JSON을 다운로드했습니다.");
    });
    $("nle-export-json") && ($("nle-export-json").onclick = () => $("nle-json-export")?.click());
    $("nle-export-srt") && ($("nle-export-srt").onclick = () => {
      if (!state.timeline) { notify("내보낼 타임라인이 없습니다."); return; }
      const srt = timelineToSrt(state.timeline);
      if (!srt.trim()) { notify("내보낼 자막 클립이 없습니다."); return; }
      downloadFile(`nexus-captions-${Date.now()}.srt`, srt, "text/plain;charset=utf-8");
      notify("SRT 자막을 다운로드했습니다.");
    });
    $("nle-render-png") && ($("nle-render-png").onclick = () => {
      drawPreview();
      canvas.toBlob((blob) => {
        if (!blob) { notify("현재 프레임을 캡처하지 못했습니다."); return; }
        downloadFile(`nexus-frame-${Math.round(state.playMs)}ms.png`, blob, "image/png");
        notify(`현재 프레임(${formatTimecode(state.playMs)})을 PNG로 저장했습니다.`);
      }, "image/png");
    });
    $("nle-media-open") && ($("nle-media-open").onclick = () => {
      if (audioContext) audioContext.resume();
      $("nle-media-input")?.click();
    });
    $("nle-media-input") && ($("nle-media-input").onchange = (event) => {
      void loadMediaFiles(event.target.files).finally(() => { event.target.value = ""; });
    });
    $("nle-render-webm") && ($("nle-render-webm").onclick = () => void renderWebm());
    $("nle-naver-package") && ($("nle-naver-package").onclick = () => { try { options.onRequestNaver?.(); } catch (_) {} });
    $("nle-open-publishing") && ($("nle-open-publishing").onclick = () => { try { options.onOpenPublishing?.(); } catch (_) {} });

    $("nle-shorts-build") && ($("nle-shorts-build").onclick = () => {
      const kit = buildShortsSet(0);
      if (kit) notify(`쇼츠 세트 생성 · ${kit.tone_label} · 후킹 “${kit.hook}”`);
    });
    $("nle-shorts-reroll") && ($("nle-shorts-reroll").onclick = () => {
      const current = state.shortsKit;
      const kit = buildShortsSet(current ? (current.hook_index + 1) : 0);
      if (kit) notify(`후킹만 교체했습니다 (${kit.hook_index + 1}/${Math.max(1, kit.hooks.length)}) · 장면 대본·자막은 그대로입니다.`);
    });
    $("nle-shorts-tone") && ($("nle-shorts-tone").onchange = () => {
      if (!state.shortsKit) return;
      const kit = buildShortsSet(0);
      if (kit) notify(`숏폼 톤을 ${kit.tone_label}(으)로 바꿨습니다.`);
    });
    $("nle-shorts-apply") && ($("nle-shorts-apply").onclick = () => {
      const kit = state.shortsKit || buildShortsSet(0);
      if (!kit) return;
      try { options.onApplyShortsKit?.(kit); } catch (_) {}
      const source = options.getSource?.() || {};
      const assets = (state.assets || []).filter((asset) => asset && asset.asset_id && !asset.sample);
      const next = buildAiDraftTimeline({
        title: source.title || kit.topic, script: kit.script_text, scenes: kit.scenes_text,
        trend: source.trend || null, assets, durationMs: kit.duration_ms, ratio: "9:16",
        style: source.style || "nexus", voiceProfile: source.voiceProfile
      });
      state.ratio = "9:16";
      applyTimeline(next, { label: "쇼츠 세트" });
      state.playMs = 0;
      state.selectedClipId = next.tracks[0].clips[0]?.id || null;
      renderAll();
      notify(`쇼츠 세트를 스튜디오·타임라인에 적용했습니다 · ${kit.scenes.length}장면 · ${formatTimecode(next.duration_ms)}`);
    });

    const handle = {
      getState: () => state,
      getTimeline: () => state.timeline,
      syncAssets(assets) { state.assets = Array.isArray(assets) ? assets : []; renderAssets(); },
      syncProject(project) {
        state.project = project || null;
        renderAssets();
        const button = $("nle-load-project");
        if (button) {
          const hasClips = (project?.tracks || []).some((track) => (track.clips || []).length || (track.cues || []).length);
          button.disabled = !hasClips;
        }
      },
      syncSource() {
        const source = options.getSource?.() || {};
        const summary = $("nle-source-summary");
        if (summary) {
          const parts = [];
          if (source.trend?.topic) parts.push(`트렌드 · ${source.trend.topic}`);
          if (source.title) parts.push(`제목 · ${source.title}`);
          if (String(source.script || "").trim()) parts.push(`대본 ${splitSentences(source.script).length}문장`);
          if (String(source.scenes || "").trim()) parts.push(`장면 ${splitScenes(source.scenes).length}개`);
          summary.textContent = parts.length ? parts.join(" · ") : "선택한 트렌드나 대본을 소재로 사용합니다. 스튜디오 편집기에서 대본을 입력해 보세요.";
        }
        const keywords = $("nle-keywords");
        if (keywords) {
          const script = String(source.script || "");
          const words = [...new Set((script.match(/[#A-Za-z가-힣]{2,}/g) || []).filter((word) => !/^(hook|body|payoff|the|and|for|with)$/i.test(word)))].slice(0, 8);
          keywords.innerHTML = words.length ? words.map((word) => `<span>#${esc(word)}</span>`).join("") : "";
        }
      },
      destroy() { pause(); state.destroyed = true; delete root.__nexusNleHandle; }
    };
    root.__nexusNleHandle = handle;

    // Initial paint.
    syncRatioButtons();
    renderAll();
    renderShortsKit();
    handle.syncSource();
    return handle;
  }

  const api = {
    FPS, MIN_CLIP_MS, MAX_TIMELINE_MS,
    formatTimecode, formatRuler, srtTime, splitSentences, splitScenes, cleanNarrationLine, cleanSceneLabel, waveformPeaks,
    SHORTS_TONES, shortsHookVariants, buildShortsKit, shortsKitToScript, shortsKitToScenes,
    emptyTimeline, timelineStats, timelineEnd, allClips, findClip, trackOf, clipEnd,
    buildAiDraftTimeline, distributeCaptions, parseSrt, buildMediaTimeline, rippleDelete,
    snapTimes, snapValue, moveClip, trimClip, splitClip, deleteClip, updateClip, addClip, setTimelineMeta,
    activeClipAt, activeCaptionAt, timelineToSrt, timelineToJson, ensureTimeline, parseTimeline, projectToTimeline,
    mount
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (global) global.NEXUS_STUDIO_NLE = api;
})(typeof window !== "undefined" ? window : (typeof globalThis !== "undefined" ? globalThis : this));
