"""Locale coverage for remaining workspace empty, status, metric, and error copy."""
from pathlib import Path
import json
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]

NEW_TRANSLATIONS = {
    "Analytics 계정 연결 대기": ("Waiting for Analytics account connection", "Analytics アカウントの接続待ち"),
    "Analytics 상태": ("Analytics status", "Analytics 状態"),
    "TikTok 승인 콘텐츠를 불러오지 못했습니다.": ("Could not load approved TikTok content.", "TikTok の承認済みコンテンツを読み込めませんでした。"),
    "DEMO 샘플 주제가 없습니다.": ("No DEMO sample topics.", "DEMO サンプル トピックがありません。"),
    "공개 트렌드 데이터를 불러오지 못했습니다.": ("Could not load public trend data.", "公開トレンドデータを読み込めませんでした。"),
    "관측 이력 저장소 마이그레이션이 아직 적용되지 않았습니다.": ("The observation-history store migration has not been applied yet.", "観測履歴ストアのマイグレーションはまだ適用されていません。"),
    "구독자 수": ("Subscribers", "登録者数"),
    "구독자 순증": ("Net subscriber change", "登録者の純増"),
    "조회수": ("Views", "再生回数"),
    "시청 시간(분)": ("Watch time (min)", "視聴時間（分）"),
    "참여율(%)": ("Engagement rate (%)", "エンゲージメント率（%）"),
    "콘텐츠 누적": ("Total content", "コンテンツ累計"),
    "국가별 비교 데이터를 불러오지 못했습니다.": ("Could not load country comparison data.", "国別比較データを読み込めませんでした。"),
    "기존 제작 요청을 확인했습니다. 중복 작업은 생성되지 않았습니다.": ("An existing production request was found. No duplicate job was created.", "既存の制作リクエストを確認しました。重複するジョブは作成されませんでした。"),
    "미리보기를 불러오지 못했습니다.": ("Could not load the preview.", "プレビューを読み込めませんでした。"),
    "새 제작 요청을 등록하면 여기에 표시됩니다.": ("New production requests will appear here once registered.", "新しい制作リクエストを登録すると、ここに表示されます。"),
    "실제 데이터로 돌아가기": ("Return to live data", "実際のデータに戻る"),
    "아직 제작 작업이 없습니다.": ("No production jobs yet.", "まだ制作ジョブはありません。"),
    "여러 국가에서 공통으로 관측된 주제가 아직 없습니다.": ("No topics have been observed in multiple countries yet.", "複数の国で共通して観測されたトピックはまだありません。"),
    "연결 가능": ("Connectable", "接続可能"),
    "연결된 게시 채널이 없습니다.": ("No publishing channels are connected.", "接続された投稿チャンネルがありません。"),
    "연결된 채널이 없습니다.": ("No channels are connected.", "接続されたチャンネルがありません。"),
    "연동 준비 중": ("Integration coming soon", "連携準備中"),
    "운영자 설정 필요": ("Operator setup required", "管理者設定が必要"),
    "영상 제작 중": ("Rendering video", "動画を制作中"),
    "실패 · 확인 필요": ("Failed · check required", "失敗 · 確認が必要"),
    "예약 목록을 불러오지 못했습니다.": ("Could not load scheduled jobs.", "予約一覧を読み込めませんでした。"),
    "예약을 저장했습니다. 자동 업로드는 실행되지 않습니다.": ("Schedule saved. No automatic upload will run.", "予約を保存しました。自動アップロードは実行されません。"),
    "워크스페이스를 불러오지 못했습니다.": ("Could not load the workspace.", "ワークスペースを読み込めませんでした。"),
    "저장 + 실시간 공개 피드": ("Saved + live public feed", "保存済み + リアルタイム公開フィード"),
    "저장된 주제가 없습니다.": ("No saved topics.", "保存されたトピックがありません。"),
    "채널별 제작 데이터가 없습니다.": ("No production data by channel.", "チャンネル別の制作データがありません。"),
    "최근 운영 작업이 없습니다.": ("No recent operations jobs.", "最近の運用ジョブはありません。"),
    "카테고리별 관측 신호가 아직 없습니다.": ("No observed signals by category yet.", "カテゴリ別の観測シグナルはまだありません。"),
    "트렌드를 제작 주제 큐에 저장했습니다.": ("Saved the trend to the production topic queue.", "トレンドを制作トピックキューに保存しました。"),
    "현재 검토할 콘텐츠가 없습니다.": ("There is no content to review right now.", "現在審査するコンテンツがありません。"),
    "현재 실제 데이터가 관측된 시장이 없습니다.": ("No market has observed live data yet.", "現在、実際のデータが観測された市場がありません。"),
    "현재 확인 가능한 트렌드 신호가 없습니다. 실제 데이터를 임의로 채우지 않습니다.": ("No trend signals are currently available. Real data is never filled in arbitrarily.", "現在確認できるトレンドシグナルがありません。実際のデータを任意に補完することはありません。"),
    "Creator Inbox 신규 전달은 운영자 설정과 TikTok 앱 권한 확인이 끝날 때까지 비활성화되어 있습니다.": ("New Creator Inbox deliveries stay disabled until operator setup and TikTok app permission checks are complete.", "新しい Creator Inbox への配信は、管理者設定と TikTok アプリの権限確認が完了するまで無効になっています。"),
}


def parse_locale_dictionaries(content):
    dictionary_line = next(
        line for line in content.splitlines()
        if line.strip().startswith("const dictionaries=")
    )
    dictionaries = json.loads(dictionary_line.strip().split("=", 1)[1].rstrip(";"))
    assignment_pattern = re.compile(
        r'dictionaries\.(en|ja)\[("(?:\\.|[^"\\])*")\]\s*=\s*("(?:\\.|[^"\\])*")\s*;'
    )
    for match in assignment_pattern.finditer(content):
        dictionaries[match.group(1)][json.loads(match.group(2))] = json.loads(match.group(3))
    return dictionaries


class WorkspaceLocalizationCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        cls.dictionaries = parse_locale_dictionaries(cls.i18n)

    def test_remaining_workspace_empty_status_metric_copy_is_localized(self):
        for source, (english, japanese) in NEW_TRANSLATIONS.items():
            with self.subTest(source=source):
                self.assertIn(source, self.workspace)
                self.assertEqual(self.dictionaries["en"].get(source), english)
                self.assertEqual(self.dictionaries["ja"].get(source), japanese)

    def test_localized_status_and_error_prefixes_have_dynamic_patterns(self):
        for pattern in (
            "[/^제작 시작 검토 실패: (.+)$/",
            "[/^트렌드 검토 실패: (.+)$/",
            "[/^제작 시작 승인 요청을 불러오지 못했습니다: (.+)$/",
            "[/^트렌드 승인 요청을 불러오지 못했습니다: (.+)$/",
            "[/^QA 오류 (.+)$/",
        ):
            with self.subTest(pattern=pattern):
                self.assertGreaterEqual(self.i18n.count(pattern), 2)
        self.assertIn("Production start review failed: ", self.i18n)
        self.assertIn("Could not load trend approval requests: ", self.i18n)
        self.assertIn("制作開始の審査に失敗しました: ", self.i18n)
        self.assertIn("QA エラー: ", self.i18n)


if __name__ == "__main__":
    unittest.main()
