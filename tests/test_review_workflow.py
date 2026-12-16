import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from review_workflow import (
    claim_upload,
    final_qa_gate,
    job_deletable,
    upload_result_stage,
)


class ReviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, "studio.db")
        conn = sqlite3.connect(self.path)
        conn.execute("CREATE TABLE pipeline_jobs(id INTEGER PRIMARY KEY, stage TEXT NOT NULL)")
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


if __name__ == "__main__":
    unittest.main()
