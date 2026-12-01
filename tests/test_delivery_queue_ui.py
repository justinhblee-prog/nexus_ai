from pathlib import Path
import unittest


class DeliveryQueueUiTests(unittest.TestCase):
    def test_local_publishing_workspace_exposes_read_only_delivery_queue(self):
        html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
        self.assertIn("DELIVERY SESSION QUEUE · LOCAL ONLY", html)
        self.assertIn("전달 세션 대기열", html)
        self.assertIn("/api/delivery-sessions/summary", html)
        self.assertIn("/api/delivery-sessions?limit=10", html)
        self.assertIn("loadDeliverySessions();", html)
        self.assertIn("공급자 요청, 실제 업로드, 게시 또는 공개 전환은 수행하지 않습니다.", html)

    def test_delivery_queue_ui_does_not_offer_provider_transition_actions(self):
        html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
        start = html.index("async function loadDeliverySessions()")
        end = html.index("function startStudio()", start)
        block = html[start:end]
        self.assertNotIn("fetch(\"/api/delivery-sessions/", block.replace("/summary", "").replace("?limit=10", ""))
        self.assertNotIn("method:", block.lower())
        self.assertNotIn("POST", block.upper())
        self.assertNotIn("upload_authorized", block)
        self.assertNotIn("publish_authorized", block)


if __name__ == "__main__":
    unittest.main()
