"""Atomic human-approved upload state transitions."""

# A job in one of these stages is owned by an in-flight upload or regeneration.
UPLOAD_LOCKED_STAGES = ("업로드 진행 중", "재제작 대기")


def claim_upload(conn, job_id):
    """Only one API/Streamlit request can claim a review-pending job."""
    cursor = conn.execute(
        "UPDATE pipeline_jobs SET stage='업로드 진행 중' WHERE id=? AND stage='최종컨펌 대기'",
        (job_id,),
    )
    return cursor.rowcount == 1


def upload_result_stage(ok, privacy_unverified=False):
    """Map an upload outcome to its durable stage; unverified privacy always wins."""
    if privacy_unverified:
        return "업로드 상태 확인 필요"
    if ok:
        return "업로드 완료(비공개)"
    return "최종컨펌 대기"


def job_deletable(stage):
    """Jobs mid-upload or mid-regeneration must survive a delete request."""
    return stage not in UPLOAD_LOCKED_STAGES


def final_qa_gate(qa):
    """A final pre-upload QA result allows upload only when it passed explicitly."""
    return isinstance(qa, dict) and qa.get("ok") is True
