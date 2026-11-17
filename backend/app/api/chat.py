"""Chat endpoints (Server-Sent Events streaming) for guest and authenticated users."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUserDep, DBSessionDep
from app.schemas.chat import AuthenticatedChatRequest, GuestChatRequest
from app.services.chat_service import (
    prepare_authenticated_conversation,
    stream_authenticated_chat,
    stream_guest_chat,
)

router = APIRouter(prefix="/chat", tags=["chat"])

_SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


@router.post(
    "/guest",
    summary="Stateless guest chat (SSE stream, zero database writes)",
    response_description="Server-Sent Events stream of answer tokens ending with sources",
)
def chat_guest(payload: GuestChatRequest) -> StreamingResponse:
    """Stream an answer to a guest user using client-supplied history. Nothing is stored in SQL."""
    return StreamingResponse(
        stream_guest_chat(payload),
        media_type="text/event-stream; charset=utf-8",
        headers=_SSE_HEADERS,
    )


@router.post(
    "",
    summary="Authenticated student chat (SSE stream, persists conversation & messages)",
    response_description="Server-Sent Events stream of answer tokens ending with sources and IDs",
)
def chat_authenticated(
    payload: AuthenticatedChatRequest,
    current_user: CurrentUserDep,
    db: DBSessionDep,
) -> StreamingResponse:
    """Stream an answer for an authenticated student, auto-creating/updating the conversation."""
    conversation, rag_history = prepare_authenticated_conversation(db, current_user, payload)
    return StreamingResponse(
        stream_authenticated_chat(
            db=db,
            conversation=conversation,
            question=payload.question,
            rag_history=rag_history,
            persist_user_message=not payload.regenerate,
        ),
        media_type="text/event-stream; charset=utf-8",
        headers=_SSE_HEADERS,
    )
