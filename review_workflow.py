"""Atomic human-approved upload state transitions."""

import time

# A job in one of these stages is owned by an in-flight upload or regeneration.
UPLOAD_LOCKED_STAGES = ("업로드 진행 중", "재제작 대기")

# An upload claim older than this is treated as abandoned by a restarted app.
# Recovery never re-uploads; it only quarantines the job for operator review.
UPLOAD_CLAIM_STALE_SECONDS = 60 * 60


def claim_upload(conn, job_id, claimed_at=None):
    """Only one API/Streamlit request can claim a review-pending job."""
    stamp = int(time.time()) if claimed_at is None else int(claimed_at)
    cursor = conn.execute(
        """UPDATE pipeline_jobs
           SET stage='업로드 진행 중', upload_claimed_at=?
           WHERE id=? AND stage='최종컨펌 대기'""",
        (stamp, job_id),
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


def _row_id(row):
    try:
        return row["id"]
    except (IndexError, KeyError, TypeError):
        return row[0]


def recover_stale_uploads(conn, now=None, stale_seconds=UPLOAD_CLAIM_STALE_SECONDS):
    """Quarantine upload claims that a restarted app can no longer be holding.

    An interrupted upload may already have reached the provider, so the job is
    moved to ``업로드 상태 확인 필요`` instead of being retried: nothing is
    re-uploaded, nothing is deleted, and the approval stage is not restored.
    Rows claimed before the claim timestamp existed carry ``NULL`` and are
    recovered too, because no live process can still own them at startup.
    """
    cutoff = int(time.time() if now is None else now) - int(stale_seconds)
    cursor = conn.execute(
        """UPDATE pipeline_jobs
           SET stage='업로드 상태 확인 필요'
           WHERE stage='업로드 진행 중'
             AND (upload_claimed_at IS NULL OR upload_claimed_at <= ?)
           RETURNING id""",
        (cutoff,),
    )
    return [_row_id(row) for row in cursor.fetchall()]
