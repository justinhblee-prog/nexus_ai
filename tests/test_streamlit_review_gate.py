"""Contract tests for the Streamlit review surface's publishing safeguards.

`app.py` is a Streamlit script that cannot be imported as a unit under test, so
these tests pin the guarded code path in its source. The mobile/desktop Review
and Publishing workspaces call the API path in `api_server.py`, which is covered
by `tests/test_api_review_guards.py`; the local Docker runtime exposes both.
"""
from pathlib import Path
import unittest

APP_SOURCE = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")


def _block(start_marker, end_marker):
    start = APP_SOURCE.index(start_marker)
    end = APP_SOURCE.index(end_marker, start)
    return APP_SOURCE[start:end]


class StreamlitReviewGateTests(unittest.TestCase):
    def test_final_qa_runs_before_the_human_approval_reaches_the_provider(self):
        block = _block("if st.button(\"✅ 최종 컨펌 승인 및 유튜브 비공개 업로드\"", "reject_note = st.text_input")
        self.assertIn("from video_qa import validate_video", APP_SOURCE)
        self.assertIn("final_qa_gate(qa)", block)
        self.assertIn("upload.blocked_qa", block)
        # The gate, the atomic claim and only then the provider transfer.
        self.assertLess(block.index("validate_video("), block.index("claim_upload("))
        self.assertLess(block.index("claim_upload("), block.index("upload_to_youtube("))
        self.assertIn("st.stop()", block[block.index("final_qa_gate(qa)"):block.index("claim_upload(")])

    def test_upload_requires_the_explicit_private_upload_consent_checkbox(self):
        block = _block("if st.button(\"✅ 최종 컨펌 승인 및 유튜브 비공개 업로드\"", "reject_note = st.text_input")
        self.assertIn("if c1:", block)
        self.assertIn("disabled=jb[\"stage\"] != \"최종컨펌 대기\"", block)

    def test_provider_video_id_and_privacy_state_are_recorded(self):
        block = _block("if st.button(\"✅ 최종 컨펌 승인 및 유튜브 비공개 업로드\"", "reject_note = st.text_input")
        self.assertIn("evaluate_private_upload(ok, msg)", block)
        self.assertIn("upload_result_stage(ok, privacy_unverified)", block)
        self.assertIn("\"video_id\": video_id", block)
        self.assertIn("\"privacy_status\": privacy_status", block)
        self.assertIn("youtube_video_id=?, privacy_status=?", block)

    def test_script_edits_requeue_regeneration_instead_of_reapproving_the_old_video(self):
        block = _block("if st.button(\"💾 검수 내용 저장\"", "c1 = st.checkbox(")
        self.assertIn("enqueue_job_regeneration(", block)
        self.assertNotIn("stage='최종컨펌 대기'", block)
        self.assertIn("except HTTPException", block)
        self.assertIn("except ValueError", block)

    def test_delete_is_refused_while_an_upload_or_regeneration_is_in_flight(self):
        block = _block("if st.button(\"🗑️ 현재 작업 삭제\"", "with t4:")
        self.assertIn("job_deletable(jb[\"stage\"])", block)
        self.assertIn("stage NOT IN ('업로드 진행 중','재제작 대기')", block)
        self.assertIn("st.error(", block)


if __name__ == "__main__":
    unittest.main()
