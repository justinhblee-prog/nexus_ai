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
process.stdout.write(JSON.stringify({ dirty, resolved, snapshot, snapshotAfterMutation: helpers.captionCueSnapshot(tracks), scenario: snapshotScenario(helpers), duration: durationScenario(helpers), subtitles: subtitleScenario(helpers) }));
function durationScenario(h){
 const make=()=>({duration_ms:60000,tracks:[
  {id:'video',kind:'video',clips:[{id:'clip-1',asset_id:'asset-1',source_in_ms:0,source_out_ms:30000,timeline_start_ms:0,rate:1}]},
  {id:'captions',kind:'caption',language:'ko',cues:[{id:'cue-1',start_ms:0,end_ms:55000,text:'x'}]}]});
 const within=h.fitProjectDuration(make());
 const longClip=make();longClip.tracks[0].clips[0].source_out_ms=90000;
 const clipFit=h.fitProjectDuration(longClip);
 const longCue=make();longCue.tracks[1].cues[0].end_ms=75000;
 const cueFit=h.fitProjectDuration(longCue);
 const scaled=make();scaled.tracks[0].clips[0].source_out_ms=120000;scaled.tracks[0].clips[0].rate=2;
 const scaledFit=h.fitProjectDuration(scaled);
 const overflow=make();overflow.tracks[0].clips[0].source_out_ms=600001;
 const overflowFit=h.fitProjectDuration(overflow);
 const cueOverflow=make();cueOverflow.tracks[1].cues[0].end_ms=600001;
 const cueOverflowFit=h.fitProjectDuration(cueOverflow);
 const moveFit=h.fitCommandDuration(make(),{type:'move',track_id:'video',clip_id:'clip-1',timeline_start_ms:40000});
 const moveOverflow=h.fitCommandDuration(make(),{type:'move',track_id:'video',clip_id:'clip-1',timeline_start_ms:599000});
 const trimFit=h.fitCommandDuration(make(),{type:'trim',track_id:'video',clip_id:'clip-1',source_in_ms:0,source_out_ms:70000});
 const splitFit=h.fitCommandDuration(make(),{type:'split',track_id:'video',clip_id:'clip-1',source_at_ms:10000,new_clip_id:'clip-2'});
 const deleteFit=h.fitCommandDuration(make(),{type:'delete',track_id:'video',clip_id:'clip-1'});
 const invalidMove=h.fitCommandDuration(make(),{type:'move',track_id:'video',clip_id:'clip-1',timeline_start_ms:-5});
 const unknownClip=h.fitCommandDuration(make(),{type:'move',track_id:'video',clip_id:'missing',timeline_start_ms:40000});
 const cueErrors=[h.cueDraftError([{start_ms:0,end_ms:1000}]),h.cueDraftError([{start_ms:1000,end_ms:1000}]),h.cueDraftError([{start_ms:1.5,end_ms:2000}]),h.cueDraftError([{start_ms:-1,end_ms:10}]),h.cueDraftError([])];
 return {within,clipFit,cueFit,scaledFit,overflowFit,cueOverflowFit,moveFit,moveOverflow,trimFit,splitFit,deleteFit,invalidMove,unknownClip,cueErrors};
}
function subtitleScenario(h){
 const CR=String.fromCharCode(13),LF=String.fromCharCode(10),BOM=String.fromCharCode(0xFEFF);
 const srt=BOM+['1','00:00:01,250 --> 00:00:02,500','첫 번째 자막','','2','00:00:03,000 --> 00:00:04,050','Second caption',''].join(CR+LF);
 const vtt=['WEBVTT - sample','','NOTE comment','','intro','01:02.345 --> 01:04.500 align:start position:10%','Hello','line two','','00:00:05.000 --> 00:00:06.000','Last',''].join(LF);
 const errors={};
 const errorCases={empty:'',noteOnly:['WEBVTT','','NOTE only'].join(LF),badStamp:['1','00:00:01 --> 00:00:02','Bad'].join(LF),badRange:['1','00:00:02,000 --> 00:00:01,000','Bad'].join(LF),noText:['1','00:00:00,000 --> 00:00:01,000',''].join(LF)};
 for(const [name,text] of Object.entries(errorCases)){
  try{h.parseSubtitleFile(text);errors[name]='no-error'}catch(e){errors[name]=e.message}
 }
 const parsedSrt=h.parseSubtitleFile(srt),parsedVtt=h.parseSubtitleFile(vtt);
 return {srt:parsedSrt,vtt:parsedVtt,errors,srtExport:h.formatSubtitles(parsedSrt,'srt'),vttExport:h.formatSubtitles(parsedVtt,'vtt')};
}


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
            "if(activeStudioProject!==project)return command?.type==='delete'?result.project:false;activeStudioProject=result.project;rememberStudioSavedCues(activeStudioProject);",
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
            "const jobId=activeStudioProjectJobId,workspaceId=active.workspace_id,project=activeStudioProject,previous=cloneStudioProject(studioLastSavedSnapshot||project),language=$('studio-caption-track').value||'ko',drafts=studioCueRowsDirty()?studioCueDrafts():null,deletedAssetId=",
            "if(drafts&&($('studio-caption-track').value||'ko')===language){const target=activeCaptionTrack(true);if(target)target.cues=drafts.map(draft=>({id:draft.id,start_ms:Number(draft.start_ms),end_ms:Number(draft.end_ms),text:String(draft.text||'').trim()}))}",
            "const requestId=++studioProjectLoadRequestId,workspaceId=active.workspace_id;",
            "if(requestId!==studioProjectLoadRequestId||workspaceId!==active.workspace_id)return;",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, workspace)
    def test_timeline_duration_fit_extends_for_clips_cues_and_commands(self):
        duration = json.loads(self.result)["duration"]
        self.assertEqual(duration["within"], {"duration_ms": 60000, "extend": False, "overflow": False})
        self.assertEqual(duration["clipFit"], {"duration_ms": 90000, "extend": True, "overflow": False})
        self.assertEqual(duration["cueFit"], {"duration_ms": 75000, "extend": True, "overflow": False})
        # A 2x-rate 120s source clip is 60s on the timeline, so the 60s project already fits it.
        self.assertEqual(duration["scaledFit"], {"duration_ms": 60000, "extend": False, "overflow": False})
        self.assertEqual(duration["overflowFit"], {"duration_ms": 60000, "extend": False, "overflow": True})
        self.assertEqual(duration["cueOverflowFit"], {"duration_ms": 60000, "extend": False, "overflow": True})
        self.assertEqual(duration["moveFit"], {"duration_ms": 70000, "extend": True, "overflow": False})
        self.assertEqual(duration["moveOverflow"], {"duration_ms": 60000, "extend": False, "overflow": True})
        self.assertEqual(duration["trimFit"], {"duration_ms": 70000, "extend": True, "overflow": False})
        self.assertEqual(duration["splitFit"], {"duration_ms": 60000, "extend": False, "overflow": False})
        self.assertEqual(duration["deleteFit"], {"duration_ms": 60000, "extend": False, "overflow": False})
        # Invalid command targets are left for the server validator to reject; the editor does not grow the project.
        self.assertEqual(duration["invalidMove"], {"duration_ms": 60000, "extend": False, "overflow": False})
        self.assertEqual(duration["unknownClip"], {"duration_ms": 60000, "extend": False, "overflow": False})
        self.assertEqual(duration["cueErrors"], [None, "invalid_cue_range", "invalid_cue_range", "invalid_cue_range", None])

    def test_duration_fit_agrees_with_hosted_project_validator(self):
        from studio_project import ProjectValidationError, validate_project_document

        duration = json.loads(self.result)["duration"]

        def project(duration_ms, clip_out=90000, cue_end=75000):
            return {
                "schema_version": 1, "project_id": "project-1", "revision": 1,
                "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
                "duration_ms": duration_ms, "language_variants": ["en"],
                "tracks": [
                    {"id": "video", "kind": "video", "order": 0, "clips": [{
                        "id": "clip-1", "asset_id": "asset-1", "source_in_ms": 0, "source_out_ms": clip_out,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "captions", "kind": "caption", "order": 1, "language": "ko", "cues": [
                        {"id": "cue-1", "start_ms": 0, "end_ms": cue_end, "text": "long cue"},
                    ]},
                ],
            }

        with self.assertRaisesRegex(ProjectValidationError, "clip_exceeds_project_duration"):
            validate_project_document(project(60000))
        # A 90s clip needs the fitted duration; the 75s cue still fits under it.
        self.assertEqual(validate_project_document(project(duration["clipFit"]["duration_ms"]))["duration_ms"], 90000)
        with self.assertRaisesRegex(ProjectValidationError, "cue_exceeds_project_duration"):
            validate_project_document(project(60000, clip_out=30000, cue_end=75000))
        self.assertEqual(validate_project_document(project(duration["cueFit"]["duration_ms"], clip_out=30000))["duration_ms"], 75000)
        # The editor refuses to extend past the 10-minute limit instead of sending a document the API rejects.
        with self.assertRaisesRegex(ProjectValidationError, "clip_exceeds_project_duration"):
            validate_project_document(project(600000, clip_out=600001, cue_end=1000))
        with self.assertRaisesRegex(ProjectValidationError, "cue_exceeds_project_duration"):
            validate_project_document(project(600000, clip_out=1000, cue_end=600001))

    def test_subtitle_parser_and_export_helpers_handle_srt_and_vtt(self):
        subtitles = json.loads(self.result)["subtitles"]
        self.assertEqual(subtitles["srt"], [
            {"start_ms": 1250, "end_ms": 2500, "text": "첫 번째 자막"},
            {"start_ms": 3000, "end_ms": 4050, "text": "Second caption"},
        ])
        # Cues are sorted by start time, matching the previous inline importer.
        self.assertEqual(subtitles["vtt"], [
            {"start_ms": 5000, "end_ms": 6000, "text": "Last"},
            {"start_ms": 62345, "end_ms": 64500, "text": "Hello\nline two"},
        ])
        self.assertEqual(subtitles["errors"], {
            "empty": "자막 구간이 없습니다",
            "noteOnly": "자막 구간이 없습니다",
            "badStamp": "타임스탬프 형식 오류",
            "badRange": "자막 구간 오류",
            "noText": "자막 구간 오류",
        })
        self.assertEqual(
            subtitles["srtExport"],
            "1\n00:00:01,250 --> 00:00:02,500\n첫 번째 자막\n\n2\n00:00:03,000 --> 00:00:04,050\nSecond caption",
        )
        self.assertEqual(
            subtitles["vttExport"],
            "WEBVTT\n\n00:00:05.000 --> 00:00:06.000\nLast\n\n00:01:02.345 --> 00:01:04.500\nHello\nline two",
        )

    def test_duration_fit_and_subtitle_helpers_are_wired_into_studio_editor(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for marker in (
            "if(helper?.cueDraftError&&helper.cueDraftError(drafts))",
            "studioMediaText('자막 구간 시간이 올바르지 않습니다. 종료 시간이 시작 시간보다 커야 합니다.')",
            "const fit=helper?.fitProjectDuration?helper.fitProjectDuration(project):{extend:false,overflow:false};",
            "if(fit.extend)project.duration_ms=fit.duration_ms",
            "studioMediaText('타임라인 길이가 최대 10분을 넘습니다. 클립이나 자막 구간을 줄인 뒤 다시 시도하세요.')",
            "const fit=helper?.fitCommandDuration?helper.fitCommandDuration(project,command):{extend:false,overflow:false};",
            "expected_revision:project.revision,project:grown",
            "for(const captionTrack of grown.tracks){if(captionTrack&&captionTrack.kind==='caption'&&studioSavedCues[captionTrack.language])captionTrack.cues=JSON.parse(JSON.stringify(studioSavedCues[captionTrack.language]))}",
            "project.duration_ms=fit.duration_ms;project.revision=grownSave.project.revision;expectedRevision=grownSave.project.revision",
            "expected_revision:expectedRevision,command",
            ",helper=window.NEXUS_STUDIO_CUE_STATE;if(!helper?.parseSubtitleFile)throw Error('자막 구문 분석기를 불러오지 못했습니다.');",
            "const cues=helper.parseSubtitleFile(raw).map(cue=>({id:crypto.randomUUID(),start_ms:cue.start_ms,end_ms:cue.end_ms,text:cue.text}));",
            "window.NEXUS_STUDIO_CUE_STATE.formatSubtitles(cues,'vtt')",
            "window.NEXUS_STUDIO_CUE_STATE.formatSubtitles(cues,'srt')",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, workspace)
        self.assertNotIn("const stampSrt=", workspace)

    def test_stale_upload_and_dubbing_results_are_scoped_to_the_originating_project(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        upload_start = workspace.index("$('studio-media-upload').onclick=")
        upload_end = workspace.index("$('studio-timeline-visual').addEventListener('dragstart'", upload_start)
        upload = workspace[upload_start:upload_end]
        for marker in (
            "originalProject=JSON.parse(JSON.stringify(activeStudioProject)),jobId=activeStudioProjectJobId,workspaceId=active.workspace_id,project=activeStudioProject,stillCurrent=()=>activeStudioProjectJobId===jobId&&active.workspace_id===workspaceId&&activeStudioProject===project",
            "if(!stillCurrent())throw Error(studioMediaText('프로젝트가 변경되어 업로드한 미디어를 적용하지 않았습니다.'));",
            "const stale=!stillCurrent(),staleSave=saveAttempted&&stale;if(!stale){activeStudioProject=originalProject;",
            "if(!staleSave)await cleanupUploaded()",
            "saveAttempted=true;const projectSaved=await saveStudioProject(false);if(projectSaved===null){uploadedAssetId=null;return}if(!projectSaved)throw Error('미디어는 업로드됐지만 프로젝트 저장에 실패했습니다.');",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, upload)
        dub_start = workspace.index("$('studio-dub-generate').onclick=")
        dub_end = workspace.index("$('voice-preview-generate').onclick=", dub_start)
        dub = workspace[dub_start:dub_end]
        for marker in (
            "const jobId=activeStudioProjectJobId,workspaceId=active.workspace_id,project=activeStudioProject,stillCurrent=()=>activeStudioProjectJobId===jobId&&active.workspace_id===workspaceId&&activeStudioProject===project,staleProjectError=()=>new Error(studioMediaText('프로젝트가 변경되어 더빙 결과를 적용하지 않았습니다.'))",
            "if(!stillCurrent())throw staleProjectError();",
            "const stale=!stillCurrent(),staleSave=saveAttempted&&stale;if(!stale){activeStudioProject=originalProject;",
            "if(!staleSave)for(const assetId of assetIds)try{await api('/api/hosted/workspaces/'+encodeURIComponent(workspaceId)+'/jobs/'+encodeURIComponent(jobId)+'/studio-assets/'+encodeURIComponent(assetId)",
            "saveAttempted=true;const projectSaved=await saveStudioProject(false);if(projectSaved===null){assetIds.length=0;return}if(!projectSaved)throw new Error('더빙 트랙 프로젝트 저장에 실패했습니다.');",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, dub)
        self.assertGreaterEqual(dub.count("if(!stillCurrent())throw staleProjectError();"), 5)
        # Captured job/workspace ids are used for every hosted API call inside the dubbing loop.
        self.assertNotIn("encodeURIComponent(active.workspace_id)+'/voice-preview'", dub)
        self.assertNotIn("encodeURIComponent(activeStudioProjectJobId)+'/studio-assets'", dub)

    def test_workspace_switch_confirms_and_resets_studio_editor_state(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn(
            "if(studioCueRowsDirty()&&!window.confirm(studioMediaText('저장되지 않은 자막 수정은 취소됩니다. 계속할까요?'))){$('workspace-choice').value=active.workspace_id;return}active=next;",
            workspace,
        )
        self.assertIn("selectedTrendContext=null;renderStudioTrendContext();resetStudioEditor();", workspace)
        self.assertIn(
            "function resetStudioEditor(){studioProjectLoadRequestId++;studioMediaBinRequestId++;studioMediaPreviewRequestId++;activeStudioProjectJobId=null;activeStudioProject=null;activeStudioProjectEditable=false;studioSavedCues={};$('studio-caption-track').value='ko';syncStudioCaptionLanguageSelect('ko');",
            workspace,
        )
        self.assertIn("$('studio-project-revision').textContent='프로젝트 미선택';", workspace)
        self.assertIn(
            "['studio-cue-add','studio-subtitle-import','studio-subtitle-export','studio-subtitle-export-vtt','studio-project-save','studio-dub-generate','studio-media-file','studio-media-upload','studio-caption-track-add','studio-asr-file','studio-asr-model','studio-asr-generate'].forEach(id=>{const node=$(id);if(node)node.disabled=true});renderStudioMediaTracks();return}",
            workspace,
        )


if __name__ == "__main__":
    unittest.main()
