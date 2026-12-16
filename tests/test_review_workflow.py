import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from review_workflow import (
    UPLOAD_CLAIM_STALE_SECONDS,
    claim_upload,
    final_qa_gate,
    job_deletable,
    recover_stale_uploads,
    upload_result_stage,
)


class ReviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, "studio.db")
        conn = sqlite3.connect(self.path)
        conn.execute(
            "CREATE TABLE pipeline_jobs(id INTEGER PRIMARY KEY, stage TEXT NOT NULL, upload_claimed_at INTEGER)"
        )
        conn.execute("INSERT INTO pipeline_jobs(id, stage) VALUES (1, '최종컨펌 대기')")
        conn.execute("INSERT INTO pipeline_jobs(id, stage) VALUES (2, '업로드 상태 확인 필요')")
        conn.commit()
        conn.close()

    def tearDown(self):
        self.temp.cleanup()

    def _claim(self, job_id):
        conn = sqlite3.connect(self.path, timeout=30)
        try:
            result = claim_upload(conn, job_id)
            conn.commit()
            return result
        finally:
            conn.close()

    def _stage(self, job_id):
        conn = sqlite3.connect(self.path)
        try:
            return conn.execute("SELECT stage FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()[0]
        finally:
            conn.close()

    def _claimed_at(self, job_id):
        conn = sqlite3.connect(self.path)
        try:
            return conn.execute(
                "SELECT upload_claimed_at FROM pipeline_jobs WHERE id=?", (job_id,)
            ).fetchone()[0]
        finally:
            conn.close()

    def _insert(self, job_id, stage, claimed_at=None):
        conn = sqlite3.connect(self.path)
        try:
            conn.execute(
                "INSERT INTO pipeline_jobs(id, stage, upload_claimed_at) VALUES (?, ?, ?)",
                (job_id, stage, claimed_at),
            )
            conn.commit()
        finally:
            conn.close()

    def _recover(self, now, stale_seconds=UPLOAD_CLAIM_STALE_SECONDS):
        conn = sqlite3.connect(self.path, timeout=30)
        try:
            recovered = recover_stale_uploads(conn, now=now, stale_seconds=stale_seconds)
            conn.commit()
            return recovered
        finally:
            conn.close()

    def test_only_one_concurrent_request_claims_upload(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(self._claim, [1] * 8))
        self.assertEqual(sum(results), 1)
        self.assertEqual(self._stage(1), "업로드 진행 중")

    def test_quarantined_job_can_never_be_claimed_again(self):
        # A job whose provider outcome is unverified must not be re-uploaded automatically.
        self.assertFalse(self._claim(2))
        self.assertFalse(self._claim(2))
        self.assertEqual(self._stage(2), "업로드 상태 확인 필요")

    def test_upload_outcomes_map_to_safe_stages(self):
        self.assertEqual(upload_result_stage(True), "업로드 완료(비공개)")
        self.assertEqual(upload_result_stage(False, True), "업로드 상태 확인 필요")
        self.assertEqual(upload_result_stage(False), "최종컨펌 대기")

    def test_unverified_privacy_wins_over_a_reported_success(self):
        # Defensive ordering: an unconfirmed private state can never read as complete.
        self.assertEqual(upload_result_stage(True, True), "업로드 상태 확인 필요")

    def test_in_flight_stages_survive_delete_requests(self):
        self.assertFalse(job_deletable("업로드 진행 중"))
        self.assertFalse(job_deletable("재제작 대기"))
        for stage in ("최종컨펌 대기", "반려(수정 필요)", "업로드 상태 확인 필요", "업로드 완료(비공개)"):
            self.assertTrue(job_deletable(stage))

    def test_final_qa_gate_requires_an_explicit_pass(self):
        self.assertTrue(final_qa_gate({"ok": True, "errors": []}))
        for result in ({"ok": False, "errors": ["h264_video"]}, {"errors": []}, None, {}, "ok"):
            self.assertFalse(final_qa_gate(result))

    def test_claim_records_the_claim_time_for_stuck_upload_recovery(self):
        conn = sqlite3.connect(self.path, timeout=30)
        try:
            self.assertTrue(claim_upload(conn, 1, claimed_at=1000))
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(self._claimed_at(1), 1000)

    def test_stale_upload_claim_is_quarantined_without_reupload(self):
        self._insert(3, "업로드 진행 중", claimed_at=1000)
        now = 1000 + UPLOAD_CLAIM_STALE_SECONDS + 1
        self.assertEqual(self._recover(now), [3])
        self.assertEqual(self._stage(3), "업로드 상태 확인 필요")
        # Quarantined jobs can never be claimed (and therefore re-uploaded) again.
        self.assertFalse(self._claim(3))
        self.assertEqual(self._stage(3), "업로드 상태 확인 필요")

    def test_recent_upload_claim_is_left_alone(self):
        self._insert(4, "업로드 진행 중", claimed_at=1000)
        now = 1000 + UPLOAD_CLAIM_STALE_SECONDS - 1
        self.assertEqual(self._recover(now), [])
        self.assertEqual(self._stage(4), "업로드 진행 중")

    def test_legacy_upload_claim_without_a_timestamp_is_quarantined_at_startup(self):
        self._insert(5, "업로드 진행 중", claimed_at=None)
        self.assertEqual(self._recover(10_000), [5])
        self.assertEqual(self._stage(5), "업로드 상태 확인 필요")

    def test_recovery_never_touches_other_stages(self):
        self._insert(6, "최종컨펌 대기", claimed_at=1)
        self._insert(7, "재제작 대기", claimed_at=1)
        self._insert(8, "업로드 완료(비공개)", claimed_at=1)
        self._insert(9, "반려(수정 필요)", claimed_at=1)
        self.assertEqual(self._recover(10**9), [])
        self.assertEqual(self._stage(6), "최종컨펌 대기")
        self.assertEqual(self._stage(7), "재제작 대기")
        self.assertEqual(self._stage(8), "업로드 완료(비공개)")
        self.assertEqual(self._stage(9), "반려(수정 필요)")

    def test_recovery_is_idempotent_and_reports_each_job_once(self):
        self._insert(10, "업로드 진행 중", claimed_at=1)
        self._insert(11, "업로드 진행 중", claimed_at=2)
        self.assertEqual(sorted(self._recover(10**9)), [10, 11])
        self.assertEqual(self._recover(10**9), [])


if __name__ == "__main__":
    unittest.main()
