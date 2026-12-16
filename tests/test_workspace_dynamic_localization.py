"""Dynamic composed workspace copy is localized in EN/JA through the shipped i18n runtime."""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import js_probe


ROOT = Path(__file__).resolve().parents[1]

# source text built by workspace.html -> (EN must contain, JA must contain)
COMPOSED_STATUS = {
    "스캔: not_scanned · 완료 기록 없음 · 수집 0건 · 성장률은 비교 가능한 이력이 있을 때만 표시": (
        "Scan: not scanned · completed No records · 0 collected",
        "スキャン: 未スキャン · 完了 記録なし · 収集 0件",
    ),
    "실제 저장 신호를 표시 중입니다. 수집 워커 비활성.": (
        "Showing saved live signals. Collection worker inactive.",
        "保存された実シグナルを表示しています。",
    ),
    "실제 저장 신호를 표시 중입니다. 수집 워커 활성 설정(프로세스 상태 미확인).": (
        "Collection worker enabled in settings (process status unverified).",
        "収集ワーカーは設定で有効（プロセス状態は未確認）。",
    ),
    "실제 트렌드 신호가 없습니다. 수집 워커 비활성.": (
        "No live trend signals. Collection worker inactive.",
        "実際のトレンドシグナルはありません。",
    ),
    "아직 저장된 트렌드 스캔이 없습니다. 수집 워커 비활성. 샘플 데이터는 실제 수집 데이터와 구분됩니다.": (
        "No saved trend scan yet. Collection worker inactive. Sample data is kept separate from real collection data.",
        "保存されたトレンドスキャンはまだありません。",
    ),
    "보충 success": ("Fallback completed", "補完 完了"),
    "데이터 동기화 완료 · 오후 4:10:02": (
        "Data synchronization complete · 오후 4:10:02",
        "データ同期完了 · 오후 4:10:02",
    ),
    "기본 데이터는 갱신됐고 실패한 보조 영역은 마지막 정상 데이터를 유지했습니다. 트렌드 조회 실패: 요청 실패 (500) · 마지막 전체 정상 동기화 오후 4:09:00": (
        "Core data was refreshed; failed secondary sections keep their last known-good data. Could not load trends: Request failed (500)",
        "基本データは更新され、失敗した補助領域は最後の正常データを保持しています。",
    ),
    "핵심 워크스페이스 데이터를 갱신하지 못했습니다: 요청 실패 (502). 마지막 정상 동기화 오후 4:09:00 데이터가 유지됩니다.": (
        "Could not refresh core workspace data: Request failed (502). Last successful sync 오후 4:09:00. Data is retained.",
        "コアワークスペースデータを更新できませんでした: リクエストに失敗しました (502)。",
    ),
    "핵심 워크스페이스 데이터를 갱신하지 못했습니다: 요청 실패 (502). 아직 정상 동기화 기록이 없습니다.": (
        "No successful sync has been recorded yet.",
        "正常な同期記録はまだありません。",
    ),
    "계정 및 채널 상태 동기화 완료 · 오후 4:10:02": (
        "Account and channel status synchronized · 오후 4:10:02",
        "アカウントとチャンネルの状態同期完了",
    ),
    "일부 계정 정보만 불러왔습니다. 계정 및 채널 정보를 불러오는 중…": (
        "Only part of the account data was loaded.",
        "一部のアカウント情報のみ読み込みました。",
    ),
    "브라우저 임시 저장은 유지했습니다. 서버 저장은 실패했습니다: 요청 실패 (413)": (
        "Your local browser copy was kept. Server save failed: Request failed (413)",
        "ブラウザの一時保存は保持しました。サーバー保存に失敗しました",
    ),
}

