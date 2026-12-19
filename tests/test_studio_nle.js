/* Unit checks for the NEXUS Studio NLE timeline helpers (no browser needed).
   Run: node tests/test_studio_nle.js */
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../frontend/studio-nle.js", import.meta.url), "utf8");
const sandbox = {};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const nle = sandbox.NEXUS_STUDIO_NLE;

if (!nle) throw new Error("NEXUS_STUDIO_NLE was not exported");
const assert = (condition, message) => { if (!condition) throw new Error(message); };
const equal = (actual, expected, label) => {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(`${label}: expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
  }
};

/* ---------- formatting ---------- */
equal(nle.formatTimecode(0), "00:00.0", "zero timecode");
equal(nle.formatTimecode(30000), "00:30.0", "30s timecode");
equal(nle.formatTimecode(12345), "00:12.3", "tenths truncation");
equal(nle.formatTimecode(61500), "01:01.5", "minute rollover");
equal(nle.formatTimecode(-5), "00:00.0", "negative clamps to zero");
equal(nle.srtTime(1500), "00:00:01,500", "srt timestamp");
equal(nle.srtTime(3661234), "01:01:01,234", "srt timestamp hours");

/* ---------- script + scene parsing ---------- */
const script = [
  "Hook",
  "AI 크리에이터 시장이 빠르게 커지고 있습니다.",
  "",
  "Body",
  "국내외 크리에이터가 같은 도구를 씁니다. 편집 자동화가 핵심입니다. 숏폼 제작 비용이 절반으로 줄었습니다.",
  "",
  "Payoff",
  "다음 트렌드를 미리 잡는 사람이 유리합니다."
].join("\n");
const sentences = nle.splitSentences(script);
assert(!sentences.includes("Hook") && !sentences.includes("Body") && !sentences.includes("Payoff"), "script labels are stripped: " + JSON.stringify(sentences));
assert(sentences.length === 5, "sentences count: " + sentences.length);
assert(sentences[0].startsWith("AI 크리에이터 시장"), "first sentence");
/* long lines are split into caption-sized chunks */
const longChunks = nle.splitSentences("가".repeat(60) + " " + "나".repeat(30));
assert(longChunks.length >= 2 && longChunks.every(chunk => [...chunk].length <= 60), "long script lines are chunked: " + JSON.stringify(longChunks.map(c => c.length)));

const scenesText = "장면 1 · 오프닝 / 시장 그래프\n장면 2 · 핵심 설명 / 편집 자동화 화면\n장면 3 · 결론 / CTA";
const scenes = nle.splitScenes(scenesText);
equal(scenes, [
  { label: "오프닝", note: "시장 그래프" },
  { label: "핵심 설명", note: "편집 자동화 화면" },
  { label: "결론", note: "CTA" }
], "scene parsing");

/* ---------- AI draft timeline ---------- */
const assets = [
  { asset_id: "asset-1111", label: "모델 컷", media_type: "image/png" },
  { asset_id: "asset-2222", label: "착장 컷", media_type: "image/jpeg" },
  { asset_id: "sample-1", label: "샘플", sample: true }
];
const draft = nle.buildAiDraftTimeline({ title: "AI 크리에이터 트렌드 정리", script, scenes: scenesText, assets, durationMs: 30000, ratio: "9:16", style: "nexus", voiceProfile: "ko-KR-SunHiNeural", trend: { region: "KR", topic: "AI 크리에이터 트렌드" } });

equal(draft.version, 1, "timeline version");
equal(draft.duration_ms, 30000, "timeline duration");
equal(draft.ratio, "9:16", "timeline ratio");
equal(draft.fps, 30, "timeline fps");
equal(draft.tracks.map(track => track.kind), ["video", "audio", "caption"], "three tracks in order");
equal(draft.tracks.map(track => track.clips.length), [3, 3, 5], "clip counts per track");

const video = nle.trackOf(draft, "video").clips;
const audio = nle.trackOf(draft, "audio").clips;
const captions = nle.trackOf(draft, "caption").clips;

/* video shots cover the whole timeline without gaps or overlap */
let cursor = 0;
video.forEach((clip, index) => {
  assert(clip.start_ms === cursor, `video clip ${index} starts where the previous ended: ${clip.start_ms} != ${cursor}`);
  assert(clip.duration_ms >= 300, "video clip minimum duration");
  cursor += clip.duration_ms;
});
equal(cursor, 30000, "video track fills the timeline");
equal(video.map(clip => clip.transition.type), ["none", video[1].transition.type, video[2].transition.type], "first shot starts on a hard cut");
assert(video.slice(1).every(clip => ["fade", "slide", "zoom"].includes(clip.transition.type)), "later shots carry a preview transition");
/* AI Studio sample assets are never used; real assets are assigned in order */
equal(video.map(clip => clip.asset_id), ["asset-1111", "asset-2222", "asset-1111"], "real AI Studio assets attached in order");
assert(video.every(clip => clip.source.type === "asset"), "asset shots are typed as asset");

/* captions sit inside the timeline, never overlap and carry the script text */
captions.forEach((clip, index) => {
  assert(clip.kind === "caption" && clip.text && clip.label === clip.text, `caption ${index} text`);
  assert(clip.start_ms >= 0 && clip.start_ms + clip.duration_ms <= 30000, `caption ${index} inside the timeline`);
  if (index > 0) assert(captions[index - 1].start_ms + captions[index - 1].duration_ms <= clip.start_ms, `caption ${index} overlaps the previous cue`);
});
assert(captions.map(clip => clip.text).join(" ").includes("편집 자동화가 핵심입니다."), "script sentence reaches a caption cue");
equal(audio.map(clip => clip.start_ms), video.map(clip => clip.start_ms), "voice segments share shot timing");
assert(audio.every(clip => clip.waveform.length === 32 && clip.source.type === "voice"), "voice clips carry a deterministic waveform");

/* without AI Studio assets the draft uses shot palettes */
const shotDraft = nle.buildAiDraftTimeline({ title: "샷 초안", script, scenes: "", assets: [], durationMs: 15000 });
const shotClips = nle.trackOf(shotDraft, "video").clips;
assert(shotClips.length >= 2 && shotClips.every(clip => clip.source.type === "shot" && clip.asset_id === null), "shot fallback without assets");
equal(nle.timelineEnd(shotDraft), 15000, "shot draft covers the selected duration");
assert(nle.trackOf(shotDraft, "caption").clips.length >= 1, "draft creates captions without scene notes");

/* empty script still produces a usable scene-derived draft */
const thinDraft = nle.buildAiDraftTimeline({ title: "제목만", script: "", scenes: "", assets: [], durationMs: 15000 });
assert(thinDraft.tracks.every(track => track.clips.length >= 1), "thin draft keeps all three tracks alive");

/* duration is clamped to the allowed range */
assert(nle.buildAiDraftTimeline({ script, durationMs: 400000 }).duration_ms === 60000, "draft max duration clamp");
assert(nle.buildAiDraftTimeline({ script, durationMs: 1000 }).duration_ms === 5000, "draft min duration clamp");

/* ---------- move / snap ---------- */
const video2 = video[1];
let moved = nle.moveClip(draft, video2.id, 11900, { snap: true, extra: [12000] });
equal(nle.findClip(moved, video2.id).clip.start_ms, 12000, "move snaps to a playhead/extra candidate");
moved = nle.moveClip(draft, video2.id, 25000, { snap: true });
equal(nle.findClip(moved, video2.id).clip.start_ms, 20000, "move snaps to the neighbouring clip start/end: " + nle.findClip(moved, video2.id).clip.start_ms);
moved = nle.moveClip(draft, video2.id, 99000, { snap: false });
equal(nle.findClip(moved, video2.id).clip.start_ms, 20000, "move clamps to the timeline end");
moved = nle.moveClip(draft, video2.id, -500, { snap: false });
equal(nle.findClip(moved, video2.id).clip.start_ms, 0, "move clamps at zero");
equal(nle.findClip(draft, video2.id).clip.start_ms, 10000, "move returns a new timeline (original untouched)");

/* ---------- trim ---------- */
let trimmed = nle.trimClip(draft, video[0].id, "end", -1200, { snap: false });
equal(nle.findClip(trimmed, video[0].id).clip.duration_ms, 8800, "end trim shortens the clip");
trimmed = nle.trimClip(draft, video[0].id, "end", -999999, { snap: false });
equal(nle.findClip(trimmed, video[0].id).clip.duration_ms, 300, "end trim respects the minimum clip length");
trimmed = nle.trimClip(draft, video[1].id, "start", 1500, { snap: false });
const trimmedClip = nle.findClip(trimmed, video[1].id).clip;
equal(trimmedClip.start_ms, 11500, "start trim moves the clip start");
equal(trimmedClip.duration_ms, 8500, "start trim shortens the clip");
trimmed = nle.trimClip(draft, video[1].id, "start", 999999, { snap: false });
equal(nle.findClip(trimmed, video[1].id).clip.duration_ms, 300, "start trim keeps the minimum clip length");
trimmed = nle.trimClip(draft, video[1].id, "end", 90000, { snap: false });
assert(nle.findClip(trimmed, video[1].id).clip.start_ms + nle.findClip(trimmed, video[1].id).clip.duration_ms <= 30000, "end trim never passes the timeline duration");

/* ---------- split / delete ---------- */
let split = nle.splitClip(draft, video[0].id, 4000);
let videoAfter = nle.trackOf(split, "video").clips;
equal(videoAfter.length, 4, "split adds one clip");
equal(videoAfter[0].id, video[0].id, "first half keeps the clip id");
equal([videoAfter[0].start_ms, videoAfter[0].duration_ms, videoAfter[1].start_ms, videoAfter[1].duration_ms], [0, 4000, 4000, 6000], "split geometry");
assert(videoAfter[1].id !== videoAfter[0].id, "second half gets a new id");
/* boundary splits are refused */
equal(nle.splitClip(draft, video[0].id, 0).tracks[0].clips.length, 3, "split at clip start refused");
equal(nle.splitClip(draft, video[0].id, 10000).tracks[0].clips.length, 3, "split at clip end refused");
equal(nle.splitClip(draft, video[0].id, 100).tracks[0].clips.length, 3, "split inside the minimum length refused");
equal(nle.splitClip(draft, "missing", 4000).tracks[0].clips.length, 3, "split of an unknown clip is a no-op");

/* caption split divides the words between both halves */
const cap = captions[1];
const capMid = cap.start_ms + Math.round(cap.duration_ms / 2);
const capSplit = nle.splitClip(draft, cap.id, capMid);
const capClips = nle.trackOf(capSplit, "caption").clips;
const firstCap = capClips.find(clip => clip.id === cap.id);
const secondCap = capClips.find(clip => clip.start_ms === capMid);
assert(secondCap && firstCap.text && secondCap.text && firstCap.text !== secondCap.text, "caption text split across both halves: " + JSON.stringify([firstCap && firstCap.text, secondCap && secondCap.text]));
equal(firstCap.start_ms + firstCap.duration_ms, capMid, "caption split timing");

/* audio split keeps deterministic waveform slices */
const aud = audio[0];
const audMid = aud.start_ms + Math.round(aud.duration_ms / 2);
const audSplit = nle.splitClip(draft, aud.id, audMid);
const audClips = nle.trackOf(audSplit, "audio").clips;
const audFirst = audClips.find(clip => clip.id === aud.id);
const audSecond = audClips.find(clip => clip.start_ms === audMid);
assert(audFirst.waveform.length + audSecond.waveform.length === aud.waveform.length, "waveform slices add up");
equal([...audFirst.waveform, ...audSecond.waveform], aud.waveform, "waveform order preserved across split");

/* delete removes the clip */
const deleted = nle.deleteClip(draft, captions[0].id);
equal(nle.trackOf(deleted, "caption").clips.length, 4, "delete removes one caption");
equal(nle.findClip(deleted, captions[0].id), null, "deleted clip is gone");
equal(nle.trackOf(draft, "caption").clips.length, 5, "delete returns a new timeline");

/* ---------- update / add / meta ---------- */
const edited = nle.updateClip(draft, captions[0].id, { text: "수정된 자막", style: "high_contrast" });
equal(nle.findClip(edited, captions[0].id).clip.text, "수정된 자막", "caption text update");
equal(nle.findClip(edited, captions[0].id).clip.label, "수정된 자막", "caption label follows text");
equal(nle.findClip(edited, captions[0].id).clip.style, "high_contrast", "caption style update");
const transitionEdit = nle.updateClip(draft, video[1].id, { transition: "slide", label: "변경된 장면", text: "메모" });
equal(nle.findClip(transitionEdit, video[1].id).clip.transition.type, "slide", "transition update");
const badTransition = nle.updateClip(draft, video[1].id, { transition: "wipe" });
equal(nle.findClip(badTransition, video[1].id).clip.transition.type, "none", "unknown transition falls back to a hard cut");
const added = nle.addClip(draft, "video", { label: "추가 샷", start_ms: 12000, duration_ms: 2000, source: { type: "shot", palette: 1 }, transition: { type: "fade" } });
assert(nle.trackOf(added, "video").clips.some(clip => clip.label === "추가 샷" && clip.id), "addClip appends a clip with an id");
assert(nle.trackOf(added, "video").clips.every((clip, index, list) => index === 0 || list[index - 1].start_ms <= clip.start_ms), "track clips stay sorted by start");
const meta = nle.setTimelineMeta(draft, { title: "새 제목", duration_ms: 20000 });
equal(meta.title, "새 제목", "title update");
assert(nle.allClips(meta).every(({ clip }) => clip.start_ms + clip.duration_ms <= 20000), "shortening the timeline clamps clips");

/* ---------- active clip queries ---------- */
equal(nle.activeClipAt(draft, "video", 0).label, video[0].label, "active video at 0");
equal(nle.activeClipAt(draft, "video", 9999).label, video[0].label, "active video at the end of the first shot");
equal(nle.activeClipAt(draft, "video", 10000).label, video[1].label, "active video at the next boundary");
equal(nle.activeClipAt(draft, "video", 30000), null, "no active video at the timeline end");
equal(nle.activeCaptionAt(draft, captions[0].start_ms + 10).id, captions[0].id, "active caption");

/* ---------- SRT + JSON round trip ---------- */
const srt = nle.timelineToSrt(draft);
assert(srt.startsWith("1\n00:00:00,400 -->"), "srt first cue header: " + srt.slice(0, 60));
assert(srt.includes("AI 크리에이터 시장이 빠르게 커지고 있습니다."), "srt carries caption text");
equal(srt.trim().split(/\n\n/).length, captions.length, "srt cue blocks");

const jsonText = nle.timelineToJson(draft);
const roundTrip = nle.parseTimeline(jsonText);
equal(roundTrip.tracks.map(track => track.kind), ["video", "audio", "caption"], "JSON round trip keeps tracks");
equal(roundTrip.duration_ms, 30000, "JSON round trip keeps duration");
equal(roundTrip.tracks[0].clips.length, 3, "JSON round trip keeps clips");
equal(nle.parseTimeline(JSON.stringify(split)).tracks[0].clips.length, 4, "JSON round trip keeps split clips");

let threw = false;
try { nle.parseTimeline("{ not json"); } catch (_) { threw = true; }
assert(threw, "invalid JSON is rejected");
threw = false;
try { nle.parseTimeline(JSON.stringify({ version: 1 })); } catch (_) { threw = true; }
assert(threw, "timeline without tracks is rejected");
/* imported clips without ids/durations get safe defaults and lose unknown tracks */
const normalized = nle.ensureTimeline({ title: "가져온 타임라인", duration_ms: 20000, tracks: [
  { kind: "video", clips: [{ start_ms: -20, duration_ms: 0, label: "가져온 클립" }] },
  { kind: "unknown", clips: [{ start_ms: 0, duration_ms: 1000 }] }
] });
equal(normalized.tracks.length, 3, "unknown tracks are dropped and the three standard tracks exist");
assert(normalized.tracks[0].clips[0].start_ms === 0 && normalized.tracks[0].clips[0].duration_ms === 300 && normalized.tracks[0].clips[0].id, "imported clip defaults: " + JSON.stringify(normalized.tracks[0].clips[0]));

/* ---------- hosted Studio project conversion ---------- */
const project = {
  revision: 4, duration_ms: 60000,
  tracks: [
    { id: "t-video", kind: "video", clips: [{ id: "c1", asset_id: "asset-video-123456", source_in_ms: 0, source_out_ms: 4000, timeline_start_ms: 1000, rate: 1 }] },
    { id: "t-image", kind: "image", clips: [{ id: "c2", asset_id: "asset-image-abcdef", source_in_ms: 0, source_out_ms: 5000, timeline_start_ms: 5000, rate: 1 }] },
    { id: "t-audio", kind: "audio", language: "ko", clips: [{ id: "c3", asset_id: "asset-audio-zzzzzz", source_in_ms: 0, source_out_ms: 2000, timeline_start_ms: 0, rate: 2 }] },
    { id: "t-caption", kind: "caption", language: "ko", cues: [{ id: "q1", start_ms: 500, end_ms: 2500, text: "호스트 자막" }] }
  ]
};
const converted = nle.projectToTimeline(project, { title: "불러온 프로젝트", jobId: "job-1" });
equal(converted.tracks.map(track => track.kind), ["video", "audio", "caption"], "project conversion tracks");
equal(converted.tracks[0].clips.length, 2, "video + image clips land on the video track");
equal(converted.tracks[0].clips.map(clip => clip.start_ms), [1000, 5000], "converted video timing");
equal(converted.tracks[1].clips[0].duration_ms, 1000, "audio clip length follows source range and rate");
equal(converted.tracks[2].clips[0].text, "호스트 자막", "caption cues converted");
equal(converted.tracks[2].clips[0].duration_ms, 2000, "caption cue duration");
equal(converted.duration_ms, 60000, "project duration kept");
equal(converted.source.project_job_id, "job-1", "project reference kept");
equal(nle.projectToTimeline({ tracks: [] }), null, "empty project has no timeline");
equal(nle.projectToTimeline(null), null, "missing project has no timeline");

/* ---------- stats ---------- */
const stats = nle.timelineStats(draft);
equal([stats.clips, stats.video, stats.audio, stats.caption, stats.end], [11, 3, 3, 5, 30000], "timeline stats");


/* ---------- shorts production kit (2026-12-19) ---------- */
const shortsInput = {
  title: "가습기 추천", topic: "가습기 추천",
  script: "가습기 고를 때 용량과 소음을 먼저 보세요. 가성비 모델은 비교표를 확인하세요. 밤새 사용하는 분들은 물통 크기도 보세요.",
  scenes: "장면 1 · 오프닝 / 안개 자욱한 방\n장면 2 · 핵심 설명 / 비교표\n장면 3 · 마무리 / CTA"
};
const kit = nle.buildShortsKit({ ...shortsInput, tone: "hooking" });
assert(kit.hook && kit.hooks.length >= 4, "shorts hook variants generated");
equal(kit.scenes[0].is_hook, true, "first scene is the 2-second hook");
assert(kit.scenes[0].label.includes("0~2초"), "hook scene label mentions first 2 seconds");
equal(kit.scenes[0].duration_ms, 2000, "hook scene lasts 2 seconds");
equal(kit.scenes[0].script, kit.hook, "hook scene script carries the hook line");
assert(kit.scenes.slice(1).every(scene => scene.script && scene.caption), "every scene has script + caption");
assert(kit.scenes.length === 4 && kit.scenes.length <= 6, "scene set built from script/scenes");
equal(kit.tone_label, "후킹 강조", "hooking tone label");
assert(nle.shortsKitToScript(kit).startsWith("Hook\n" + kit.hook), "kit script text starts with Hook line");
assert(nle.shortsKitToScenes(kit).startsWith("장면 1 · 후킹 · 0~2초"), "kit scenes text starts with hook scene");
const kitReroll = nle.buildShortsKit({ ...shortsInput, tone: "hooking", hookIndex: 1 });
assert(kitReroll.hook !== kit.hook, "reroll changes the hook line only");
equal(kitReroll.scenes.slice(1).map(scene => scene.script), kit.scenes.slice(1).map(scene => scene.script), "reroll keeps body scene scripts identical");
equal(kitReroll.hook_index, 1, "reroll index stored");
const kitReview = nle.buildShortsKit({ ...shortsInput, tone: "review" });
assert(kitReview.hook !== kit.hook && kitReview.tone_label === "담백 리뷰", "tone switch changes hook and label");
assert(nle.shortsHookVariants({ topic: "가습기", tone: "hooking" }).every(line => line.includes("가습기")), "all hook variants contain topic");
assert(Object.keys(nle.SHORTS_TONES).join(",") === "hooking,review,friendly,info", "four shorts tones exported");
/* default AI draft timeline is untouched by the kit (3,3,5 clip layout) */
const untouched = nle.buildAiDraftTimeline({ title: "AI 크리에이터 트렌드 정리", script, scenes: scenesText, assets, durationMs: 30000, ratio: "9:16", style: "nexus", voiceProfile: "ko-KR-SunHiNeural", trend: { region: "KR", topic: "AI 크리에이터 트렌드" } });
equal(untouched.tracks[0].clips.map(clip => clip.duration_ms), draft.tracks[0].clips.map(clip => clip.duration_ms), "default AI draft clip layout unchanged");
equal(untouched.tracks.map(track => track.kind), ["video", "audio", "caption"], "default AI draft track kinds unchanged");

console.log("NEXUS_STUDIO_NLE: all checks passed");
