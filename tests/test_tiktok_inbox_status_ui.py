from pathlib import Path
import unittest


class TikTokInboxWorkspaceUiTests(unittest.TestCase):
    def test_delivery_status_reconciliation_is_exposed_without_auto_publish(self):
        html = Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn("전달 상태 확인", html)
        self.assertIn("/tiktok/inbox-deliveries/", html)
        self.assertIn("/reconcile", html)
        self.assertIn("TikTok Creator Inbox에 전달되었습니다.", html)
        self.assertIn("TikTok 앱에서 최종 게시를 완료하세요.", html)
        self.assertIn("중복 전송은 자동 재시도하지 않습니다.", html)
        self.assertIn("/tiktok/inbox-deliveries", html)
        self.assertIn("최근 Creator Inbox 전달 내역", html)
        self.assertIn("data-tiktok-history-refresh", html)
        self.assertIn("['PUBLISH_COMPLETE','FAILED'].includes(current.status)", html)
        self.assertIn("Creator Inbox 전달됨 · 게시 후 상태 확인", html)


if __name__ == "__main__":
    unittest.main()
