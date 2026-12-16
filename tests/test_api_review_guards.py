import importlib
import os
import sys
import tempfile
import types
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

from fastapi import HTTPException


class ApiReviewGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stubs = {
            "video_maker": types.ModuleType("video_maker"),
            "yt_uploader": types.ModuleType("yt_uploader"),
            "trend_radar": types.ModuleType("trend_radar"),
        }
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        sys.modules.pop("api_server", None)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.previous_cwd = os.getcwd()
        os.chdir(self.temp.name)
        self.api.init_app_db()
        db = self.api.get_db()
        try:
            db.executemany(
                "INSERT INTO pipeline_jobs (channel_name,title,script,video_path,stage,created_at) VALUES (?,?,?,?,?,?)",
                [
                    ("Future Leak", "Pending", "script", "", "최종컨펌 대기", "now"),
                    ("Future Leak", "Rejected", "script", "", "반려(수정 필요)", "now"),
                    ("Future Leak", "Uploaded", "script", "", "업로드 완료(비공개)", "now"),
                    ("Future Leak", "Uploading", "script", "", "업로드 진행 중", "now"),
                    ("Future Leak", "Regenerating", "script", "", "재제작 대기", "now"),
                ],
            )
            db.commit()
        finally:
            db.close()

    def tearDown(self):
        os.chdir(self.previous_cwd)
        self.temp.cleanup()

    def _stage(self, job_id):
        db = self.api.get_db()
        try:
            return db.execute("SELECT stage FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()[0]
        finally:
            db.close()

    def test_login_and_signup_routes_share_the_hosted_auth_page(self):
        routes = {route.path: route for route in self.api.app.routes}
        self.assertIn("/login", routes)
        self.assertIn("/signup", routes)
        self.assertIs(routes["/login"].endpoint, routes["/signup"].endpoint)
        page = routes["/login"].endpoint()
        html = open(page.path, encoding="utf-8").read()
        self.assertIn('selectTab(window.location.pathname === "/login" ? "login" : "signup")', html)

    def test_identity_candidate_review_api_requires_explicit_human_decision(self):
        pending = {"candidate_id": "candidate:test", "candidate_status": "pending_human_review"}
        local_request = types.SimpleNamespace(client=types.SimpleNamespace(host="127.0.0.1"))
        with patch.object(self.api.trend_radar, "get_identity_candidates", return_value=[pending], create=True):
            result = self.api.get_radar_identity_candidates(request=local_request)
        self.assertTrue(result["review_required"])
        self.assertEqual(result["count"], 1)
        with self.assertRaises(HTTPException) as invalid_status:
            self.api.get_radar_identity_candidates(request=local_request, status="unverified")
        self.assertEqual(invalid_status.exception.status_code, 400)
        remote_request = types.SimpleNamespace(client=types.SimpleNamespace(host="10.0.0.8"))
        with self.assertRaises(HTTPException) as remote_access:
            self.api.get_radar_identity_candidates(request=remote_request)
        self.assertEqual(remote_access.exception.status_code, 403)

        req = self.api.RadarIdentityCandidateReviewReq(
            decision="approve",
            reviewer_id="local-reviewer",
            review_note="원문 출처 두 건의 문맥을 확인했습니다.",
            canonical_topic_id="nexus:openai-topic",
            canonical_topic_label="OpenAI topic",
        )
        reviewed = {"candidate_id": "candidate:test", "candidate_status": "approved",
                    "updated_signal_count": 2}
        with patch.object(self.api.trend_radar, "review_identity_candidate", return_value=reviewed, create=True) as review:
            result = self.api.review_radar_identity_candidate("candidate:test", req, request=local_request)
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["candidate_status"], "approved")
        review.assert_called_once_with(
            candidate_id="candidate:test",
            decision="approve",
            reviewer_id="local-reviewer",
            review_note="원문 출처 두 건의 문맥을 확인했습니다.",
            canonical_topic_id="nexus:openai-topic",
            canonical_topic_label="OpenAI topic",
        )

    def test_radar_interval_validates_bounds_and_reports_minutes(self):
        previous = self.api.RADAR_INTERVAL_SEC
        try:
            result = self.api.set_radar_interval(15)
            self.assertTrue(result["ok"])
            self.assertIn("15분으로", result["msg"])
            self.assertEqual(self.api.RADAR_INTERVAL_SEC, 900)
            for invalid in (0, 1441):
                with self.assertRaises(HTTPException) as caught:
                    self.api.set_radar_interval(invalid)
                self.assertEqual(caught.exception.status_code, 400)
        finally:
            self.api.RADAR_INTERVAL_SEC = previous

    def test_edit_queues_regeneration_for_reviewable_or_rejected_jobs(self):
        revised_script = "첫째 문장입니다. 둘째 문장입니다. 셋째 문장입니다. 넷째 문장입니다."
        req = self.api.UpdateJobReq(title="Updated title", script=revised_script)
        result = self.api.update_job(1, req)
        self.assertTrue(result["queued"])
        self.assertEqual(self._stage(1), "재제작 대기")
        result = self.api.update_job(2, req)
        self.assertTrue(result["queued"])
        self.assertEqual(self._stage(2), "재제작 대기")
        with self.assertRaises(HTTPException) as caught:
            self.api.update_job(3, req)
        self.assertEqual(caught.exception.status_code, 409)
        db = self.api.get_db()
        try:
            queued = db.execute(
                "SELECT title_override, script_override, target_job_id, source FROM topic_queue ORDER BY id"
            ).fetchall()
            original = db.execute("SELECT title, script FROM pipeline_jobs WHERE id=1").fetchone()
        finally:
            db.close()
        self.assertEqual(queued[0]["title_override"], "Updated title")
        self.assertEqual(queued[0]["script_override"], revised_script)
        self.assertEqual(queued[0]["target_job_id"], 1)
        self.assertEqual(queued[0]["source"], "review_regeneration")
        self.assertEqual(original["title"], "Pending")
        self.assertEqual(original["script"], "script")

    def test_edit_rejects_empty_or_oversized_payload(self):
        with self.assertRaises(HTTPException) as empty:
            self.api.update_job(1, self.api.UpdateJobReq(title=" ", script="문장입니다. 문장입니다. 문장입니다. 문장입니다."))
        self.assertEqual(empty.exception.status_code, 400)
        with self.assertRaises(HTTPException) as oversized:
            self.api.update_job(1, self.api.UpdateJobReq(title="x" * 201, script="문장입니다. 문장입니다. 문장입니다. 문장입니다."))
        self.assertEqual(oversized.exception.status_code, 400)

    def test_edit_requires_four_to_eight_sentences(self):
        with self.assertRaises(HTTPException) as caught:
            self.api.update_job(
                1,
                self.api.UpdateJobReq(title="Updated", script="Only one sentence."),
            )
        self.assertEqual(caught.exception.status_code, 400)
        self.assertEqual(self._stage(1), "최종컨펌 대기")

    def test_concurrent_api_approvals_upload_only_once(self):
        os.makedirs("output", exist_ok=True)
        video_path = os.path.join("output", "approval.mp4")
        with open(video_path, "wb") as handle:
            handle.write(b"x" * 2048)
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=1", (video_path,))
            db.commit()
        finally:
            db.close()

        def approve(_):
            try:
                return self.api.approve_job(1)
            except HTTPException as exc:
                return exc.status_code

        with patch.object(self.api, "validate_video",
                          return_value={"ok": True, "checks": {}, "errors": []}), \
             patch.object(self.api.yt_uploader, "upload_to_youtube",
                          return_value=(True, "비공개 업로드 성공! 영상 ID: abc123 👉 https://www.youtube.com/watch?v=abc123"), create=True) as upload:
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(approve, range(8)))
        successes = [result for result in results if isinstance(result, dict) and result.get("ok")]
        conflicts = [result for result in results if result == 409]
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(conflicts), 7)
        self.assertEqual(self._stage(1), "업로드 완료(비공개)")
        db = self.api.get_db()
        try:
            uploaded = db.execute("SELECT youtube_video_id, privacy_status FROM pipeline_jobs WHERE id=1").fetchone()
        finally:
            db.close()
        self.assertEqual(uploaded["youtube_video_id"], "abc123")
        self.assertEqual(uploaded["privacy_status"], "private")
        upload.assert_called_once()

    def test_unverified_upload_persists_provider_id_and_never_marks_private(self):
        os.makedirs("output", exist_ok=True)
        video_path = os.path.join("output", "uncertain.mp4")
        with open(video_path, "wb") as handle:
            handle.write(b"x" * 2048)
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=1", (video_path,))
            db.commit()
        finally:
            db.close()
        with patch.object(self.api, "validate_video",
                          return_value={"ok": True, "checks": {}, "errors": []}), \
             patch.object(self.api.yt_uploader, "upload_to_youtube",
                          return_value=(False, "UPLOAD_CREATED_PRIVACY_UNVERIFIED:video987:public"), create=True):
            result = self.api.approve_job(1)
        self.assertFalse(result["ok"])
        self.assertEqual(result["video_id"], "video987")
        self.assertEqual(result["privacy_status"], "public")
        self.assertEqual(self._stage(1), "업로드 상태 확인 필요")
        db = self.api.get_db()
        try:
            uploaded = db.execute("SELECT youtube_video_id, privacy_status FROM pipeline_jobs WHERE id=1").fetchone()
        finally:
            db.close()
        self.assertEqual(uploaded["youtube_video_id"], "video987")
        self.assertEqual(uploaded["privacy_status"], "public")

    def test_upload_adapter_success_without_video_id_is_not_trusted(self):
        os.makedirs("output", exist_ok=True)
        video_path = os.path.join("output", "missing-id.mp4")
        with open(video_path, "wb") as handle:
            handle.write(b"x" * 2048)
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=1", (video_path,))
            db.commit()
        finally:
            db.close()
        with patch.object(self.api, "validate_video",
                          return_value={"ok": True, "checks": {}, "errors": []}), \
             patch.object(self.api.yt_uploader, "upload_to_youtube",
                          return_value=(True, "upload succeeded"), create=True):
            result = self.api.approve_job(1)
        self.assertFalse(result["ok"])
        self.assertEqual(self._stage(1), "업로드 상태 확인 필요")
        db = self.api.get_db()
        try:
            uploaded = db.execute("SELECT youtube_video_id, privacy_status FROM pipeline_jobs WHERE id=1").fetchone()
        finally:
            db.close()
        self.assertIsNone(uploaded["youtube_video_id"])
        self.assertEqual(uploaded["privacy_status"], "unknown")

    def test_delete_guards_protect_uploading_and_regenerating_jobs(self):
        with self.assertRaises(HTTPException) as uploading:
            self.api.delete_job(4)
        self.assertEqual(uploading.exception.status_code, 409)
        with self.assertRaises(HTTPException) as regenerating:
            self.api.delete_job(5)
        self.assertEqual(regenerating.exception.status_code, 409)
        result = self.api.bulk_delete_jobs(self.api.BulkDelReq(job_ids=[1, 4, 5, 5]))
        self.assertEqual(result["deleted"], 1)
        self.assertEqual(result["skipped"], 2)
        self.assertEqual(self._stage(4), "업로드 진행 중")
        self.assertEqual(self._stage(5), "재제작 대기")

    def test_startup_recovery_quarantines_interrupted_uploads_and_keeps_them_undeletable(self):
        # Job 4 was left in flight by a previous local process (claim before the
        # restart); startup recovery must quarantine it without re-uploading.
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET upload_claimed_at=? WHERE id=4", (1,))
            db.commit()
        finally:
            db.close()
        with patch.object(self.api.yt_uploader, "upload_to_youtube", create=True) as upload:
            recovered = self.api.reconcile_stale_uploads()
        self.assertEqual(recovered, [4])
        self.assertEqual(self._stage(4), "업로드 상태 확인 필요")
        upload.assert_not_called()
        # The quarantined job stays reviewable and no longer blocks a delete.
        with self.assertRaises(HTTPException) as approving:
            self.api.approve_job(4)
        self.assertEqual(approving.exception.status_code, 409)
        self.assertEqual(self.api.delete_job(4)["ok"], True)

    def test_startup_recovery_leaves_a_fresh_upload_claim_running(self):
        import time as _time
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET upload_claimed_at=? WHERE id=4", (int(_time.time()),))
            db.commit()
        finally:
            db.close()
        self.assertEqual(self.api.reconcile_stale_uploads(), [])
        self.assertEqual(self._stage(4), "업로드 진행 중")

    def _bind_review_video(self, job_id, name, content=b"x" * 2048):
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", name)
        with open(path, "wb") as handle:
            handle.write(content)
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=?", (path, job_id))
            db.commit()
        finally:
            db.close()
        return path

    def test_video_changed_after_final_qa_is_blocked(self):
        self._bind_review_video(1, "swapped.mp4")
        stale_qa = {"ok": True, "checks": {}, "errors": [], "metadata": {"sha256": "0" * 64}}
        with patch.object(self.api, "validate_video", return_value=stale_qa), \
             patch.object(self.api.yt_uploader, "upload_to_youtube", create=True) as upload:
            with self.assertRaises(HTTPException) as caught:
                self.api.approve_job(1)
        self.assertEqual(caught.exception.status_code, 409)
        self.assertEqual(self._stage(1), "최종컨펌 대기")
        upload.assert_not_called()
        db = self.api.get_db()
        try:
            blocked = db.execute(
                "SELECT payload_json FROM audit_events WHERE event_type='upload.blocked_qa' ORDER BY id DESC LIMIT 1"
            ).fetchone()
        finally:
            db.close()
        self.assertIsNotNone(blocked)
        self.assertIn("video_file_changed_after_qa", blocked["payload_json"])

    def test_unchanged_qa_bound_bytes_are_uploaded_once(self):
        import hashlib

        path = self._bind_review_video(1, "bound.mp4")
        with open(path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        qa = {"ok": True, "checks": {}, "errors": [], "metadata": {"sha256": digest}}
        with patch.object(self.api, "validate_video", return_value=qa), \
             patch.object(self.api.yt_uploader, "upload_to_youtube",
                          return_value=(True, "비공개 업로드 성공! 영상 ID: abc123 👉 https://www.youtube.com/watch?v=abc123"),
                          create=True) as upload:
            result = self.api.approve_job(1)
        self.assertTrue(result["ok"])
        self.assertEqual(result["video_id"], "abc123")
        self.assertEqual(result["privacy_status"], "private")
        self.assertEqual(self._stage(1), "업로드 완료(비공개)")
        upload.assert_called_once()

    def test_failed_final_qa_blocks_upload_and_preserves_review_stage(self):
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "candidate.mp4")
        with open(path, "wb") as handle:
            handle.write(b"test-video")
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=1", (path,))
            db.commit()
        finally:
            db.close()
        with patch.object(self.api, "validate_video", return_value={"ok": False, "errors": ["h264_video"]}), \
             patch.object(self.api.yt_uploader, "upload_to_youtube", create=True) as upload:
            with self.assertRaises(HTTPException) as caught:
                self.api.approve_job(1)
        self.assertEqual(caught.exception.status_code, 409)
        self.assertEqual(self._stage(1), "최종컨펌 대기")
        upload.assert_not_called()


if __name__ == "__main__":
    unittest.main()
