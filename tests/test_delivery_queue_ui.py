from pathlib import Path
import unittest


class DeliveryQueueUiTests(unittest.TestCase):
    def test_local_publishing_workspace_exposes_read_only_delivery_queue(self):
        html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
        self.assertIn("DELIVERY SESSION QUEUE · LOCAL ONLY", html)
        self.assertIn("전달 세션 대기열", html)
        self.assertIn("nexus-delivery-platform", html)
        self.assertIn("nexus-delivery-destination", html)
        self.assertIn("nexus-delivery-create", html)
        self.assertIn("/api/delivery-sessions/summary", html)
        self.assertIn("/api/delivery-sessions?limit=10", html)
        self.assertIn("loadDeliverySessions();", html)
        self.assertIn("공급자 요청, 실제 업로드, 게시 또는 공개 전환은 수행하지 않습니다.", html)

    def test_delivery_queue_reader_uses_get_only_and_offers_no_provider_transition(self):
        html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
        start = html.index("async function loadDeliverySessions()")
        end = html.index("async function createDeliveryPlan()", start)
        block = html[start:end]
        self.assertNotIn("method:", block.lower())
        self.assertNotIn("POST", block.upper())
        self.assertNotIn("upload_authorized", block)
        self.assertNotIn("publish_authorized", block)

    def test_create_action_only_posts_a_local_plan_and_requires_selected_job_and_destination(self):
        html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
        start = html.index("async function createDeliveryPlan()")
        end = html.index("function startStudio()", start)
        block = html[start:end]
        self.assertIn('fetch("/api/delivery-sessions"', block)
        self.assertIn('method: "POST"', block)
        self.assertIn("job_id: jobId", block)
        self.assertIn("platform: platformNode.value", block)
        self.assertIn("destination_id: destinationId", block)
        self.assertNotIn("youtube.com", block.lower())
        self.assertNotIn("tiktok.com", block.lower())
        self.assertNotIn("upload_authorized", block)
        self.assertNotIn("publish_authorized", block)


if __name__ == "__main__":
    unittest.main()
