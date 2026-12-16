"""Studio subtitle cue state helpers: unsaved-edit detection and ASR caption-track resolution."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import js_probe


ROOT = Path(__file__).resolve().parents[1]

CUE_STATE_PROBE = """
const fs = require('fs');
global.window = {};
const source = fs.readFileSync(process.argv[2], 'utf8');
new Function('window', source)(global.window);
const helpers = global.window.NEXUS_STUDIO_CUE_STATE;
if (!helpers) { console.error('NEXUS_STUDIO_CUE_STATE missing'); process.exit(2); }
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const dirty = payload.dirty.map(item => helpers.cueDraftsDirty(item.drafts, item.cues));
const resolved = payload.tracks.map(item => helpers.resolveCaptionTrack(item.tracks, item.language, item.current));
const tracks = payload.snapshot.tracks;
const snapshot = helpers.captionCueSnapshot(tracks);
// Mutate the source track after capturing: the snapshot must stay detached.
tracks[1].cues.push({ id: 'mutated', start_ms: 1, end_ms: 2, text: 'mutated' });
tracks[1].cues[0].text = 'mutated';
process.stdout.write(JSON.stringify({ dirty, resolved, snapshot, snapshotAfterMutation: helpers.captionCueSnapshot(tracks), scenario: snapshotScenario(helpers) }));
function snapshotScenario(h){
 const live=[{id:'cap',kind:'caption',language:'ko',cues:[{id:'a',start_ms:0,end_ms:1000,text:'A'}]}];
 const snap=h.captionCueSnapshot(live);
 const before=h.cueDraftsDirty(live[0].cues,snap.ko);
 live[0].cues.push({id:'b',start_ms:1000,end_ms:2000,text:'B'});
 const afterAdd=h.cueDraftsDirty(live[0].cues,snap.ko);
 const inMemoryBaseline=h.cueDraftsDirty(live[0].cues,live[0].cues);
 const savedSnap=h.captionCueSnapshot(live);
 const afterSave=h.cueDraftsDirty(live[0].cues,savedSnap.ko);
 live[0].cues[0].text='changed';
 const afterEdit=h.cueDraftsDirty(live[0].cues,savedSnap.ko);
 live[0].cues=JSON.parse(JSON.stringify(savedSnap.ko));
 const afterRestore=h.cueDraftsDirty(live[0].cues,savedSnap.ko);
 return {before,afterAdd,inMemoryBaseline,afterSave,afterEdit,afterRestore};
}
"""


def cue_state_payload():
    saved = [
        {"id": "cue-1", "start_ms": 0, "end_ms": 1200, "text": "첫 번째 자막"},
        {"id": "cue-2", "start_ms": 1500, "end_ms": 3000, "text": "두 번째 자막"},
    ]
    same = [dict(cue) for cue in saved]
    trimmed = [dict(cue) for cue in saved]
    trimmed[1]["text"] = "  두 번째 자막  "
    moved = [dict(cue) for cue in saved]
    moved[0]["start_ms"] = 250
    retimed = [dict(cue) for cue in saved]
    retimed[1]["end_ms"] = 3200
    rewritten = [dict(cue) for cue in saved]
    rewritten[0]["text"] = "수정된 자막"
    reordered = [saved[1], saved[0]]
    extra = saved + [{"id": "cue-3", "start_ms": 3200, "end_ms": 4000, "text": "세 번째"}]
    missing = saved[:1]
    dirty_cases = [
        (same, saved, False),
        (trimmed, saved, False),
        (moved, saved, True),
        (retimed, saved, True),
        (rewritten, saved, True),
        (reordered, saved, True),
        (extra, saved, True),
        (missing, saved, True),
        ([], [], False),
    ]
    tracks = [
        {"id": "audio-1", "kind": "audio", "language": "ko", "clips": []},
        {"id": "cap-ko", "kind": "caption", "language": "ko", "cues": []},
    ]
    with_english = tracks + [{"id": "cap-en", "kind": "caption", "language": "en", "cues": []}]
    track_cases = [
        ({"tracks": tracks, "language": "ja", "current": "cap-ko"}, {"track_id": "cap-ko", "reuse_existing": False}),
        ({"tracks": tracks, "language": "ko", "current": "cap-ko"}, {"track_id": "cap-ko", "reuse_existing": False}),
        ({"tracks": with_english, "language": "en", "current": "cap-ko"}, {"track_id": "cap-en", "reuse_existing": True}),
        ({"tracks": with_english, "language": "ko", "current": "cap-en"}, {"track_id": "cap-ko", "reuse_existing": True}),
        ({"tracks": tracks, "language": "ja", "current": "missing"}, {"track_id": None, "reuse_existing": False}),
        ({"tracks": [], "language": "ja", "current": "cap-ko"}, {"track_id": None, "reuse_existing": False}),
    ]
    snapshot_tracks = [
        {"id": "audio-1", "kind": "audio", "language": "ko", "clips": []},
        {"id": "cap-ko", "kind": "caption", "language": "ko", "cues": [
            {"id": "cue-1", "start_ms": 0, "end_ms": 1200, "text": "첫 번째 자막"},
        ]},
        {"id": "cap-en", "kind": "caption", "language": "en", "cues": [
            {"id": "cue-2", "start_ms": 1500, "end_ms": 3000, "text": "Second cue"},
        ]},
        {"id": "cap-ko-dup", "kind": "caption", "language": "ko", "cues": [
            {"id": "cue-dup", "start_ms": 0, "end_ms": 500, "text": "duplicate language"},
        ]},
        {"kind": "caption", "language": "ja"},
    ]
    return {
        "dirty": [{"drafts": drafts, "cues": cues} for drafts, cues, _ in dirty_cases],
        "expected_dirty": [expected for _, _, expected in dirty_cases],
        "tracks": [case for case, _ in track_cases],
        "expected_tracks": [expected for _, expected in track_cases],
        "snapshot": {"tracks": snapshot_tracks},
    }


class StudioCueStateHelperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = cue_state_payload()
        cls.result = js_probe.run_node(
            CUE_STATE_PROBE,
            args=[str(ROOT / "frontend" / "studio-cue-state.js")],
            stdin=json.dumps(cls.payload),
        )

    def setUp(self):
        if self.result is None:
            self.skipTest("no Node runtime available for the cue-state probe")

    def test_unsaved_cue_edits_are_detected(self):
        observed = json.loads(self.result)["dirty"]
        self.assertEqual(observed, self.payload["expected_dirty"])

    def test_asr_reuses_the_caption_track_of_the_detected_language(self):
        observed = json.loads(self.result)["resolved"]
        self.assertEqual(observed, self.payload["expected_tracks"])

    def test_caption_cue_snapshot_is_detached_per_language(self):
        observed = json.loads(self.result)["snapshot"]
        self.assertEqual(observed["ko"], [{"id": "cue-1", "start_ms": 0, "end_ms": 1200, "text": "첫 번째 자막"}])
        self.assertEqual(observed["en"], [{"id": "cue-2", "start_ms": 1500, "end_ms": 3000, "text": "Second cue"}])
        self.assertEqual(observed["ja"], [])
        # The first caption track of a language wins; audio tracks are ignored.
        self.assertNotIn("audio-1", observed)
        # Capturing then mutating the source track must not change the captured snapshot.
        self.assertEqual(observed["ko"][0]["text"], "첫 번째 자막")
        self.assertEqual(len(observed["en"]), 1)

    def test_unsaved_added_or_imported_cues_stay_dirty_until_saved(self):
        # Regression: the editor synced DOM drafts into the in-memory track on add/delete/import, so comparing
        # against the in-memory track marked those unsaved changes clean. Snapshot comparison keeps them dirty
        # until a successful save and drops them only when the confirmed discard restores the snapshot.
        scenario = json.loads(self.result)["scenario"]
        self.assertEqual(scenario["before"], False)
        self.assertEqual(scenario["afterAdd"], True)
        self.assertEqual(scenario["inMemoryBaseline"], False)
        self.assertEqual(scenario["afterSave"], False)
        self.assertEqual(scenario["afterEdit"], True)
        self.assertEqual(scenario["afterRestore"], False)

    def test_workspace_wires_cue_state_helpers(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for marker in (
            '<script src="/frontend/studio-cue-state.js"></script>',
            "function studioCueRowsDirty()",
            "function syncStudioCueDrafts()",
            "helper.cueDraftsDirty(studioCueDrafts(),cues)",
            "$('studio-cue-add').onclick=()=>{if(!activeStudioProjectEditable||!activeStudioProject)return;const track=syncStudioCueDrafts();",
            "const track=syncStudioCueDrafts();if(!track)return;track.cues=track.cues.filter(c=>c.id!==id);",
            "저장되지 않은 자막 수정은 취소됩니다. 계속할까요?",
            "$('studio-caption-track').value=studioCaptionTrackLanguage",
            "resolveStudioAsrCaptionTrack(track,result.language)",
            "helper.resolveCaptionTrack(activeStudioProject.tracks,language,currentTrack.id)",
            "if(!resolution.reuse_existing)target.language=language;",
            "function rememberStudioSavedCues(project){",
            "studioSavedCues=helper?.captionCueSnapshot?helper.captionCueSnapshot(project?.tracks||[]):{}",
            "function restoreStudioSavedCues(language){",
            "function studioCueRowsDirty(){const cues=studioSavedCues[$('studio-caption-track').value||'ko']||[]",
            "if(result.project){activeStudioProject=result.project;rememberStudioSavedCues(activeStudioProject);",
            "activeStudioProject=result.project;rememberStudioSavedCues(activeStudioProject);renderStudioTimelineVisual();",
            "if(activeStudioProjectJobId!==jobId||active.workspace_id!==workspaceId||activeStudioProject!==project)return false;activeStudioProject=result.project;rememberStudioSavedCues(activeStudioProject);",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, workspace)

    def test_dub_generation_guards_unsaved_subtitle_edits_and_restores_caption_state(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        start = workspace.index("$('studio-dub-generate').onclick=")
        end = workspace.index("$('voice-preview-generate').onclick=", start)
        dub = workspace[start:end]
        self.assertIn(
            "if(studioCueRowsDirty()&&!window.confirm(studioMediaText('저장되지 않은 자막 수정은 취소됩니다. 계속할까요?')))"
            "{status.textContent=studioMediaText('더빙 생성을 취소했습니다. 저장되지 않은 자막 수정은 유지됩니다.');return}",
            dub,
        )
        self.assertLess(
            dub.index("studioCueRowsDirty()&&!window.confirm(studioMediaText('저장되지 않은 자막 수정은 취소됩니다. 계속할까요?'))"),
            dub.index("$('studio-caption-track').value=language;"),
        )
        self.assertLess(
            dub.index("studioCueRowsDirty()&&!window.confirm(studioMediaText('저장되지 않은 자막 수정은 취소됩니다. 계속할까요?'))"),
            dub.index("const previousCaptionTrackLanguage="),
        )
        self.assertIn("const previousCaptionTrackLanguage=$('studio-caption-track').value,previousStudioCaptionLanguage=studioCaptionTrackLanguage", dub)
        self.assertIn("activeStudioProject=originalProject;$('studio-caption-track').value=previousCaptionTrackLanguage;syncStudioCaptionLanguageSelect(previousStudioCaptionLanguage);renderStudioTimelineVisual();renderStudioMediaTracks();renderStudioCues();", dub)
        self.assertIn("$('studio-caption-track').value=language;syncStudioCaptionLanguageSelect(language);", dub)

    def test_subtitle_export_and_editor_switches_preserve_unsaved_cue_edits(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for marker in (
            "function studioCueRowsForExport(){",
            "if(studioCueRowsDirty())return drafts.map(draft=>({id:draft.id,start_ms:Number(draft.start_ms),end_ms:Number(draft.end_ms),text:String(draft.text||'').trim()}));",
            "$('studio-subtitle-export-vtt').onclick=()=>{if(!activeStudioProject)return;const cues=studioCueRowsForExport(),",
            "$('studio-subtitle-export').onclick=()=>{if(!activeStudioProject)return;const cues=studioCueRowsForExport(),",
            "async function loadStudioProject(id,stage='queued'){if(studioCueRowsDirty()&&!window.confirm(studioMediaText('저장되지 않은 자막 수정은 취소됩니다. 계속할까요?')))return;",
            "if((track.cues.length||studioCueRowsDirty())&&!window.confirm(studioMediaText('현재 언어의 자막 구간을 자동 생성 결과로 교체할까요?')))return;",
            "if(asrCaptionTrack!==track&&asrCaptionTrack.cues.length&&!window.confirm(studioMediaText('감지된 언어의 기존 자막 구간을 자동 생성 결과로 교체할까요?')))",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, workspace)
        self.assertNotIn("$('studio-subtitle-export-vtt').onclick=()=>{if(!activeStudioProject)return;const cues=activeCaptionTrack(true).cues,", workspace)
        self.assertNotIn("$('studio-subtitle-export').onclick=()=>{if(!activeStudioProject)return;const cues=activeCaptionTrack(true).cues,", workspace)

    def test_import_add_and_clip_commands_keep_unsaved_cue_drafts(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        start = workspace.index("$('studio-subtitle-import').onchange=")
        end = workspace.index("$('studio-subtitle-export-vtt').onclick=", start)
        importer = workspace[start:end]
        self.assertIn("const targetJobId=activeStudioProjectJobId,targetProject=activeStudioProject,language=$('studio-caption-track').value||'ko';", importer)
        self.assertIn(
            "if(activeStudioProjectJobId!==targetJobId||activeStudioProject!==targetProject||($('studio-caption-track').value||'ko')!==language)throw Error('프로젝트가 변경되어 자막을 가져오지 않았습니다.');",
            importer,
        )
        self.assertIn(
            "if((track.cues.length||studioCueRowsDirty())&&!window.confirm(studioMediaText('현재 언어의 자막 구간을 가져온 자막으로 교체할까요? 기존 구간과 저장되지 않은 수정은 사라집니다.')))"
            "{$('studio-project-status').textContent=studioMediaText('자막 가져오기를 취소했습니다. 기존 자막은 유지됩니다.');return}",
            importer,
        )
        self.assertLess(importer.index("window.confirm(studioMediaText('현재 언어의 자막 구간을 가져온 자막으로 교체할까요?"), importer.index("track.cues=cues.sort("))
        for marker in (
            "$('studio-caption-track-add').onclick=()=>{if(!activeStudioProjectEditable||!activeStudioProject)return;const language=$('studio-caption-track').value;syncStudioCueDrafts();syncStudioCaptionLanguageSelect(language);renderStudioCues();",
            "if(studioCueRowsDirty()){if(!window.confirm(studioMediaText('저장되지 않은 자막 수정은 취소됩니다. 계속할까요?'))){$('studio-caption-track').value=studioCaptionTrackLanguage;return}restoreStudioSavedCues(studioCaptionTrackLanguage)}syncStudioCaptionLanguageSelect(language);renderStudioCues()};",
            "!activeStudioProjectJobId)return;syncStudioCueDrafts();const button=$('studio-media-upload'),originalProject=",
            "const jobId=activeStudioProjectJobId,workspaceId=active.workspace_id,project=activeStudioProject,language=$('studio-caption-track').value||'ko',drafts=studioCueRowsDirty()?studioCueDrafts():null;",
            "if(drafts&&($('studio-caption-track').value||'ko')===language){const target=activeCaptionTrack(true);if(target)target.cues=drafts.map(draft=>({id:draft.id,start_ms:Number(draft.start_ms),end_ms:Number(draft.end_ms),text:String(draft.text||'').trim()}))}",
            "const requestId=++studioProjectLoadRequestId,workspaceId=active.workspace_id;",
            "if(requestId!==studioProjectLoadRequestId||workspaceId!==active.workspace_id)return;",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, workspace)


if __name__ == "__main__":
    unittest.main()