COMPOSED_STUDIO_STATUS = {
    "타임라인 편집 저장 · REV 7": ("Timeline edit saved · REV 7", "タイムライン編集を保存 · REV 7"),
    "REV 7 저장 완료": ("REV 7 saved", "REV 7 保存完了"),
    "음성 생성 및 저장 중 · 2 / 5": ("Generating and saving speech · 2 / 5", "音声を生成・保存中 · 2 / 5"),
    "KO 더빙 5개 구간을 오디오 트랙에 저장했습니다.": (
        "Korean dubbing: 5 segments saved to the audio track.",
        "韓国語の吹き替え: 5区間をオーディオトラックに保存しました。",
    ),
    "JA 더빙 3개 구간을 오디오 트랙에 저장했습니다.": (
        "Japanese dubbing: 3 segments saved to the audio track.",
        "日本語の吹き替え: 3区間をオーディオトラックに保存しました。",
    ),
    "5개 자막 구간 생성 · 정렬 모델 타임코드 · 프로젝트 저장 완료": (
        "5 subtitle cues created · alignment-model timecodes · project saved",
        "字幕区間を5件生成 · 整列モデルのタイムコード · プロジェクト保存完了",
    ),
    "5개 자막 구간 생성 · 음성 구간 타임코드 · 프로젝트 저장 완료": (
        "5 subtitle cues created · audio-segment timecodes · project saved",
        "字幕区間を5件生成 · 音声区間のタイムコード · プロジェクト保存完了",
    ),
    "12개 구간 가져옴 · 저장을 눌러 반영": (
        "12 segments imported · press Save to apply",
        "12区間を取り込みました · 保存を押して反映",
    ),
    "음성 샘플 생성 완료 · 실제 렌더 전 미리듣기 · 재생 버튼을 눌러 들으세요.": (
        "Voice sample ready · preview before final render · press play to listen.",
        "音声サンプルの生成完了 · 本番レンダリング前の試聴 · 再生ボタンで聞いてください。",
    ),
}

COMPOSED_ERROR_PREFIXES = {
    "Analytics 새로고침 실패: 요청 실패 (500) · 기존에 확인된 분석 데이터는 유지됩니다.": (
        "Analytics refresh failed: Request failed (500) · previously verified analytics data is retained.",
        "Analytics の更新に失敗しました: リクエストに失敗しました (500)",
    ),
    "Analytics 조회 실패: 요청 실패 (500)": (
        "Could not load Analytics: Request failed (500)",
        "Analytics を読み込めませんでした",
    ),
    "Global Intelligence Radar 조회 실패: 요청 실패 (500)": (
        "Global Intelligence Radar query failed: Request failed (500)",
        "Global Intelligence Radar の照会に失敗しました",
    ),
    "기간별 트렌드 조회 실패: 요청 실패 (500)": (
        "Could not load trends by period: Request failed (500)",
        "期間別トレンドを読み込めませんでした",
    ),
    "생산 계획 계산 실패: 요청 오류": (
        "Could not calculate the production plan: Request error",
        "生産計画を計算できませんでした",
    ),
    "자동 배치 생성 실패: 요청 실패 (500)": (
        "Could not create the automated batch: Request failed (500)",
        "自動バッチを作成できませんでした",
    ),
    "승인 정책 저장 실패: 요청 실패 (403)": (
        "Could not save the approval policy: Request failed (403)",
        "承認ポリシーを保存できませんでした",
    ),
    "위임 권한 부여 실패: 요청 실패 (403)": (
        "Could not grant delegation: Request failed (403)",
        "委任権限を付与できませんでした",
    ),
    "예약 목록 조회 실패: 요청 실패 (500)": (
        "Could not load scheduled jobs: Request failed (500)",
        "予約一覧を読み込めませんでした",
    ),
    "주제 큐 조회 실패: 요청 실패 (500)": (
        "Could not load the topic queue: Request failed (500)",
        "トピックキューを読み込めませんでした",
    ),
    "트렌드 승인 목록 조회 실패: 요청 실패 (500)": (
        "Could not load trend approvals: Request failed (500)",
        "トレンド承認一覧を読み込めませんでした",
    ),
    "트렌드 조회 실패: 요청 실패 (500)": (
        "Could not load trends: Request failed (500)",
        "トレンドを読み込めませんでした",
    ),
    "트렌드 승인 요청 실패: 요청 실패 (409)": (
        "Failed to request trend approval: Request failed (409)",
        "トレンド承認の申請に失敗しました",
    ),
    "프로젝트 조회 실패: 요청 실패 (404)": (
        "Could not load the project: Request failed (404)",
        "プロジェクトを読み込めませんでした",
    ),
    "타임라인 편집 실패: 요청 실패 (409)": (
        "Could not save the timeline edit: Request failed (409)",
        "タイムライン編集を保存できませんでした",
    ),
    "저장 실패: 요청 실패 (500)": ("Save failed: Request failed (500)", "保存に失敗しました"),
    "더빙 생성 실패: 저장 오류": ("Could not generate dubbing: Save error", "吹き替えを生成できませんでした"),
    "음성 샘플 생성 실패: 요청 실패 (500)": (
        "Could not generate the voice sample: Request failed (500)",
        "音声サンプルを生成できませんでした",
    ),
    "클립은 삭제됐지만 미디어 정리는 실패했습니다: 요청 실패 (500)": (
        "Clip deleted, but media cleanup failed: Request failed (500)",
        "クリップは削除されましたが、メディア整理に失敗しました",
    ),
    "로컬 ASR 오류: 127.0.0.1:8765의 WhisperX 서비스를 실행해 주세요.": (
        "Local ASR error: Start the WhisperX service at 127.0.0.1:8765.",
        "ローカル ASR エラー:",
    ),
    "가져오기 실패: 타임스탬프 형식 오류": (
        "Import failed: Invalid timestamp format.",
        "取り込みに失敗しました",
    ),
    "로컬 에이전트 요청 실패 (503)": (
        "Local agent request failed (503)",
        "ローカルエージェントのリクエストに失敗しました (503)",
    ),
    "요청 실패 (500)": ("Request failed (500)", "リクエストに失敗しました (500)"),
}


