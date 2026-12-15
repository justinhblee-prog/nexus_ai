import json
from pathlib import Path
import unittest


class StudioTimelineUiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = Path("workspace.html").read_text(encoding="utf-8")

    def test_studio_editor_markup_is_present(self):
        for marker in (
            'id="view-studio"',
            'id="studio-timeline-panel"',
            'id="studio-timeline-visual"',
            'id="studio-media-upload"',
            'id="studio-cue-rows"',
            'id="studio-dub-generate"',
            'id="studio-asr-generate"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)

    def test_timeline_clips_support_keyboard_focus_and_positioning(self):
        self.assertIn('role="button" tabindex="', self.workspace)
        self.assertIn('aria-disabled="\'+(activeStudioProjectEditable?\'false\':\'true\')+\'"', self.workspace)
        self.assertIn('aria-keyshortcuts="ArrowLeft ArrowRight Shift+ArrowLeft Shift+ArrowRight Home End"', self.workspace)
        self.assertIn('aria-label="', self.workspace)
        self.assertIn("addEventListener('keydown',e=>{const clip=e.target.closest('[data-timeline-clip]')", self.workspace)
        self.assertIn("['ArrowLeft','ArrowRight','Home','End'].includes(e.key)", self.workspace)
        self.assertIn("timeline_start_ms:Math.round(next)", self.workspace)
        self.assertIn(".then(saved=>{if(!saved)return;const moved=$('studio-timeline-visual').querySelector", self.workspace)
        self.assertIn("moved?.focus()", self.workspace)
        self.assertIn("data-clip-duration-ms=\"'+Math.max(0,item.end-item.start)+'\"", self.workspace)
        self.assertIn("clipDuration=Math.max(0,Number(clip.dataset.clipDurationMs)||0)", self.workspace)
        self.assertIn("maxStart=Math.max(0,duration-clipDuration),start=Math.min(maxStart,Math.round(ratio*duration))", self.workspace)
        self.assertIn(".studio-track-clip:focus-visible{outline:3px solid #a5e7ff", self.workspace)

    def test_jobs_expose_studio_editor_entry(self):
        self.assertIn("data-studio-project=", self.workspace)
        self.assertIn("data-studio-stage=", self.workspace)
        self.assertIn("stage==='queued'&&['owner','admin','editor'].includes(active.member_role)", self.workspace)
        self.assertIn("loadStudioProject(b.dataset.studioProject,b.dataset.studioStage)", self.workspace)

    def test_new_project_load_stops_when_initial_persistence_fails(self):
        self.assertIn("const initialized=await saveStudioProject(true)", self.workspace)
        self.assertIn("if(initialized!==true)", self.workspace)
        self.assertIn("새 프로젝트를 저장하지 못했습니다. 다시 시도해 주세요.", self.workspace)
    def test_subtitle_import_rejects_malformed_blocks_instead_of_silently_dropping_them(self):
        self.assertIn("if(i<0){const header=lines[0]?.trim()||''", self.workspace)
        self.assertIn("throw Error('자막 블록 형식 오류')", self.workspace)
        self.assertIn("/^(?:WEBVTT|NOTE|STYLE|REGION)(?:\\s|$)/", self.workspace)

    def test_switching_caption_languages_preserves_unsaved_visible_cue_edits(self):
        self.assertIn("function syncStudioCueRowsToTrack(language=studioRenderedCaptionLanguage)", self.workspace)
        self.assertIn("studioRenderedCaptionLanguage=$('studio-caption-track').value||'ko'", self.workspace)
        self.assertIn("$('studio-caption-track').onchange=()=>{if(activeStudioProject&&studioProjectWriteCount===0){syncStudioCueRowsToTrack();", self.workspace)
        self.assertIn("if(!initial)syncStudioCueRowsToTrack();const track=activeCaptionTrack(true)", self.workspace)

    def test_history_restore_detects_unsaved_project_model_changes(self):
        self.assertIn("JSON.stringify(activeStudioProject)!==JSON.stringify(studioLastSavedSnapshot)", self.workspace)
        self.assertIn("저장되지 않은 프로젝트 수정은 취소됩니다", self.workspace)
        self.assertIn("Unsaved project edits will be discarded", self.workspace)
        self.assertIn("保存されていないプロジェクトの変更は破棄されます", self.workspace)

    def test_studio_project_writes_lock_editor_until_revision_response(self):
        self.assertIn("function beginStudioProjectWrite()", self.workspace)
        self.assertIn("panel.inert=true", self.workspace)
        self.assertIn("panel.setAttribute('aria-busy','true')", self.workspace)
        self.assertIn("finally{endStudioProjectWrite()}", self.workspace)
        self.assertIn("studioProjectWriteCount>0", self.workspace)
        self.assertIn("const payload=cloneStudioProject(project)", self.workspace)
        self.assertIn("beginStudioProjectWrite();try{const result=await api('/api/hosted/workspaces/'", self.workspace)
        self.assertIn("if(!activeStudioProjectEditable||!activeStudioProject||studioProjectWriteCount>0)return", self.workspace)
        self.assertIn("if(activeStudioProject&&studioProjectWriteCount===0)", self.workspace)
        self.assertIn("if(!id||!activeStudioProjectEditable||!activeStudioProject||studioProjectWriteCount>0)return", self.workspace)

    def test_asr_result_language_uses_its_own_caption_track(self):
        self.assertIn("syncStudioCueRowsToTrack();const targetJobId=activeStudioProjectJobId", self.workspace)
        self.assertIn("sourceLanguage=track.language", self.workspace)
        self.assertIn("let resultTrack=activeStudioProject.tracks.find(item=>item.kind==='caption'&&item.language===result.language)", self.workspace)
        self.assertIn("if(resultTrack!==track&&resultTrack.cues.length&&!window.confirm", self.workspace)
        self.assertIn("resultTrack.cues=(result.cues||[]).map(cue=>", self.workspace)
        self.assertIn("sourceLanguage,result.language", self.workspace)

    def test_project_and_timeline_use_hosted_api(self):
        for marker in (
            "/studio-project",
            "/commands",
            "expected_revision",
            "async function loadStudioProject",
            "async function saveStudioProject",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)

    def test_media_uses_private_hosted_asset_api_only(self):
        for marker in (
            "/studio-assets",
            "/signed-url",
            "method:'DELETE'",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)
        self.assertNotIn("sb.storage.from('nexus-shorts')", self.workspace)
        self.assertNotIn('sb.storage.from("nexus-shorts")', self.workspace)

    def test_large_studio_media_and_dubbing_use_signed_resumable_storage_uploads(self):
        for marker in (
            "tus-js-client@4/dist/tus.min.js",
            "async function uploadStudioAssetDirect(file,workspaceId,jobId,onProgress)",
            "studio-assets/upload-ticket",
            "studio-assets/'+encodeURIComponent(ticket.asset_id)+'/complete",
            "'x-signature':ticket.token",
            "chunkSize:6*1024*1024",
            "retryDelays:[0,1000,3000,5000,10000]",
            "uploadStudioAssetDirect(dubFile,workspaceId,jobId",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)
        self.assertNotIn("'/studio-assets',{method:'POST',body:form}", self.workspace)

    def test_explicit_oauth_return_view_is_not_overridden(self):
        self.assertIn("const hasExplicitView=Boolean(requestedView&&validViews.has(requestedView))", self.workspace)
        self.assertIn("if(!hasExplicitView)go('studio')", self.workspace)

    def test_timeline_undo_redo_restore_versioned_server_snapshots(self):
        for marker in (
            'id="studio-undo"',
            'id="studio-redo"',
            "studioUndoStack",
            "studioRedoStack",
            "async function restoreStudioHistory(direction)",
            "expected_revision:current.revision",
            "recordStudioCommit(previous,result.project)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)

    def test_switching_projects_clears_previous_undo_redo_history(self):
        self.assertIn("activeStudioProject=null;resetStudioHistory(null);renderStudioCues()", self.workspace)

    def test_deleted_assets_are_pruned_from_undo_and_redo_snapshots(self):
        self.assertIn("function pruneStudioHistoryForDeletedAsset(assetId)", self.workspace)
        self.assertIn("studioUndoStack=studioUndoStack.filter(snapshot=>!containsAsset(snapshot))", self.workspace)
        self.assertIn("pruneStudioHistoryForDeletedAsset(assetId)", self.workspace)

    def test_undo_warns_before_discarding_unsaved_subtitle_edits(self):
        self.assertIn("function studioHasUnsavedCueEdits()", self.workspace)
        self.assertIn("저장되지 않은 프로젝트 수정은 취소됩니다.", self.workspace)

    def test_timeline_history_controls_have_ko_en_ja_copy(self):
        i18n = Path("frontend/i18n.js").read_text(encoding="utf-8")
        for marker in (
            '"실행 취소":"Undo"',
            '"다시 실행":"Redo"',
            '"실행 취소":"元に戻す"',
            '"다시 실행":"やり直す"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, i18n)

    def test_history_restore_ignores_stale_responses_after_project_switch(self):
        self.assertIn("studioHistoryRequestId=0", self.workspace)
        self.assertIn("studioHistoryRequestId++;studioHistoryBusy=false", self.workspace)
        self.assertIn("activeStudioProjectJobId!==targetJobId", self.workspace)
        self.assertIn("||studioHistoryBusy||studioProjectWriteCount>0)return", self.workspace)

    def test_remaining_studio_and_governance_copy_has_ko_en_ja_entries(self):
        i18n = Path("frontend/i18n.js").read_text(encoding="utf-8")
        for marker in (
            '"Studio에서 제작":"Create in Studio"',
            '"주 메뉴":"Main menu"',
            '"Studio에서 제작":"Studioで制作"',
            '"주 메뉴":"メインメニュー"',
            '"동의하고 Creator Inbox로 전달":"Agree and send to Creator Inbox"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, i18n)

    def test_storyboard_and_script_placeholders_have_ko_en_ja_copy(self):
        i18n = Path("frontend/i18n.js").read_text(encoding="utf-8")
        self.assertIn('"장면 1 · 오프닝 / 화면 아이디어', i18n)
        self.assertIn('"Hook\\nAn attention-grabbing line in the first 2 seconds', i18n)
        self.assertIn('"Hook\\n最初の2秒で注意を引く一文', i18n)

    def test_media_preview_alt_and_keyframe_accessibility_copy_has_ko_en_ja(self):
        i18n = Path("frontend/i18n.js").read_text(encoding="utf-8")
        for korean in (
            "자동",
            "비공개 미디어 미리보기",
            "프로젝트 이미지 미리보기",
            "키프레임 속성",
            "클립 시작 기준 키프레임 시간(ms)",
            "키프레임 값",
        ):
            with self.subTest(korean=korean):
                self.assertIn(f'dictionaries.en["{korean}"]', i18n)
                self.assertIn(f'dictionaries.ja["{korean}"]', i18n)
        self.assertIn("const attributes=['title','placeholder','aria-label','alt']", i18n)

    def test_audio_timeline_waveform_uses_real_private_asset_audio(self):
        for marker in (
            "async function loadStudioAudioWaveform(assetId,jobId,workspaceId)",
            "decodeAudioData(bytes)",
            "getChannelData(0)",
            "async function hydrateStudioAudioWaveforms(root,jobId,workspaceId=active.workspace_id)",
            "studio-audio-waveform",
            "signed-url",
            "activeStudioProjectJobId!==jobId",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)

    def test_local_tts_and_asr_remain_loopback_only(self):
        self.assertIn("127.0.0.1:8766/synthesize", self.workspace)
        self.assertIn("127.0.0.1:8765/transcribe", self.workspace)


    def test_media_bin_and_preview_ignore_stale_project_responses(self):
        for marker in (
            "studioMediaBinRequestId=0",
            "studioMediaPreviewRequestId=0",
            "requestId!==studioMediaBinRequestId",
            "requestId!==studioMediaPreviewRequestId",
            "activeStudioProjectJobId!==jobId",
            "active.workspace_id!==workspaceId",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)

    def test_media_upload_and_insert_remain_scoped_to_original_project(self):
        for marker in (
            "const sameProject=()=>activeStudioProjectJobId===jobId&&active.workspace_id===workspaceId&&activeStudioProject===project",
            "encodeURIComponent(workspaceId)+'/jobs/'+encodeURIComponent(jobId)+'/studio-assets'",
            "studioBinAssetDuration(assetId,kind,workspaceId,jobId)",
            "if(!sameProject())return",
            "await cleanupUploaded()",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)

    def test_stale_project_save_response_cannot_replace_selected_project(self):
        self.assertIn("const jobId=activeStudioProjectJobId,workspaceId=active.workspace_id,project=activeStudioProject", self.workspace)
        self.assertIn("if(activeStudioProjectJobId!==jobId||active.workspace_id!==workspaceId||activeStudioProject!==project)return null", self.workspace)



    def test_stale_upload_save_result_does_not_delete_a_possibly_referenced_asset(self):
        self.assertIn("return null;activeStudioProject=result.project", self.workspace)
        self.assertIn("if(projectSaved===null){uploadedAssetId=null;return}", self.workspace)



    def test_timeline_preview_and_waveform_requests_are_workspace_scoped(self):
        self.assertIn("activeStudioProject!==project)return;const url=signed.url", self.workspace)
        self.assertIn("async function loadStudioAudioWaveform(assetId,jobId,workspaceId)", self.workspace)
        self.assertIn("workspaceId+':'+jobId+':'+assetId", self.workspace)
        self.assertIn("active.workspace_id!==workspaceId)continue", self.workspace)



    def test_timeline_commands_ignore_responses_from_previous_projects(self):
        self.assertIn("const jobId=activeStudioProjectJobId,workspaceId=active.workspace_id,project=activeStudioProject", self.workspace)
        self.assertIn("if(activeStudioProjectJobId!==jobId||active.workspace_id!==workspaceId)return command?.type==='delete'?result.project:false;if(activeStudioProject!==project)return command?.type==='delete'?result.project:false;activeStudioProject=result.project", self.workspace)

    def test_dubbing_generation_is_scoped_to_original_project_and_assets(self):
        for marker in (
            "sameProject=()=>activeStudioProjectJobId===jobId&&active.workspace_id===workspaceId&&activeStudioProject===project",
            "encodeURIComponent(workspaceId)+'/jobs/'+encodeURIComponent(jobId)+'/studio-assets'",
            "if(!sameProject())throw new Error('작업이 변경되어 더빙 결과를 적용하지 않았습니다.')",
            "if(projectSaved===null){assetIds.length=0;return}",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)



    def test_project_load_and_subtitle_import_ignore_stale_responses(self):
        for marker in (
            "studioProjectLoadRequestId=0",
            "const requestId=++studioProjectLoadRequestId,workspaceId=active.workspace_id",
            "requestId!==studioProjectLoadRequestId||activeStudioProjectJobId!==id||active.workspace_id!==workspaceId",
            "const targetJobId=activeStudioProjectJobId,targetWorkspaceId=active.workspace_id,targetProject=activeStudioProject",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.workspace)



    def test_local_asr_result_and_error_are_scoped_to_originating_workspace(self):
        self.assertIn("targetWorkspaceId=active.workspace_id,targetProject=activeStudioProject", self.workspace)
        self.assertIn("active.workspace_id!==targetWorkspaceId||activeStudioProject!==targetProject", self.workspace)
        self.assertIn("active.workspace_id===targetWorkspaceId&&activeStudioProject===targetProject)$('studio-project-status').textContent='로컬 ASR 오류:", self.workspace)



    def test_primary_navigation_labels_have_ko_en_ja_translations(self):
        i18n = Path("frontend/i18n.js").read_text(encoding="utf-8")
        labels = {
            "글로벌 인텔리전스": ("Global Intelligence", "グローバルインテリジェンス"),
            "국가·트렌드 탐색": ("Country & Trend Discovery", "国・トレンド探索"),
            "검토 및 승인 센터": ("Review & Approval Center", "レビュー・承認センター"),
            "성과 및 수익 분석": ("Performance & Revenue Analytics", "パフォーマンス・収益分析"),
        }
        for korean, (english, japanese) in labels.items():
            with self.subTest(label=korean):
                self.assertTrue(f'"{korean}":"{english}"' in i18n or f'dictionaries.en["{korean}"]="{english}"' in i18n)
                self.assertTrue(f'"{korean}":"{japanese}"' in i18n or f'dictionaries.ja["{korean}"]="{japanese}"' in i18n)
                self.assertIn(korean, self.workspace)


    def test_remaining_visible_workspace_status_copy_has_ko_en_ja_translations(self):
        i18n = Path("frontend/i18n.js").read_text(encoding="utf-8")
        labels = {
            "미디어가 없습니다.": ("No media available.", "メディアはありません。"),
            "편집할 프로젝트가 없습니다.": ("No project is available to edit.", "編集できるプロジェクトがありません。"),
            "성과 데이터 연결 대기": ("Waiting for analytics data connection", "分析データの接続待ち"),
            "조회수 · 28일": ("Views · 28 days", "視聴回数 · 28日"),
            "시청 시간 · 분": ("Watch time · minutes", "総再生時間 · 分"),
            "참여율": ("Engagement rate", "エンゲージメント率"),
            "먼저 채널을 연결하세요": ("Connect a channel first", "先にチャンネルを接続してください"),
            "승인된 비공개 작업 선택": ("Select an approved private job", "承認済みの非公開ジョブを選択"),
            "트렌드 승인 요청을 불러오는 중입니다.": ("Loading trend approval requests…", "トレンド承認リクエストを読み込み中です…"),
            "제작 시작 승인 요청을 불러오는 중입니다.": ("Loading production-start approval requests…", "制作開始承認リクエストを読み込み中です…"),
            "승인 이력을 불러오는 중입니다.": ("Loading approval history…", "承認履歴を読み込み中です…"),
            "위임 내역을 불러오는 중입니다.": ("Loading delegation history…", "委任履歴を読み込み中です…"),
            "로컬 NEXUS API(8503)에 연결할 수 없습니다. 로컬 서버와 Ollama 실행 상태를 확인하세요.": ("Cannot connect to the local NEXUS API (8503). Check that the local server and Ollama are running.", "ローカルNEXUS API（8503）に接続できません。ローカルサーバーとOllamaの起動状態を確認してください。"),
            "선택한 트렌드와 국가·출처·원천 지표를 Studio 제작 브리프에 연결했습니다.": ("The selected trend, country, source, and original metrics are linked to the Studio production brief.", "選択したトレンド、国、ソース、元の指標をStudio制作ブリーフに紐付けました。"),
        }
        for korean, (english, japanese) in labels.items():
            with self.subTest(label=korean):
                self.assertTrue(f'"{korean}":{json.dumps(english, ensure_ascii=False)}' in i18n or f'dictionaries.en["{korean}"]={json.dumps(english, ensure_ascii=False)}' in i18n)
                self.assertTrue(f'"{korean}":{json.dumps(japanese, ensure_ascii=False)}' in i18n or f'dictionaries.ja["{korean}"]={json.dumps(japanese, ensure_ascii=False)}' in i18n)
                self.assertIn(korean, self.workspace)


    def test_voice_preview_response_is_scoped_to_originating_workspace_and_latest_request(self):
        self.assertIn("let studioVoicePreviewRequestId=0", self.workspace)
        self.assertIn("requestId=++studioVoicePreviewRequestId,workspaceId=active.workspace_id", self.workspace)
        self.assertIn("encodeURIComponent(workspaceId)+'/voice-preview'", self.workspace)
        self.assertIn("requestId!==studioVoicePreviewRequestId||active.workspace_id!==workspaceId", self.workspace)
        self.assertIn("requestId===studioVoicePreviewRequestId&&active.workspace_id===workspaceId", self.workspace)
        self.assertIn("if(requestId===studioVoicePreviewRequestId){button.disabled=false", self.workspace)


    def test_timeline_edit_status_uses_locale_dictionary_with_dynamic_revision_and_error(self):
        self.assertIn(
            "$('studio-project-status').textContent=tr('타임라인 편집 저장')+' · REV '+activeStudioProject.revision",
            self.workspace,
        )
        self.assertIn(
            "$('studio-project-status').textContent=tr('타임라인 편집 실패:')+error.message",
            self.workspace,
        )
        i18n = Path("frontend/i18n.js").read_text(encoding="utf-8")
        for marker in (
            'dictionaries.en["타임라인 편집 저장"]="Timeline edit saved"',
            'dictionaries.ja["타임라인 편집 저장"]="タイムライン編集を保存しました"',
            '"타임라인 편집 실패:":"Failed to save timeline edit:"',
            '"타임라인 편집 실패:":"タイムライン編集の保存に失敗しました："',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, i18n)


    def test_tiktok_creator_inbox_is_hidden_and_not_loaded_in_youtube_only_release(self):
        self.assertIn('id="tiktok-inbox-panel" hidden', self.workspace)
        self.assertNotIn("void loadTikTokInboxVariants();", self.workspace)
        self.assertIn("TikTok is intentionally dormant: the current product surface is YouTube-only.", self.workspace)
        self.assertIn('id="connect-tiktok" hidden', self.workspace)

    def test_visible_account_channels_and_platform_variants_are_youtube_only(self):
        self.assertIn("const youtubeChannels=(c.items||[]).filter(channel=>channel.platform==='youtube')", self.workspace)
        self.assertIn("rawPlatforms===null?null:rawPlatforms.filter(item=>item.id==='youtube')", self.workspace)
        self.assertIn("rawConnections===null?null:rawConnections.filter(item=>item.provider==='youtube')", self.workspace)
        self.assertIn("rawChannels===null?null:rawChannels.filter(item=>item.platform==='youtube')", self.workspace)
        self.assertIn("filter(item=>item.platform_id==='youtube')", self.workspace)
        self.assertIn("provider!=='youtube'", self.workspace)
        self.assertNotIn("youtube,tiktok", self.workspace)


if __name__ == "__main__":
    unittest.main()
