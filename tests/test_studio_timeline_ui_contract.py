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
        self.assertIn("const canEditStudio=['owner','admin','editor'].includes(active.member_role)", self.ui)
        self.assertIn("activeStudioProjectEditable=stage==='queued'&&canEditStudio", self.ui)
        self.assertIn("stage!=='queued'?", self.ui)
        self.assertIn("현재 워크스페이스 역할은 읽기 전용입니다.", self.ui)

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



    def test_subtitle_import_enforces_file_cue_timestamp_and_project_duration_bounds(self):
        handler_start = self.ui.index("$('studio-subtitle-import').onchange=")
        handler_end = self.ui.index("$('studio-subtitle-export-vtt').onclick=", handler_start)
        handler = self.ui[handler_start:handler_end]
        for marker in (
            "file.size>2*1024*1024",
            "cues.length>=3000",
            "seconds>59||(m[1]&&minutes>59)",
            "end_ms>activeStudioProject.duration_ms",
            "자막 파일은 2MB 이하",
            "자막 구간은 최대 3,000개",
            "타임스탬프 범위 오류",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, handler)

    def test_revision_history_ignores_stale_responses_after_switching_projects(self):
        loader_start = self.ui.index("async function loadStudioRevisionHistory(jobId)")
        loader_end = self.ui.index("async function restoreStudioRevision", loader_start)
        loader = self.ui[loader_start:loader_end]
        self.assertIn("const requestedJobId=jobId", loader)
        self.assertIn("studioProjectUrl(requestedJobId)", loader)
        self.assertEqual(loader.count("if(activeStudioProjectJobId!==requestedJobId)return;"), 2)

    def test_studio_editor_mutations_are_disabled_for_viewer_members(self):
        loader_start = self.ui.index("async function loadStudioProject(")
        loader_end = self.ui.index("async function saveStudioProject(", loader_start)
        loader = self.ui[loader_start:loader_end]
        self.assertIn("const canEditStudio=['owner','admin','editor'].includes(active.member_role)", loader)
        self.assertIn("activeStudioProjectEditable=stage==='queued'&&canEditStudio", loader)
        self.assertNotIn("activeStudioProjectEditable=stage==='queued';", loader)
        self.assertIn("현재 워크스페이스 역할은 읽기 전용입니다.", loader)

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

    def test_workspace_planning_walkthrough_and_account_guidance_are_localized(self):
        locale_file = pathlib.Path("frontend/i18n.js").read_text(encoding="utf-8")
        translations = {
            "글로벌 트렌드 분석": ("Global trend analysis", "グローバルトレンド分析"),
            "실제 관측 데이터로 국가별 트렌드와 성장·콘텐츠 기회를 분석합니다.": ("Analyze country-level trends, growth and content opportunities using observed data.", "実際の観測データを使って、国別トレンドや成長、コンテンツ機会を分析します。"),
            "공개 트렌드 레이더": ("Public trend radar", "公開トレンドレーダー"),
            "승인된 트렌드와 직접 발굴한 아이디어를 제작 후보로 정리하고, 우선순위를 검토해 AI 콘텐츠 제작으로 연결합니다.": ("Organize approved trends and original ideas as production candidates, review their priority, and move them into AI content creation.", "承認済みトレンドと独自に発掘したアイデアを制作候補として整理し、優先順位を確認してAIコンテンツ制作につなげます。"),
            "트렌드 분석에서 선택한 주제는 출처 정보와 함께 저장됩니다. 실제 근거가 없는 기회 점수는 표시하지 않습니다.": ("Topics selected in Trend Analysis are saved with source details. Opportunity scores are shown only when supported by evidence.", "トレンド分析で選択したテーマは出典情報とともに保存されます。根拠のない機会スコアは表示しません。"),
            "기획에서 제작으로": ("From planning to production", "企画から制作へ"),
            "큐에 보관된 주제를 열면 AI 콘텐츠 제작 화면에서 대본과 장면 구성을 시작할 수 있습니다. 트렌드 기반 주제는 필요한 승인 절차를 거칩니다.": ("Open a queued topic to start its script and scene plan in AI Content Studio. Trend-based topics follow the required approval steps.", "キューに保存したテーマを開くと、AIコンテンツ制作画面で台本とシーン構成を開始できます。トレンド由来のテーマには必要な承認手順が適用されます。"),
            "AI 콘텐츠 제작으로 이동": ("Go to AI Content Studio", "AIコンテンツ制作へ"),
            "트렌드 분석으로 이동": ("Go to Trend Analysis", "トレンド分析へ"),
            "자동 생성은 PC의 로컬 NEXUS API(8503)와 Ollama를 사용합니다. 선택한 각 플랫폼에 정확히 하나의 활성 채널과 준비된 어댑터가 필요하며, 생성된 작업은 검수 대기 전 렌더 큐에 등록됩니다.": ("Automatic generation uses the local NEXUS API (8503) and Ollama on this PC. Each selected platform needs exactly one active channel and a ready adapter. Generated jobs enter the render queue before review.", "自動生成には、このPC上のローカルNEXUS API（8503）とOllamaを使用します。選択した各プラットフォームには有効なチャンネルが1つだけ必要で、アダプターの準備も必要です。生成ジョブはレビュー待ちになる前にレンダーキューへ登録されます。"),
            "로컬 AI 번역": ("Local AI translation", "ローカルAI翻訳"),
            "무료 로컬 Ollama가 설정된 경우에만 실행됩니다.": ("Available only when the free local Ollama runtime is configured.", "無料のローカルOllamaが設定されている場合のみ実行できます。"),
            "자막 스타일:": ("Subtitle style:", "字幕スタイル："),
            "Sohee · 한국어 여성": ("Sohee · Korean · Female", "Sohee · 韓国語・女性"),
            "Ryan · English 남성": ("Ryan · English · Male", "Ryan · 英語・男性"),
            "Aiden · English 남성": ("Aiden · English · Male", "Aiden · 英語・男性"),
            "최종 승인된 TikTok 파생본을 검토한 뒤, 건별 명시적 동의로 크리에이터 인박스에 전달합니다. 공개 게시가 아니며 마지막 게시 단계는 TikTok 앱에서 직접 완료해야 합니다.": ("Review the finally approved TikTok variant, then send it to the creator inbox with explicit consent for each item. This is not a public post; complete the final posting step in the TikTok app.", "最終承認済みのTikTok派生版を確認し、各項目について明示的に同意したうえでクリエイター受信箱へ送信します。公開投稿ではありません。最後の投稿操作はTikTokアプリで直接完了してください。"),
            "시청자 지역 분석": ("Audience geography", "視聴者の地域分析"),
            "현재 NEXUS Analytics에는 국가별 시청자 데이터 연결이 완료되지 않았습니다. 실제 데이터 연결 후 이 영역에 표시합니다.": ("Country-level audience data is not yet connected to NEXUS Analytics. This area will show the data when a real connection is available.", "現在、NEXUS Analyticsでは国別視聴者データの接続が完了していません。実データの接続後、この領域に表示されます。"),
            "YouTube Analytics 연결 상태를 확인하고 있습니다.": ("Checking the YouTube Analytics connection status.", "YouTube Analyticsの接続状態を確認しています。"),
            "워크스페이스 멤버 UUID를 지정하고 국가·플랫폼·채널·카테고리 범위를 제한합니다. 국가·카테고리는 트렌드 승인에도 적용되며 플랫폼·채널은 제작·최종 검수에 적용됩니다. 빈 범위는 해당 차원의 전체 범위를 뜻합니다.": ("Specify a workspace member UUID and restrict country, platform, channel and category scope. Country and category also apply to trend approvals; platform and channel apply to production and final review. An empty scope means all values for that dimension.", "ワークスペースメンバーのUUIDを指定し、国・プラットフォーム・チャンネル・カテゴリの範囲を制限します。国とカテゴリはトレンド承認にも適用され、プラットフォームとチャンネルは制作・最終レビューに適用されます。範囲が空の場合、その項目のすべてが対象です。"),
            "기능 따라하기": ("Interactive walkthrough", "操作ガイド"),
            "실제 NEXUS 화면을 이동하며 트렌드 선택부터 제작·승인·게시까지 단계별로 익힙니다. 실제 작업을 실행하거나 게시하지 않는 안내 모드입니다.": ("Learn each step by navigating the actual NEXUS screens, from trend selection through production, approval and publishing. This guide mode does not execute work or publish content.", "実際のNEXUS画面を移動しながら、トレンド選択から制作・承認・投稿までを段階的に学びます。実際の処理や投稿は行わないガイドモードです。"),
            "처음부터 끝까지, 화면을 보며 익혀보세요.": ("Learn the complete workflow by following the screens from start to finish.", "最初から最後まで、画面を見ながら操作を学びましょう。"),
            "각 단계에서 해당 메뉴와 실제 기능 위치를 강조하고, 다음 화면으로 애니메이션 이동합니다. 따라하기 중에는 저장·승인·게시 작업이 자동 실행되지 않습니다.": ("Each step highlights the relevant menu and feature, then moves to the next screen. Saving, approval and publishing are never triggered automatically during the walkthrough.", "各ステップで該当メニューと機能の位置を強調し、アニメーションで次の画面へ移動します。ガイド中に保存・承認・投稿が自動実行されることはありません。"),
            "전체 제작 과정": ("Complete production workflow", "制作ワークフロー全体"),
            "세계 트렌드 탐색부터 콘텐츠 제작, 검토, 게시 준비와 성과 확인까지 전체 흐름을 체험합니다.": ("Explore the full flow from global trend discovery to content creation, review, publishing preparation and performance analysis.", "世界のトレンド探索からコンテンツ制作、レビュー、投稿準備、実績確認までの流れを体験できます。"),
            "트렌드 선택과 기획": ("Trend selection and planning", "トレンド選択と企画"),
            "국가별 트렌드를 찾고 제작 주제로 연결한 뒤 AI Content Studio에서 기획을 시작합니다.": ("Find country-level trends, turn one into a production topic, and begin planning in AI Content Studio.", "国別トレンドを見つけて制作テーマにつなぎ、AI Content Studioで企画を開始します。"),
            "검토와 게시 준비": ("Review and publishing preparation", "レビューと投稿準備"),
            "사람의 승인 절차와 게시 전 확인, 실제 성과 분석 화면을 살펴봅니다.": ("Review the human approval process, pre-publishing checks and real performance analytics.", "人による承認手順、投稿前の確認、実際のパフォーマンス分析画面を確認します。"),
            "안내 전용 모드": ("Guidance only", "ガイド専用モード"),
            "탐색 메뉴 위치": ("Navigation placement", "ナビゲーションの配置"),
            "좌측 고정 메뉴": ("Fixed left sidebar", "左側固定サイドバー"),
            "상단 가로 메뉴": ("Top navigation bar", "上部ナビゲーション"),
            "컴팩트 아이콘 레일": ("Compact icon rail", "コンパクトアイコンレール"),
            "우측 고정 메뉴": ("Fixed right sidebar", "右側固定サイドバー"),
            "이 설정은 탐색 메뉴 위치만 바꿉니다. 대시보드 시안과 색상·데이터는 바뀌지 않습니다.": ("This setting changes navigation placement only. Dashboard presentation, colors and data remain unchanged.", "この設定で変わるのはナビゲーションの配置だけです。ダッシュボード表示、配色、データは変わりません。"),
            "강조 색상 프리셋": ("Accent color preset", "アクセントカラーのプリセット"),
            "강조 색상 직접 선택": ("Choose an accent color", "アクセントカラーを選択"),
            "보안 서명 URL · 제한 시간 동안 재생 가능": ("Secure signed URL · available for a limited time", "セキュア署名付きURL · 再生可能時間に制限があります"),
            "실패 변형 재시도": ("Retry failed variant", "失敗したバリエーションを再試行"),
            "멤버 목록 조회 실패": ("Failed to load the member list", "メンバー一覧の取得に失敗しました"),
            "변경할 예약 시간을 입력하세요.": ("Enter the new scheduled time.", "変更後の予約時刻を入力してください。"),
        }
        for source, (english, japanese) in translations.items():
            with self.subTest(source=source):
                self.assertIn(f'"{source}": "{english}"', locale_file)
                self.assertIn(f'"{source}": "{japanese}"', locale_file)

    def test_remaining_static_workspace_empty_and_review_states_are_localized(self):
        locale_file = pathlib.Path("frontend/i18n.js").read_text(encoding="utf-8")
        translations = {
            "REV 0 · 기록 0": ("REV 0 · 0 revisions", "REV 0 · 履歴 0"),
            "7단계": ("7 steps", "7ステップ"),
            "약 5분": ("About 5 min", "約5分"),
            "3단계": ("3 steps", "3ステップ"),
            "약 2분": ("About 2 min", "約2分"),
            "4단계": ("4 steps", "4ステップ"),
            "약 3분": ("About 3 min", "約3分"),
            "— 화면 이동과 기능 위치 안내만 수행합니다. 콘텐츠 생성, 승인, 계정 변경, 예약 저장, 외부 게시 등 실제 작업은 사용자가 해당 화면에서 직접 실행해야 합니다.": ("— This guide only navigates screens and highlights features. Users must perform all real actions themselves, including content generation, approvals, account changes, scheduling and external publishing.", "— このガイドは画面移動と機能の場所を案内するだけです。コンテンツ生成、承認、アカウント変更、予約保存、外部投稿などの実操作は、ユーザー自身が各画面で行ってください。"),
            "반려된 작업은 승인 상태를 되돌리지 않습니다. 수정본은 별도 작업으로 생성되어 렌더·QA를 다시 통과해야 합니다.": ("Rejecting a job does not reverse its approval state. Revisions are created as a separate job and must pass rendering and QA again.", "却下しても承認状態は巻き戻りません。修正版は別ジョブとして作成され、レンダリングとQAを再度通過する必要があります。"),
            "아직 기록된 작업 이벤트가 없습니다.": ("No job events have been recorded yet.", "ジョブイベントはまだ記録されていません。"),
            "플랫폼별 파생본이 없습니다.": ("No platform variants are available.", "プラットフォーム別の派生版はありません。"),
            "계획 계산 실패": ("Failed to calculate the plan", "計画の計算に失敗しました"),
            "미리보기 실패:": ("Preview failed:", "プレビューに失敗しました："),
            "비공개 파일을 열 수 없습니다.": ("Unable to open the private file.", "非公開ファイルを開けません。"),
            "제목 없는 제작 요청": ("Untitled production request", "タイトルのない制作リクエスト"),
            "제목 미작성": ("Title not provided", "タイトル未入力"),
            "상태 미정": ("Status unavailable", "状態不明"),
            "요청자 본인 승인 금지": ("Requesters cannot approve their own requests", "申請者本人は承認できません"),
            "활성 채널 중복": ("Duplicate active channels", "有効なチャンネルが重複しています"),
            "스냅샷 저장 실패": ("Snapshot save failed", "スナップショットの保存に失敗しました"),
            "스냅샷 저장됨": ("Snapshot saved", "スナップショットを保存しました"),
            "정책 API 연결 실패": ("Policy API connection failed", "ポリシーAPIへの接続に失敗しました"),
            "작업 ID": ("Job ID", "ジョブID"),
            "출처 미상": ("Source unavailable", "出典不明"),
            "사유 없음": ("No reason provided", "理由なし"),
            "최종 검수": ("Final review", "最終レビュー"),
            "트렌드 1차 승인": ("Initial trend approval", "トレンド一次承認"),
            "제작 시작 승인": ("Production start approval", "制作開始承認"),
        }
        for source, (english, japanese) in translations.items():
            with self.subTest(source=source):
                self.assertIn(f'"{source}": "{english}"', locale_file)
                self.assertIn(f'"{source}": "{japanese}"', locale_file)

if __name__ == "__main__":
    unittest.main()