GLOBAL_INTELLIGENCE_MARKET_COPY = {
    "3회 관측": ("3 observations", "3件の観測"),
    "1,204회 관측": ("1,204 observations", "1,204件の観測"),
    "KR — US · 문서화된 연관 관계 · 2개 근거": ("KR — US · documented relationship · 2 evidence items", "文書化された関連"),
    "시장별 관측 시간 분석": ("Observation timing by market", "市場別の観測時間分析"),
    "최초 시각 미확인": ("First observed time unverified", "初回観測時刻は未確認"),
    "관측 횟수 미제공": ("Observation count unavailable", "観測回数は未提供"),
    "NAVER 검색 관심도 조회에 실패했습니다.": ("Could not load NAVER search interest.", "NAVER 検索の関心度を取得できませんでした。"),
    "비교할 최신 관측 트렌드가 없어 조회할 수 없습니다.": ("no recent observed trend to compare", "比較できる最新の観測トレンドがないため照会できません。"),
}

# Composed one-line meta nodes joined with " · " (dashboard, review, market lists, schedules, approvals).
COMPOSED_META_LINES = {
    "review_pending · 최종 승인 대기": (
        "review_pending · Awaiting final approval",
        "review_pending · 最終承認待ち",
    ),
    "review_pending · 최종 승인 대기 · 요청자 본인 승인 금지": (
        "review_pending · Awaiting final approval · Requesters cannot approve their own requests",
        "review_pending · 最終承認待ち · 申請者本人は承認できません",
    ),
    "상태 미정 · 최종 승인 대기": (
        "Status undetermined · Awaiting final approval",
        "状態未定 · 最終承認待ち",
    ),
    "미국 · Google Trends · 출처 내 순위 3 · 출처 내 상대순위 82/100": (
        "United States · Google Trends · Source rank 3 · Relative rank within source 82/100",
        "米国 · Google Trends · ソース内順位 3 · ソース内相対順位 82/100",
    ),
    "US · technology · Google Trends · 출처 내 순위 3 · 원천 점수 87 · 동일 출처 성장 12% · 출처 정상": (
        "US · technology · Google Trends · Source rank 3 · Source score 87 · Same-source growth 12% · Source healthy",
        "US · technology · Google Trends · ソース内順位 3 · 元スコア 87 · 同一ソース成長 12% · ソース正常",
    ),
    "US · technology · Google Trends · 출처 내 순위 3 · 성장률 데이터 없음 · 출처 상태 미확인": (
        "US · technology · Google Trends · Source rank 3 · No growth-rate data · Source status unknown",
        "US · technology · Google Trends · ソース内順位 3 · 成長率データなし · 情報源の状態不明",
    ),
    "US · technology · Google Trends · 출처 내 순위 3 · 출처 수집 실패 · 이전 수집 데이터(출처 갱신 실패)": (
        "US · technology · Google Trends · Source rank 3 · Source collection failed · Previous collection data (source refresh failed)",
        "US · technology · Google Trends · ソース内順位 3 · ソース収集失敗 · 以前の収集データ（ソース更新失敗）",
    ),
    "GLOBAL · technology · Google Trends · 원천 점수 87 · 출처 순위 3 · 2026-12-16T07:00:00Z": (
        "GLOBAL · technology · Google Trends · Source score 87 · Source rank 3 · 2026-12-16T07:00:00Z",
        "GLOBAL · technology · Google Trends · 元スコア 87 · ソース順位 3 · 2026-12-16T07:00:00Z",
    ),
    "연결됨 3개": ("3 connected", "接続済み 3件"),
    "YouTube · 연결 계정 0개": ("YouTube · 0 connected accounts", "YouTube · 接続アカウント 0件"),
    "2026. 12. 16. 오후 4:10:02 · 예약 실행 대기 · 워커 비활성": (
        "2026. 12. 16. 오후 4:10:02 · Scheduled execution queued · Worker inactive",
        "2026. 12. 16. 오후 4:10:02 · 予約実行待ち · ワーカー停止中",
    ),
    "2026. 12. 16. 오후 4:10:02 · 예약 실행 중": (
        "2026. 12. 16. 오후 4:10:02 · Scheduled execution running",
        "2026. 12. 16. 오후 4:10:02 · 予約実行中",
    ),
    "2026. 12. 16. 오후 4:10:02 · 예약 완료": (
        "2026. 12. 16. 오후 4:10:02 · Scheduled execution complete",
        "2026. 12. 16. 오후 4:10:02 · 予約完了",
    ),
    "2026. 12. 16. 오후 4:10:02 · 예약 실행 실패": (
        "2026. 12. 16. 오후 4:10:02 · Scheduled execution failed",
        "2026. 12. 16. 오후 4:10:02 · 予約実行失敗",
    ),
    "2026. 12. 16. 오후 4:10:02 · 취소됨": (
        "2026. 12. 16. 오후 4:10:02 · Canceled",
        "2026. 12. 16. 오후 4:10:02 · キャンセル済み",
    ),
    "connected · 스냅샷 저장 실패": (
        "connected · Snapshot save failed",
        "connected · スナップショット保存失敗",
    ),
    "connected · 스냅샷 저장됨": (
        "connected · Snapshot saved",
        "connected · スナップショット保存済み",
    ),
    "youtube · 활성": ("youtube · Active", "youtube · 有効"),
    "youtube · 비활성": ("youtube · Inactive", "youtube · 無効"),
    "youtube · 활성 채널 중복": (
        "youtube · Duplicate active channel",
        "youtube · 有効チャンネルの重複",
    ),
    "google · 계정": ("google · Account", "google · アカウント"),
    "YouTube · 채널": ("YouTube · Channel", "YouTube · チャンネル"),
    "미국 · 일본 · 2개 시장 · 3개 출처": (
        "United States · Japan · 2 markets · 3 sources",
        "米国 · 日本 · 2市場 · 3ソース",
    ),
    "3 · 2개국": ("3 · 2 markets", "3 · 2か国"),
    "US · 2개 출처 · 성장 비교 1건": (
        "US · 2 sources · growth comparison 1",
        "US · 2ソース · 成長比較 1件",
    ),
    "관측 신호 · 3개 출처": ("Observed signals · 3 sources", "観測シグナル · 3ソース"),
    "비교 성장 신호 · 2개": (
        "Comparison growth signals · 2",
        "比較成長シグナル · 2件",
    ),
    "관측 3": ("Observed 3", "観測 3"),
    "저장 + 실시간 공개 피드 · success · 보충 success · 2026. 12. 16. 오후 4:10:02": (
        "Saved + live public feed · completed · Fallback completed · 2026. 12. 16. 오후 4:10:02",
        "保存済み + リアルタイム公開フィード · 完了 · 補完 完了 · 2026. 12. 16. 오후 4:10:02",
    ),
    "승인 · 최종 검수": ("Approved · Final review", "承認 · 最終確認"),
    "반려 · 트렌드 1차 승인": ("Rejected · Initial trend approval", "却下 · トレンド一次承認"),
    "승인 · 제작 시작 승인": ("Approved · Production start approval", "承認 · 制作開始の承認"),
    "범위 {} · 만료 2026. 12. 16. 오후 4:10:02 · 사유 없음": (
        "Scope {} · expires 2026. 12. 16. 오후 4:10:02 · No reason provided",
        "範囲 {} · 期限 2026. 12. 16. 오후 4:10:02 · 理由なし",
    ),
    "상태 · delivered · 2026. 12. 16. 오후 4:10:02 · timeout": (
        "Status · delivered · 2026. 12. 16. 오후 4:10:02 · timeout",
        "状態 · delivered · 2026. 12. 16. 오후 4:10:02 · timeout",
    ),
    "TikTok · 기본 언어 · 승인 콘텐츠": (
        "TikTok · Default language · Approved content",
        "TikTok · 既定の言語 · 承認済みコンテンツ",
    ),
    "3개 대기": ("3 queued", "3件待機"),
    "2개 승인 대기": ("2 awaiting approval", "2件承認待ち"),
    "5개 게시 완료": ("5 published", "5件公開完了"),
    "QA 통과 2 / 실패 0": ("QA passed 2 / failed 0", "QA 合格 2 / 失敗 0"),
    "시도 1": ("Attempt 1", "試行 1"),
    "진행 50%": ("Progress 50%", "進行状況 50%"),
    "· 2026. 12. 16. 오후 4:10:02 · 영상 생성 · review_pending · 시도 1 · 진행 50% · QA 통과 2 / 실패 0": (
        "· 2026. 12. 16. 오후 4:10:02 · Generating video · review_pending · Attempt 1 · Progress 50% · QA passed 2 / failed 0",
        "· 2026. 12. 16. 오후 4:10:02 · 動画生成中 · review_pending · 試行 1 · 進行状況 50% · QA 合格 2 / 失敗 0",
    ),
}


