from pathlib import Path
import unittest


class StreamlitUploadReconciliationUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")

    def test_uncertain_upload_panel_requires_explicit_studio_confirmation(self):
        self.assertIn("YouTube Studio에서 업로드 확인", self.source)
        self.assertIn("확인 결과 안전하게 기록하기", self.source)
        self.assertIn("YouTube Studio에서 해당 영상과 공개 범위를 직접 확인했습니다.", self.source)
        self.assertIn("reconcile_upload(int(jb[\"id\"]), request)", self.source)

    def test_reconciliation_ui_never_invokes_upload_action(self):
        panel = self.source.split("if jb[\"stage\"] == \"업로드 상태 확인 필요\":", 1)[1]
        panel = panel.split("if st.button(\"✅ 최종 컨펌 승인", 1)[0]
        self.assertNotIn("approve_job(", panel)
        self.assertNotIn("upload_to_youtube(", panel)
        self.assertIn("reconciliation_outcome", panel)
        self.assertIn("reconciliation_privacy", panel)


if __name__ == "__main__":
    unittest.main()
