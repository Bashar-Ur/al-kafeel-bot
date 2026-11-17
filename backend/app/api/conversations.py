"""Conversation history endpoints (list, get detail, rename, delete)."""

from __future__ import annotations

from fastapi import APIRouter, Path

from app.api.deps import CurrentUserDep, DBSessionDep
from app.schemas.conversation import (
    ConversationDeleteResponse,
    ConversationDetail,
    ConversationRenameRequest,
    ConversationSummary,
)
from app.services.chat_service import (
    delete_user_conversation,
    get_user_conversation,
    list_user_conversations,
    rename_user_conversation,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get(
    "",
    response_model=list[ConversationSummary],
    summary="List all conversations belonging to the current user",
)
def list_conversations(
    current_user: CurrentUserDep,
    db: DBSessionDep,
) -> list[ConversationSummary]:
    """Return the authenticated user's conversations ordered by most recent activity."""
    conversations = list_user_conversations(db, current_user)
    return [ConversationSummary.model_validate(c) for c in conversations]


@router.get(
    "/{conversation_id}",
    response_model=ConversationDetail,
    summary="Get a single conversation with all its messages",
)
def get_conversation(
    current_user: CurrentUserDep,
    db: DBSessionDep,
    conversation_id: int = Path(..., ge=1),
) -> ConversationDetail:
    """Return a conversation and its ordered messages if owned by the current user."""
    conversation = get_user_conversation(db, current_user, conversation_id)
    return ConversationDetail.model_validate(conversation)


@router.patch(
    "/{conversation_id}",
    response_model=ConversationSummary,
    summary="Rename a conversation",
)
def rename_conversation(
    payload: ConversationRenameRequest,
    current_user: CurrentUserDep,
    db: DBSessionDep,
    conversation_id: int = Path(..., ge=1),
) -> ConversationSummary:
    """Update the title of a conversation owned by the current user."""
    conversation = rename_user_conversation(db, current_user, conversation_id, payload.title)
    return ConversationSummary.model_validate(conversation)


@router.delete(
    "/{conversation_id}",
    response_model=ConversationDeleteResponse,
    summary="Delete a conversation and all its messages",
)
def delete_conversation(
    current_user: CurrentUserDep,
    db: DBSessionDep,
    conversation_id: int = Path(..., ge=1),
) -> ConversationDeleteResponse:
    """Delete a conversation owned by the current user."""
    deleted_id = delete_user_conversation(db, current_user, conversation_id)
    return ConversationDeleteResponse(id=deleted_id, deleted=True)