GLOBAL_INTELLIGENCE_GAP_PROVIDER_IDENTITY_COPY = {
    "썸트렌드 (Sometrend)": ("Sometrend", "サムトレンド (Sometrend)"),
    "KR → US · 최초 관측 차이 12시간 · 출처 관측 시각 기준 (기술적 순서, 인과관계 아님)": (
        "KR → US · earliest observation gap 12 hours · Based on source-observed time (technical sequence, not causation)",
        "KR → US · 初回観測の差 12時間 · 情報源の観測時刻基準（技術的な順序であり、因果関係ではありません）",
    ),
    "US → JP · 최초 관측 차이 3.5시간 · NEXUS 저장 시각 기준 (기술적 순서, 인과관계 아님)": (
        "US → JP · earliest observation gap 3.5 hours · Based on NEXUS record time (technical sequence, not causation)",
        "US → JP · 初回観測の差 3.5時間 · NEXUSの記録時刻基準（技術的な順序であり、因果関係ではありません）",
    ),
    "KR → US · 최초 관측 차이 1.2천시간 · NEXUS 저장 시각 기준 (기술적 순서, 인과관계 아님)": (
        "KR → US · earliest observation gap 1200 hours · Based on NEXUS record time (technical sequence, not causation)",
        "KR → US · 初回観測の差 1200時間 · NEXUSの記録時刻基準（技術的な順序であり、因果関係ではありません）",
    ),
    "검증 방식: 공통 고유명사 · 동일 엔티티 식별이며 전파 인과관계가 아닙니다": (
        "Verification: Shared proper noun · entity identity only; not propagation causality",
        "検証方法: 共通の固有名詞 · エンティティの同一性のみを示し、伝播の因果関係ではありません",
    ),
    "검증 방식: curated_alias_registry · 동일 엔티티 식별이며 전파 인과관계가 아닙니다": (
        "Verification: Curated alias registry · entity identity only; not propagation causality",
        "検証方法: キュレーション済み別名レジストリ · エンティティの同一性のみを示し、伝播の因果関係ではありません",
    ),
    "검증 방식: human_verified · 동일 엔티티 식별이며 전파 인과관계가 아닙니다": (
        "Verification: Human verified · entity identity only; not propagation causality",
        "検証方法: 人による検証済み · エンティティの同一性のみを示し、伝播の因果関係ではありません",
    ),
    "검증 방식: provider_entity_id · 동일 엔티티 식별이며 전파 인과관계가 아닙니다": (
        "Verification: Provider entity ID · entity identity only; not propagation causality",
        "検証方法: プロバイダーのエンティティID · エンティティの同一性のみを示し、伝播の因果関係ではありません",
    ),
    "· 동일 엔티티 식별이며 전파 인과관계가 아닙니다": (
        "· identifies the same entity; it does not establish propagation causality",
        "· 同一エンティティの識別であり、拡散の因果関係を示すものではありません",
    ),
}


