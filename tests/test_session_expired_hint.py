"""Expired login/policy: approve/reject buttons explain themselves instead of just saying 'no permission'."""
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "workspace.html").read_text(encoding="utf-8")
HINT = "로그인 또는 정책 확인이 만료되었을 수 있습니다. 새로고침해 주세요"


def test_failed_policy_load_is_tracked_and_cleared():
    assert "approvalPolicyFailed=false;" in HTML
    assert "approvalPolicyFailed=true;approvalCanReview=false;" in HTML
    assert "!!result.can_review_delegated;approvalPolicyFailed=false;" in HTML


def test_buttons_and_messages_use_the_expiry_hint():
    assert HTML.count(HINT) >= 4
    assert "approvalPolicyFailed?'" + HINT + "':'승인 권한이 없습니다'" in HTML
    assert "approvalPolicyFailed?'" + HINT + "':'반려 권한이 없습니다'" in HTML
