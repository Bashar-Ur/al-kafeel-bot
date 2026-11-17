"""Feedback endpoint for rating assistant messages (thumbs up/down)."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import CurrentUserDep, DBSessionDep
from app.schemas.feedback import FeedbackCreateRequest, FeedbackRead
from app.services.chat_service import submit_message_feedback

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post(
    "",
    response_model=FeedbackRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit thumbs-up or thumbs-down feedback on an assistant message",
)
def create_feedback(
    payload: FeedbackCreateRequest,
    current_user: CurrentUserDep,
    db: DBSessionDep,
) -> FeedbackRead:
    """Store a student's rating ('up' or 'down') and optional comment for an assistant reply."""
    feedback = submit_message_feedback(db, current_user, payload)
    return FeedbackRead.model_validate(feedback)