def parse_locale_dictionaries(content):
    dictionary_line = next(
        line for line in content.splitlines() if line.strip().startswith("const dictionaries=")
    )
    dictionaries = json.loads(dictionary_line.strip().split("=", 1)[1].rstrip(";"))
    assignment_pattern = re.compile(
        r'dictionaries\.(en|ja)\[("(?:\\.|[^"\\])*")\]\s*=\s*("(?:\\.|[^"\\])*")\s*;'
    )
    for match in assignment_pattern.finditer(content):
        dictionaries[match.group(1)][json.loads(match.group(2))] = json.loads(match.group(3))
    return dictionaries


class WorkspaceDynamicLocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.i18n_source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        cls.dictionaries = parse_locale_dictionaries(cls.i18n_source)
        cls.cases = {**COMPOSED_STATUS, **COMPOSED_STUDIO_STATUS, **COMPOSED_ERROR_PREFIXES}
        cls.english = js_probe.translate_all(list(cls.cases), "en")
        cls.japanese = js_probe.translate_all(list(cls.cases), "ja")
        cls.korean = js_probe.translate_all(list(cls.cases), "ko")

    def setUp(self):
        if self.english is None:
            self.skipTest("no Node runtime available for the i18n runtime probe")

    def test_composed_status_and_error_copy_renders_in_english_and_japanese(self):
        for text, english, japanese in zip(self.cases, self.english, self.japanese):
            with self.subTest(source=text):
                self.assertIn(self.cases[text][0], english)
                self.assertIn(self.cases[text][1], japanese)

    def test_korean_locale_keeps_source_text_unchanged(self):
        self.assertEqual(self.korean, list(self.cases))

    def test_composed_copy_sources_exist_in_workspace_source(self):
        for fragment in (
            "'스캔: '+(scan.status||'정보 없음')",
            "'실제 저장 신호를 표시 중입니다. '",
            "'아직 저장된 트렌드 스캔이 없습니다. '",
            "'데이터 동기화 완료 · '+freshness",
            "tr('타임라인 편집 저장')+' · REV '+activeStudioProject.revision",
            "'음성 생성 및 저장 중 · '",
            "'개 자막 구간 생성 · '",
            "'개 구간 가져옴 · 저장을 눌러 반영'",
            "'트렌드 승인 요청 실패: '+error.message",
            "'기간별 트렌드 조회 실패: '+error.message",
            "'로컬 ASR 오류: '",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, self.workspace)

    def test_global_intelligence_market_copy_renders_in_english_and_japanese(self):
        if self.english is None:
            self.skipTest("no Node runtime available for the i18n runtime probe")
        cases = GLOBAL_INTELLIGENCE_MARKET_COPY
        english = js_probe.translate_all(list(cases), "en")
        japanese = js_probe.translate_all(list(cases), "ja")
        self.assertIsNotNone(english)
        for text, english_text, japanese_text in zip(cases, english, japanese):
            with self.subTest(source=text):
                self.assertIn(cases[text][0], english_text)
                self.assertIn(cases[text][1], japanese_text)

    def test_composed_meta_lines_render_in_english_and_japanese(self):
        if self.english is None:
            self.skipTest("no Node runtime available for the i18n runtime probe")
        cases = COMPOSED_META_LINES
        english = js_probe.translate_all(list(cases), "en")
        japanese = js_probe.translate_all(list(cases), "ja")
        korean = js_probe.translate_all(list(cases), "ko")
        self.assertEqual(korean, list(cases))
        for text, english_text, japanese_text in zip(cases, english, japanese):
            with self.subTest(source=text):
                self.assertIn(cases[text][0], english_text)
                self.assertIn(cases[text][1], japanese_text)

    def test_composed_meta_sources_exist_in_workspace_source(self):
        for fragment in (
            "' · 최종 승인 대기'+(approvalPreventSelf&&j.created_by===verify.user.user_id?' · 요청자 본인 승인 금지':'')",
            "'출처 내 순위 '+(t.source_rank||t.rank_no||'—')",
            "' · 출처 내 상대순위 '",
            "'연결됨 '+Number(p.connected_account_count||0)+'개'",
            "' · 연결 계정 '+Number(p.connected_account_count||0)+'개'",
            "'예약 '+executionLabel+(execution==='pending'?' · 워커 비활성':'')",
            "' · 스냅샷 저장 실패'",
            "' · 스냅샷 저장됨'",
            "' · 연결 계정 '",
            "' · 원천 점수 '",
            "' · 동일 출처 성장 '",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, self.workspace)

    def test_fixed_status_words_are_localized(self):
        for source, english, japanese in (
            ("정보 없음", "Unknown", "情報なし"),
            ("수집 워커 활성 설정(프로세스 상태 미확인)", "Collection worker enabled in settings (process status unverified)", "収集ワーカーは設定で有効"),
            ("계획 계산 실패", "Plan calculation failed", "計画の計算に失敗"),
            ("자막 트랙을 준비할 수 없습니다.", "Could not prepare the subtitle track.", "字幕トラックを準備できません。"),
        ):
            with self.subTest(source=source):
                self.assertEqual(self.dictionaries["en"].get(source), english)
                self.assertIn(japanese, self.dictionaries["ja"].get(source, ""))

    def test_studio_subtitle_guard_copy_is_localized(self):
        for source, english, japanese in (
            ("더빙 생성을 취소했습니다. 저장되지 않은 자막 수정은 유지됩니다.",
             "Dubbing generation canceled. Your unsaved subtitle edits are kept.",
             "吹き替えの生成をキャンセルしました。保存されていない字幕の編集は保持されています。"),
            ("감지된 언어의 기존 자막 구간을 자동 생성 결과로 교체할까요?",
             "Replace the existing subtitle segments for the detected language with the generated result?",
             "検出された言語の既存の字幕セグメントを自動生成結果に置き換えますか？"),
            ("자동 자막 적용을 취소했습니다. 기존 자막은 유지됩니다.",
             "Automatic subtitle application canceled. Existing subtitles are kept.",
             "自動字幕の適用をキャンセルしました。既存の字幕は保持されます。"),
            ("현재 언어의 자막 구간을 가져온 자막으로 교체할까요? 기존 구간과 저장되지 않은 수정은 사라집니다.",
             "Replace the current language's subtitle segments with the imported subtitles? Existing segments and unsaved edits will be lost.",
             "現在の言語の字幕区間を読み込んだ字幕に置き換えますか？既存の区間と保存されていない編集は失われます。"),
            ("자막 가져오기를 취소했습니다. 기존 자막은 유지됩니다.",
             "Subtitle import canceled. Existing subtitles are kept.",
             "字幕の読み込みをキャンセルしました。既存の字幕は保持されます。"),
            ("프로젝트가 변경되어 자막을 가져오지 않았습니다.",
             "The project changed, so the subtitles were not imported.",
             "プロジェクトが変更されたため、字幕を読み込みませんでした。"),
        ):
            with self.subTest(source=source):
                self.assertEqual(self.dictionaries["en"].get(source), english)
                self.assertEqual(self.dictionaries["ja"].get(source), japanese)

    def test_subtitle_import_error_prefix_is_composed_in_english_and_japanese(self):
        if self.english is None:
            self.skipTest("no Node runtime available for the i18n runtime probe")
        text = "가져오기 실패: 프로젝트가 변경되어 자막을 가져오지 않았습니다."
        english = js_probe.translate_all([text], "en")[0]
        japanese = js_probe.translate_all([text], "ja")[0]
        self.assertEqual(english, "Import failed: The project changed, so the subtitles were not imported.")
        self.assertIn("字幕を読み込みませんでした", japanese)
    def test_studio_timeline_fit_and_stale_project_copy_is_localized(self):
        for source, english, japanese in (
            ("프로젝트가 변경되어 업로드한 미디어를 적용하지 않았습니다.",
             "The project changed, so the uploaded media was not applied.",
             "プロジェクトが変更されたため、アップロードしたメディアを適用しませんでした。"),
            ("프로젝트가 변경되어 더빙 결과를 적용하지 않았습니다.",
             "The project changed, so the dubbing result was not applied.",
             "プロジェクトが変更されたため、吹き替え結果を適用しませんでした。"),
            ("타임라인 길이가 최대 10분을 넘습니다. 클립이나 자막 구간을 줄인 뒤 다시 시도하세요.",
             "The timeline is longer than the 10-minute limit. Shorten clips or subtitle cues and try again.",
             "タイムラインの長さが最大10分を超えています。クリップまたは字幕区間を短くしてから再試行してください。"),
            ("자막 구간 시간이 올바르지 않습니다. 종료 시간이 시작 시간보다 커야 합니다.",
             "Invalid subtitle timing. The end time must be greater than the start time.",
             "字幕区間の時間が正しくありません。終了時間は開始時間より後にしてください。"),
            ("프로젝트 저장 응답을 확인할 수 없습니다.",
             "Could not confirm the project save response.",
             "プロジェクト保存の応答を確認できませんでした。"),
            ("자막 구문 분석기를 불러오지 못했습니다.",
             "Could not load the subtitle parser.",
             "字幕パーサーを読み込めませんでした。"),
        ):
            with self.subTest(source=source):
                self.assertEqual(self.dictionaries["en"].get(source), english)
                self.assertEqual(self.dictionaries["ja"].get(source), japanese)
        if self.english is None:
            self.skipTest("no Node runtime available for the i18n runtime probe")
        text = "가져오기 실패: 자막 구문 분석기를 불러오지 못했습니다."
        english = js_probe.translate_all([text], "en")[0]
        japanese = js_probe.translate_all([text], "ja")[0]
        self.assertEqual(english, "Import failed: Could not load the subtitle parser.")
        self.assertIn("字幕パーサーを読み込めませんでした", japanese)
    def test_global_intelligence_gap_provider_and_identity_copy_renders_in_english_and_japanese(self):
        if self.english is None:
            self.skipTest("no Node runtime available for the i18n runtime probe")
        cases = GLOBAL_INTELLIGENCE_GAP_PROVIDER_IDENTITY_COPY
        english = js_probe.translate_all(list(cases), "en")
        japanese = js_probe.translate_all(list(cases), "ja")
        korean = js_probe.translate_all(list(cases), "ko")
        self.assertEqual(korean, list(cases))
        for text, english_text, japanese_text in zip(cases, english, japanese):
            with self.subTest(source=text):
                self.assertEqual(english_text, cases[text][0])
                self.assertEqual(japanese_text, cases[text][1])

    def test_global_intelligence_gap_provider_and_identity_sources_use_localized_keys(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        for fragment in (
            'tr("썸트렌드 (Sometrend)")',
            "최초 관측 차이 ${number(gap.elapsed_hours)}시간",
            '(기술적 순서, 인과관계 아님)',
            '검증 방식: ${esc(item.match_method)} · 동일 엔티티 식별이며 전파 인과관계가 아닙니다',
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, source)

    def test_global_intelligence_tr_keys_exist_in_english_and_japanese_dictionaries(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        keys = {
            json.loads('"' + match.group(1) + '"')
            for match in re.finditer(r'\btr\("((?:\\.|[^"\\])*)"\)', source)
        }
        self.assertIn("썸트렌드 (Sometrend)", keys)
        for key in sorted(keys):
            with self.subTest(key=key):
                self.assertIn(key, self.dictionaries["en"])
                self.assertIn(key, self.dictionaries["ja"])


if __name__ == "__main__":
    unittest.main()
