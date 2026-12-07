import pathlib
import unittest


class StudioTimelineUiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = pathlib.Path("workspace.html").read_text(encoding="utf-8")

    def test_timeline_exposes_bounded_clip_fade_controls(self):
        self.assertIn("data-clip-transition-in", self.ui)
        self.assertIn("data-clip-transition-out", self.ui)
        self.assertIn('max="2000"', self.ui)
        self.assertIn("type:'transition'", self.ui)

    def test_studio_script_translation_uses_local_ollama_and_requires_review(self):
        self.assertIn("studio-script-translate-locale", self.ui)
        self.assertIn("api('/api/local/studio/translate'", self.ui)
        self.assertIn("저장 전 결과를 검수해 주세요", self.ui)

    def test_audio_timeline_exposes_optional_local_waveform_preview(self):
        self.assertIn("data-clip-waveform", self.ui)
        self.assertIn("http://127.0.0.1:8765/waveform", self.ui)
        self.assertIn("nexusStudioWaveforms", self.ui)
        self.assertIn("readBoundedStudioAsset", self.ui)
        self.assertIn("Audio waveform", self.ui)

    def test_timeline_exposes_bounded_visual_keyframe_controls(self):
        self.assertIn("data-clip-zoom-start", self.ui)
        self.assertIn("data-clip-zoom-end", self.ui)
        self.assertIn("type:'keyframes'", self.ui)
        self.assertIn('max="150"', self.ui)

    def test_versioned_project_and_multi_track_controls_are_present(self):
        for marker in (
            'id="studio-timeline-visual"',
            'id="studio-caption-track"',
            'id="studio-caption-track-add"',
            'id="studio-media-file"',
            'id="studio-media-upload"',
            'id="studio-media-preview"',
            'id="studio-cue-rows"',
            'id="studio-project-save"',
            "data-timeline-clip",
            "data-clip-split",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.ui)

    def test_private_media_upload_uses_workspace_path_and_owned_asset_metadata(self):
        self.assertIn("sb.storage.from('nexus-shorts').upload(key,file", self.ui)
        self.assertIn("active.workspace_id+'/'+activeStudioProjectJobId+'/'+uploadId", self.ui)
        self.assertIn("sb.from('shorts_assets').insert({workspace_id:", self.ui)
        self.assertIn("checksum_sha256:checksum", self.ui)
        self.assertNotIn("insert({asset_id:assetId,workspace_id:", self.ui)

    def test_project_reads_and_revision_saves_use_hosted_api(self):
        self.assertIn("'/studio-project'", self.ui)
        self.assertIn("'/commands'", self.ui)
        self.assertIn("expected_revision:activeStudioProject.revision", self.ui)
        self.assertIn("expected_revision:initial?0:activeStudioProject.revision", self.ui)
        self.assertIn("activeStudioProjectEditable=stage===", self.ui)

    def test_srt_vtt_import_export_and_three_languages_are_available(self):
        self.assertIn('accept=".srt,.vtt"', self.ui)
        self.assertIn("nexus-subtitles.srt", self.ui)
        self.assertIn("nexus-subtitles.vtt", self.ui)
        self.assertIn('id="studio-asr-generate"', self.ui)
        self.assertIn("http://127.0.0.1:8765/transcribe", self.ui)
        for locale in ('value="ko-KR"', 'value="en-US"', 'value="ja-JP"'):
            self.assertIn(locale, self.ui)
        self.assertIn("ja-JP-NanamiNeural", self.ui)
        self.assertIn("en-US-JennyNeural", self.ui)


    def test_multilingual_dubbing_tracks_are_saved_and_render_locale_selected(self):
        self.assertIn('id="studio-dub-language"', self.ui)
        self.assertIn('id="studio-dub-voice"', self.ui)
        self.assertIn('id="studio-dub-script"', self.ui)
        self.assertIn("voice-preview',{method:'POST'", self.ui)
        self.assertIn("activeStudioProject.render_language=language", self.ui)
        self.assertIn("dubCaptionTrack.cues.push(...dubCueSegments.map", self.ui)
        self.assertIn("cursor+duration>600000", self.ui)
        self.assertIn("needsAudioTrack", self.ui)
        self.assertIn("tracks.length+Number(needsAudioTrack)+Number(needsCaptionTrack)>12", self.ui)
        self.assertIn("mediaClipCount+segments.length>128||uniqueAssetCount+segments.length>32", self.ui)
        self.assertIn("audio · '+track.language", self.ui)
        self.assertIn("track.kind==='audio'&&track.language?'audio · '+track.language:track.kind", self.ui)
        self.assertIn("selected_audio_locale", pathlib.Path("video_maker.py").read_text(encoding="utf-8"))

    def test_local_asr_save_reports_persistence_result_to_caller(self):
        self.assertIn("REV '+activeStudioProject.revision+' 저장 완료';return true", self.ui)
        self.assertIn("저장 실패: '+error.message;return false", self.ui)

    def test_timeline_rerenders_after_clip_and_caption_saves(self):
        self.assertIn("activeStudioProject=result.project;const nextFingerprint=studioFingerprint(activeStudioProject)", self.ui)
        self.assertIn("renderStudioTimelineVisual();renderStudioMediaTracks();renderStudioCues()", self.ui)
        self.assertIn("labels=Array.from({length:5},(_,i)=>Math.round(duration*i/4))", self.ui)


    def test_local_qwen_tts_is_optional_and_reuses_existing_private_asset_timeline_flow(self):
        self.assertIn('id="studio-dub-engine"', self.ui)
        self.assertIn('value="qwen-local"', self.ui)
        self.assertIn('id="studio-dub-qwen-voice"', self.ui)
        self.assertIn("http://127.0.0.1:8766/synthesize", self.ui)
        self.assertIn("speaker:voiceProfile", self.ui)
        self.assertIn("contentType.includes('wav')?'.wav':'.mp3'", self.ui)
        self.assertIn("sb.storage.from('nexus-shorts').upload(key,blob,{contentType,upsert:false})", self.ui)
        self.assertIn("sb.from('shorts_assets').insert", self.ui)
        self.assertIn("voice-preview',{method:'POST'", self.ui)
        self.assertIn("syncStudioDubEngine()", self.ui)
        self.assertIn("studio-dub-qwen-voice-wrap[hidden]{display:none!important}", self.ui)

    def test_local_qwen_tts_controls_have_english_and_japanese_labels(self):
        locale_file = pathlib.Path("frontend/i18n.js").read_text(encoding="utf-8")
        self.assertIn('"음성 생성 엔진":"Speech engine"', locale_file)
        self.assertIn('"음성 생성 엔진":"音声生成エンジン"', locale_file)
        self.assertIn('"로컬 Qwen3-TTS · 내 PC":"Local Qwen3-TTS · this PC"', locale_file)
        self.assertIn('"로컬 Qwen3-TTS · 내 PC":"ローカルQwen3-TTS · このPC"', locale_file)


    def test_revision_history_ignores_stale_responses_after_switching_projects(self):
        loader_start = self.ui.index("async function loadStudioRevisionHistory(jobId)")
        loader_end = self.ui.index("async function restoreStudioRevision", loader_start)
        loader = self.ui[loader_start:loader_end]
        self.assertIn("const requestedJobId=jobId", loader)
        self.assertIn("studioProjectUrl(requestedJobId)", loader)
        self.assertEqual(loader.count("if(activeStudioProjectJobId!==requestedJobId)return;"), 2)

    def test_revision_undo_redo_controls_use_append_only_workspace_restore_api(self):
        for marker in (
            'id="studio-project-undo"',
            'id="studio-project-redo"',
            'id="studio-project-history"',
            'id="studio-project-history-select"',
            'id="studio-project-history-restore"',
            "nexusStudioRevisionHistory",
            "renderStudioRevisionOptions",
            "rememberStudioRevision",
            "studioUndoStack=[previousContentRevision]",
            "studioUndoStack",
            "studioRedoStack",
            "loadStudioRevisionHistory",
            "restoreStudioRevision",
            "'/restore'",
            "'/revisions?limit=100'",
            "expected_revision:activeStudioProject.revision",
            "studioContentRevision=Number(activeStudioProject.revision)",
            "studioUndoStack.pop()",
            "studioRedoStack.pop()",
            "studioHistoryBusy",
            "activeStudioProjectJobId!==targetJobId",
            "revision:1,profile:",
            "document.addEventListener('nexus:localechange',()=>{renderStudioRevisionOptions();updateStudioHistoryControls()})",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.ui)
        self.assertIn('"실행 취소":"Undo"', pathlib.Path("frontend/i18n.js").read_text(encoding="utf-8"))
        self.assertIn('"실행 취소":"元に戻す"', pathlib.Path("frontend/i18n.js").read_text(encoding="utf-8"))
        locale_file = pathlib.Path("frontend/i18n.js").read_text(encoding="utf-8")
        self.assertIn('"버전 복원":"Restore version"', locale_file)
        self.assertIn('"버전 복원":"バージョンを復元"', locale_file)
        self.assertIn("!activeStudioProjectEditable||studioHistoryBusy||studioUndoStack.length===0", self.ui)
        self.assertIn("!activeStudioProjectEditable||studioHistoryBusy||studioRedoStack.length===0", self.ui)

if __name__ == "__main__":
    unittest.main()
