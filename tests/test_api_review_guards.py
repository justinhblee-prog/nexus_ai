import importlib
import json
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
            "youtube_analytics": types.ModuleType("youtube_analytics"),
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

    def _set_upload_uncertain(self, job_id=1):
        db = self.api.get_db()
        try:
            db.execute(
                "UPDATE pipeline_jobs SET stage='업로드 상태 확인 필요', privacy_status='unknown' WHERE id=?",
                (job_id,),
            )
            db.commit()
        finally:
            db.close()

    def _upload_record(self, job_id=1):
        db = self.api.get_db()
        try:
            row = db.execute(
                "SELECT stage, youtube_video_id, privacy_status FROM pipeline_jobs WHERE id=?",
                (job_id,),
            ).fetchone()
            return dict(row)
        finally:
            db.close()

    def test_upload_reconciliation_requires_explicit_owner_confirmation(self):
        self._set_upload_uncertain()
        req = self.api.UploadReconciliationReq(outcome="not_created", owner_confirmed=False)
        with self.assertRaises(HTTPException) as caught:
            self.api.reconcile_upload(1, req)
        self.assertEqual(caught.exception.status_code, 400)
        self.assertEqual(self._stage(1), "업로드 상태 확인 필요")

    def test_upload_reconciliation_confirmed_not_created_returns_to_final_review(self):
        self._set_upload_uncertain()
        req = self.api.UploadReconciliationReq(
            outcome="not_created", owner_confirmed=True, privacy_status="unknown"
        )
        result = self.api.reconcile_upload(1, req)
        self.assertTrue(result["ok"])
        self.assertEqual(self._upload_record(1), {
            "stage": "최종컨펌 대기", "youtube_video_id": None, "privacy_status": None,
        })

    def test_upload_reconciliation_private_video_records_confirmed_private_status(self):
        self._set_upload_uncertain()
        req = self.api.UploadReconciliationReq(
            outcome="created", owner_confirmed=True,
            video_id="verified-private-id", privacy_status="private",
        )
        result = self.api.reconcile_upload(1, req)
        self.assertTrue(result["ok"])
        self.assertEqual(self._upload_record(1), {
            "stage": "업로드 완료(비공개)",
            "youtube_video_id": "verified-private-id", "privacy_status": "private",
        })

    def test_upload_reconciliation_created_but_non_private_remains_uncertain(self):
        self._set_upload_uncertain()
        req = self.api.UploadReconciliationReq(
            outcome="created", owner_confirmed=True,
            video_id="verified-public-id", privacy_status="public",
        )
        result = self.api.reconcile_upload(1, req)
        self.assertTrue(result["ok"])
        self.assertEqual(self._upload_record(1), {
            "stage": "업로드 상태 확인 필요",
            "youtube_video_id": "verified-public-id", "privacy_status": "public",
        })

    def test_upload_reconciliation_rejects_missing_video_id_and_wrong_stage(self):
        self._set_upload_uncertain()
        invalid = self.api.UploadReconciliationReq(
            outcome="created", owner_confirmed=True, privacy_status="private"
        )
        with self.assertRaises(HTTPException) as caught:
            self.api.reconcile_upload(1, invalid)
        self.assertEqual(caught.exception.status_code, 400)
        wrong_stage = self.api.UploadReconciliationReq(
            outcome="not_created", owner_confirmed=True
        )
        with self.assertRaises(HTTPException) as caught:
            self.api.reconcile_upload(2, wrong_stage)
        self.assertEqual(caught.exception.status_code, 409)

    def test_review_jobs_persist_media_qa_evidence(self):
        qa = {
            "ok": True, "checks": {"h264_video": True}, "errors": [],
            "warnings": ["prolonged_audio_silence_detected"],
            "signal_analysis": {"available": True, "metrics": {"total_silence_seconds": 12.0}},
        }
        with patch.object(self.api.video_maker, "render_pro_short",
                          return_value=("output/review.mp4", "Review title", "Review script"), create=True):
            with patch.object(self.api, "validate_video", return_value=qa):
                job_id = self.api.run_make_video("Future Leak", "전문가 톤", "검수 증거 저장 테스트")
        db = self.api.get_db()
        try:
            saved = db.execute("SELECT qa_json FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
        finally:
            db.close()
        self.assertEqual(json.loads(saved["qa_json"]), qa)

    def test_private_upload_is_blocked_until_every_factual_claim_is_verified(self):
        source = {
            "source_id": "pending-source",
            "title": "Source headline",
            "url": "https://example.test/source",
            "retrieved_at": "2026-12-01T09:00:00Z",
            "excerpt": "A detailed source excerpt for the human reviewer to compare against claims.",
        }
        ledger = self.api.build_claim_evidence_ledger(["A claim still awaiting human review."], sources=[source])
        db = self.api.get_db()
        try:
            db.execute(
                "UPDATE pipeline_jobs SET qa_json=? WHERE id=1",
                (json.dumps({"factuality_review": ledger}),),
            )
            db.commit()
        finally:
            db.close()
        with patch.object(self.api.yt_uploader, "upload_to_youtube", create=True) as upload:
            with self.assertRaises(HTTPException) as caught:
                self.api.approve_job(1)
        self.assertEqual(caught.exception.status_code, 409)
        self.assertIn("모든 사실성 claim", caught.exception.detail)
        upload.assert_not_called()
        self.assertEqual(self._stage(1), "최종컨펌 대기")

    def test_final_upload_qa_refresh_preserves_source_and_factuality_review_evidence(self):
        os.makedirs("output", exist_ok=True)
        video_path = os.path.join("output", "source-review.mp4")
        payload = b"source-review-media" * 128
        with open(video_path, "wb") as handle:
            handle.write(payload)
        source = {
            "source_id": "source-review-1",
            "title": "Official source",
            "url": "https://example.test/source",
            "retrieved_at": "2026-12-01T12:00:00Z",
            "excerpt": "An official source excerpt retained for human factuality review.",
        }
        factuality = self.api.build_claim_evidence_ledger(
            ["A claim awaiting human review."], sources=[source],
            source_ids_by_claim={"1": ["source-review-1"]},
            reviewer_decisions={"1": {
                "decision": "verified", "reviewer": "Editor One",
                "reviewed_at": "2026-12-01T09:00:00+09:00",
                "note": "Compared against the source excerpt.",
            }},
        )
        prior_qa = {"ok": True, "factuality_review": factuality, "source_context": source}
        db = self.api.get_db()
        try:
            db.execute(
                "UPDATE pipeline_jobs SET video_path=?, qa_json=?, source_context_json=? WHERE id=1",
                (video_path, json.dumps(prior_qa), json.dumps(source)),
            )
            db.commit()
        finally:
            db.close()
        fresh_qa = {
            "ok": True, "checks": {}, "errors": [], "warnings": [],
            "metadata": {"sha256": __import__("hashlib").sha256(payload).hexdigest()},
        }
        with patch.object(self.api, "validate_video", return_value=fresh_qa), \
             patch.object(self.api.yt_uploader, "upload_to_youtube", return_value=(True, "비공개 업로드 성공! 영상 ID: source123 👉 https://www.youtube.com/watch?v=source123"), create=True):
            result = self.api.approve_job(1)
        self.assertTrue(result["ok"])
        db = self.api.get_db()
        try:
            saved = db.execute("SELECT qa_json, source_context_json FROM pipeline_jobs WHERE id=1").fetchone()
        finally:
            db.close()
        saved_qa = json.loads(saved["qa_json"])
        self.assertEqual(saved_qa["factuality_review"], factuality)
        self.assertEqual(saved_qa["source_context"]["source_id"], "source-review-1")
        self.assertEqual(json.loads(saved["source_context_json"])["source_id"], "source-review-1")

    def _review_request(self, cookie=None):
        from starlette.requests import Request
        headers = []
        if cookie:
            headers.append((b"cookie", f"nexus_session={cookie}".encode("ascii")))
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "http", "path": "/api/review/1/factuality",
            "raw_path": b"/api/review/1/factuality", "query_string": b"",
            "headers": headers, "server": ("testserver", 80),
            "client": ("127.0.0.1", 12345),
        })

    def test_per_claim_factuality_review_requires_signed_reviewer_session(self):
        req = self.api.FactualityReviewReq(reviewer="Editor One", decisions=[
            self.api.ClaimReviewDecision(sentence_index=1, decision="verified")
        ])
        with self.assertRaises(HTTPException) as caught:
            self.api.review_factuality(1, req, self._review_request())
        self.assertEqual(caught.exception.status_code, 401)

    def test_per_claim_factuality_review_links_source_and_records_reviewer_decision(self):
        source = {
            "source_id": "review-source-1",
            "title": "Official source",
            "url": "https://example.test/official",
            "retrieved_at": "2026-12-01T09:00:00+09:00",
            "excerpt": "A sufficiently detailed excerpt that a reviewer can compare with the claim.",
        }
        ledger = self.api.build_claim_evidence_ledger(
            ["The verified claim.", "The second claim needs review."]
        )
        db = self.api.get_db()
        try:
            db.execute(
                "UPDATE pipeline_jobs SET qa_json=?, source_context_json=? WHERE id=1",
                (json.dumps({"ok": True, "factuality_review": ledger, "source_context": source}),
                 json.dumps(source)),
            )
            db.commit()
        finally:
            db.close()
        req = self.api.FactualityReviewReq(
            reviewer="Editor One",
            decisions=[
                self.api.ClaimReviewDecision(
                    sentence_index=1, decision="verified",
                    source_ids=["review-source-1"], note="Compared with the original excerpt.",
                ),
                self.api.ClaimReviewDecision(
                    sentence_index=2, decision="needs_review",
                    source_ids=[], note="Insufficient evidence.",
                ),
            ],
        )
        with patch.object(self.api, "API_PASSWORD", "review-test-password-123"), patch.object(self.api, "SESSION_SECRET", "r" * 48):
            cookie = self.api.create_session_cookie(now=1_800_000_000)
            with patch.object(self.api.time, "time", return_value=1_800_000_001):
                result = self.api.review_factuality(1, req, self._review_request(cookie))
        self.assertEqual(result["factuality_review"]["verified_claim_count"], 1)
        self.assertEqual(result["factuality_review"]["needs_review_claim_count"], 1)
        self.assertFalse(result["factuality_review"]["factuality_verified"])
        claim = result["factuality_review"]["claims"][0]
        self.assertEqual(claim["reviewer"], "Editor One")
        self.assertEqual(claim["reviewer_auth_method"], "signed_session_cookie")
        self.assertEqual(len(claim["reviewer_session_id"]), 64)
        self.assertEqual(claim["evidence_sources"][0]["source_id"], "review-source-1")
        db = self.api.get_db()
        try:
            saved = json.loads(db.execute("SELECT qa_json FROM pipeline_jobs WHERE id=1").fetchone()[0])
        finally:
            db.close()
        self.assertEqual(saved["factuality_review"], result["factuality_review"])

    def test_per_claim_factuality_review_rejects_empty_decision_batch(self):
        req = self.api.FactualityReviewReq(reviewer="Editor One", decisions=[])
        with patch.object(self.api, "API_PASSWORD", "review-test-password-123"), patch.object(self.api, "SESSION_SECRET", "r" * 48):
            cookie = self.api.create_session_cookie(now=1_800_000_000)
            with patch.object(self.api.time, "time", return_value=1_800_000_001):
                with self.assertRaises(HTTPException) as caught:
                    self.api.review_factuality(1, req, self._review_request(cookie))
        self.assertEqual(caught.exception.status_code, 400)

    def test_per_claim_factuality_review_rejects_unknown_source_and_non_review_stage(self):
        source = {
            "source_id": "review-source-2",
            "title": "Official source",
            "url": "https://example.test/official",
            "retrieved_at": "2026-12-01T09:00:00Z",
            "excerpt": "A sufficiently detailed excerpt that a reviewer can compare with the claim.",
        }
        ledger = self.api.build_claim_evidence_ledger(["The verified claim."])
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET qa_json=?, source_context_json=? WHERE id=1",
                       (json.dumps({"factuality_review": ledger}), json.dumps(source)))
            db.execute("UPDATE pipeline_jobs SET stage='업로드 완료(비공개)' WHERE id=2")
            db.commit()
        finally:
            db.close()
        bad = self.api.FactualityReviewReq(
            reviewer="Editor One",
            decisions=[self.api.ClaimReviewDecision(
                sentence_index=1, decision="verified", source_ids=["missing-source"],
            )],
        )
        with patch.object(self.api, "API_PASSWORD", "review-test-password-123"), patch.object(self.api, "SESSION_SECRET", "r" * 48):
            cookie = self.api.create_session_cookie(now=1_800_000_000)
            with patch.object(self.api.time, "time", return_value=1_800_000_001):
                with self.assertRaises(HTTPException) as invalid_source:
                    self.api.review_factuality(1, bad, self._review_request(cookie))
                self.assertEqual(invalid_source.exception.status_code, 400)
                with self.assertRaises(HTTPException) as caught:
                    self.api.review_factuality(2, bad, self._review_request(cookie))
                self.assertEqual(caught.exception.status_code, 409)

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

        latest_qa = {
            "ok": True, "checks": {"h264_video": True}, "errors": [],
            "warnings": ["audio_mean_volume_too_low"],
            "signal_analysis": {"available": True, "metrics": {"mean_volume_db": "-42.0"}},
            "metadata": {"sha256": __import__("hashlib").sha256(b"x" * 2048).hexdigest()},
        }
        with patch.object(self.api, "validate_video", return_value=latest_qa), \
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
            uploaded = db.execute("SELECT youtube_video_id, privacy_status, qa_json FROM pipeline_jobs WHERE id=1").fetchone()
        finally:
            db.close()
        self.assertEqual(uploaded["youtube_video_id"], "abc123")
        self.assertEqual(uploaded["privacy_status"], "private")
        self.assertEqual(json.loads(uploaded["qa_json"]), latest_qa)
        upload.assert_called_once()

    def test_upload_uses_verified_snapshot_if_source_changes_during_provider_call(self):
        os.makedirs("output", exist_ok=True)
        video_path = os.path.join("output", "snapshot-race.mp4")
        original = b"x" * 2048
        with open(video_path, "wb") as handle:
            handle.write(original)
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=1", (video_path,))
            db.commit()
        finally:
            db.close()
        qa = {
            "ok": True, "checks": {"h264_video": True}, "errors": [], "warnings": [],
            "metadata": {"sha256": __import__("hashlib").sha256(original).hexdigest()},
        }
        captured = {}
        def upload(channel, snapshot_path, title, script):
            with open(snapshot_path, "rb") as snapshot:
                captured["bytes"] = snapshot.read()
            captured["path"] = snapshot_path
            try:
                snapshot_inside_output = (
                    os.path.commonpath([os.path.abspath("output"), os.path.abspath(snapshot_path)])
                    == os.path.abspath("output")
                )
            except ValueError:
                snapshot_inside_output = False
            self.assertFalse(snapshot_inside_output)
            with open(video_path, "wb") as handle:
                handle.write(b"y" * 2048)
            return True, "업로드 완료 영상 ID: video123"
        with (patch.object(self.api, "validate_video", return_value=qa),
              patch.object(self.api.yt_uploader, "upload_to_youtube", side_effect=upload, create=True)):
            result = self.api.approve_job(1)
        self.assertTrue(result["ok"])
        self.assertEqual(captured["bytes"], original)
        self.assertFalse(os.path.exists(captured["path"]))

    def test_provider_exception_marks_upload_uncertain_and_prevents_retry(self):
        os.makedirs("output", exist_ok=True)
        video_path = os.path.join("output", "provider-timeout.mp4")
        payload = b"verified-media" * 256
        with open(video_path, "wb") as handle:
            handle.write(payload)
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=1", (video_path,))
            db.commit()
        finally:
            db.close()
        qa = {
            "ok": True, "checks": {"h264_video": True}, "errors": [], "warnings": [],
            "metadata": {"sha256": __import__("hashlib").sha256(payload).hexdigest()},
        }
        captured = {}
        def provider_timeout(channel, snapshot_path, title, script):
            captured["snapshot"] = snapshot_path
            raise TimeoutError("provider response timed out after request submission")
        with (patch.object(self.api, "validate_video", return_value=qa),
              patch.object(self.api.yt_uploader, "upload_to_youtube",
                           side_effect=provider_timeout, create=True) as upload):
            result = self.api.approve_job(1)
        self.assertFalse(result["ok"])
        self.assertEqual(result["privacy_status"], "unknown")
        self.assertTrue(result["msg"].startswith("UPLOAD_RESULT_UNCERTAIN:"))
        self.assertFalse(os.path.exists(captured["snapshot"]))
        self.assertEqual(self._stage(1), "업로드 상태 확인 필요")
        with patch.object(self.api, "validate_video", return_value=qa), \
             patch.object(self.api.yt_uploader, "upload_to_youtube", create=True) as retry:
            with self.assertRaises(HTTPException) as caught:
                self.api.approve_job(1)
        self.assertEqual(caught.exception.status_code, 409)
        retry.assert_not_called()
        upload.assert_called_once()

    def test_upload_snapshot_fails_closed_when_source_is_missing(self):
        os.makedirs("output", exist_ok=True)
        missing = os.path.join("output", "missing-source.mp4")
        snapshot = self.api._snapshot_verified_media(missing, "0" * 64)
        self.assertIsNone(snapshot)
        self.assertEqual(
            [name for name in os.listdir("output") if name.startswith(".nexus-upload-")],
            [],
        )

    def test_upload_is_blocked_when_artifact_changes_after_qa(self):
        os.makedirs("output", exist_ok=True)
        video_path = os.path.join("output", "changed-after-qa.mp4")
        with open(video_path, "wb") as handle:
            handle.write(b"x" * 2048)
        db = self.api.get_db()
        try:
            db.execute("UPDATE pipeline_jobs SET video_path=? WHERE id=1", (video_path,))
            db.commit()
        finally:
            db.close()
        original = b"x" * 2048
        changed = b"y" * 2048
        qa = {
            "ok": True, "checks": {"h264_video": True}, "errors": [], "warnings": [],
            "metadata": {"sha256": __import__("hashlib").sha256(original).hexdigest()},
        }
        with (patch.object(self.api, "validate_video", return_value=qa),
              patch.object(self.api.yt_uploader, "upload_to_youtube", return_value=(True, "private"), create=True) as upload):
            with open(video_path, "wb") as handle:
                handle.write(changed)
            with self.assertRaises(HTTPException) as caught:
                self.api.approve_job(1)
        self.assertEqual(caught.exception.status_code, 409)
        upload.assert_not_called()
        self.assertEqual(self._stage(1), "최종컨펌 대기")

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
                          return_value={"ok": True, "checks": {}, "errors": [],
                                        "metadata": {"sha256": __import__("hashlib").sha256(b"x" * 2048).hexdigest()}}), \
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
        with (patch.object(self.api, "validate_video",
                           return_value={"ok": True, "checks": {}, "errors": [],
                                         "metadata": {"sha256": __import__("hashlib").sha256(b"x" * 2048).hexdigest()}}),
              patch.object(self.api.yt_uploader, "upload_to_youtube",
                           return_value=(True, "upload succeeded"), create=True)):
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
