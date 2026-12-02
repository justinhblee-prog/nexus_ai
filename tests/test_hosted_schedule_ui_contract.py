import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace.html"


class HostedScheduleUiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = WORKSPACE.read_text(encoding="utf-8")

    def test_publishing_view_exposes_schedule_create_and_list_controls(self):
        self.assertIn('id="schedule-form"', self.html)
        self.assertIn('id="schedule-job"', self.html)
        self.assertIn('id="schedule-at"', self.html)
        self.assertIn('id="schedule-list"', self.html)
        self.assertIn('/schedules', self.html)

    def test_schedule_creation_only_offers_approved_private_jobs(self):
        self.assertIn("j.stage==='approved'&&j.approval_status==='approved'&&j.privacy_status==='private'", self.html)
        self.assertIn("['owner','admin'].includes(active.member_role)", self.html)

    def test_reschedule_and_cancel_controls_call_the_hosted_api(self):
        self.assertIn("data-reschedule", self.html)
        self.assertIn("data-cancel-schedule", self.html)
        self.assertIn("method:'PATCH'", self.html)
        self.assertIn("method:'DELETE'", self.html)

    def test_execution_lifecycle_is_visible_and_claimed_schedules_are_not_editable(self):
        self.assertIn("s.execution_status||'pending'", self.html)
        self.assertIn("execution==='claimed'?'실행 중'", self.html)
        self.assertIn("editable=activeSchedule&&execution==='pending'", self.html)
        self.assertIn("cancellable=activeSchedule&&['pending','failed'].includes(execution)", self.html)

    def test_ui_explicitly_discloses_that_schedule_execution_is_disabled(self):
        self.assertIn("실제 자동 업로드는 아직 비활성화되어 있습니다", self.html)
        self.assertIn("자동 업로드는 실행되지 않습니다", self.html)
        self.assertNotIn("예약 API 미구현", self.html)


if __name__ == "__main__":
    unittest.main()
