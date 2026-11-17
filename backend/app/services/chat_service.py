"""Service layer for guest chat, authenticated chat, conversations, and feedback."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Iterator

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.conversation import Conversation
from app.models.feedback import Feedback
from app.models.message import Message
from app.models.user import User
from app.schemas.chat import AuthenticatedChatRequest, GuestChatRequest
from app.schemas.feedback import FeedbackCreateRequest
from app.services.rag.pipeline import AnswerSources, answer_stream

_DEFAULT_CONVERSATION_TITLE = "محادثة جديدة"
_MAX_AUTO_TITLE_LEN = 60
_WHITESPACE_RE = re.compile(r"\s+")


def generate_conversation_title(first_message: str) -> str:
    """Auto-generate a concise conversation title from the first user message."""
    cleaned = _WHITESPACE_RE.sub(" ", first_message).strip()
    if not cleaned:
        return _DEFAULT_CONVERSATION_TITLE
    if len(cleaned) <= _MAX_AUTO_TITLE_LEN:
        return cleaned
    return cleaned[: _MAX_AUTO_TITLE_LEN - 1].rstrip() + "…"


def format_sse(data: dict[str, Any], event: str | None = None) -> str:
    """Serialize a dictionary as a UTF-8 Server-Sent Event frame."""
    payload = json.dumps(data, ensure_ascii=False)
    if event:
        return f"event: {event}\ndata: {payload}\n\n"
    return f"data: {payload}\n\n"


def stream_guest_chat(payload: GuestChatRequest) -> Iterator[str]:
    """Stream an SSE answer for a guest user without touching the database.

    Yields ``event: token`` frames for each text chunk, ending with a final
    ``event: sources`` frame carrying the retrieved FAQ sources.
    """
    history_dicts = [
        {"role": turn.role, "content": turn.content}
        for turn in payload.history
    ]

    sources_list: list[dict[str, str]] = []
    for item in answer_stream(payload.question, history_dicts):
        if isinstance(item, AnswerSources):
            sources_list = [
                {"id": s.id, "question": s.question, "category": s.category}
                for s in item.sources
            ]
        else:
            yield format_sse({"type": "token", "content": item}, event="token")

    yield format_sse(
        {"type": "sources", "sources": sources_list},
        event="sources",
    )


def prepare_authenticated_conversation(
    db: Session,
    user: User,
    payload: AuthenticatedChatRequest,
) -> tuple[Conversation, list[dict[str, str]]]:
    """Resolve an existing conversation (checking ownership) or create a new one.

    Returns ``(conversation, prior_history_for_rag)``.
    """
    if payload.conversation_id is None:
        title = generate_conversation_title(payload.question)
        conversation = Conversation(user_id=user.id, title=title)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation, []

    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == payload.conversation_id,
            Conversation.user_id == user.id,
        )
    )
    conversation = db.scalar(stmt)
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    # Filter history to substantive assistant turns that had sources (or user questions paired with them)
    prior_messages = list(conversation.messages)

    if payload.regenerate:
        # Drop trailing assistant answer(s) so the last stored user message is answered again.
        while prior_messages and prior_messages[-1].role == "assistant":
            db.delete(prior_messages.pop())
        if not prior_messages or prior_messages[-1].role != "user":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nothing to regenerate in this conversation",
            )
        db.commit()
        db.refresh(conversation)

    if not prior_messages and conversation.title == _DEFAULT_CONVERSATION_TITLE:
        conversation.title = generate_conversation_title(payload.question)
        db.commit()
        db.refresh(conversation)

    rag_history: list[dict[str, str]] = []
    i = 0
    while i < len(prior_messages):
        msg = prior_messages[i]
        if (
            msg.role == "user"
            and i + 1 < len(prior_messages)
            and prior_messages[i + 1].role == "assistant"
        ):
            asst_msg = prior_messages[i + 1]
            if asst_msg.sources:
                rag_history.append({"role": "user", "content": msg.content})
                rag_history.append({"role": "assistant", "content": asst_msg.content})
            i += 2
        else:
            i += 1

    return conversation, rag_history


def stream_authenticated_chat(
    db: Session,
    conversation: Conversation,
    question: str,
    rag_history: list[dict[str, str]],
    persist_user_message: bool = True,
) -> Iterator[str]:
    """Stream an SSE answer for an authenticated user and persist messages + sources.

    Stores the user message and the assistant message (with ``sources``) in SQL,
    and finishes with a final ``event: sources`` frame carrying ``sources``,
    ``conversation_id``, ``title``, ``user_message_id``, and ``assistant_message_id``.
    When ``persist_user_message`` is False (regenerate), the last stored user
    message is reused instead of inserting a duplicate.
    """
    # 1. Persist (or reuse) the user message
    if persist_user_message:
        user_msg = Message(
            conversation_id=conversation.id,
            role="user",
            content=question,
            sources=None,
        )
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)
    else:
        user_msg = db.scalar(
            select(Message)
            .where(Message.conversation_id == conversation.id, Message.role == "user")
            .order_by(Message.created_at.desc(), Message.id.desc())
        )
        if user_msg is None:  # pragma: no cover - guarded in prepare step
            return
        question = user_msg.content

    # 2. Stream tokens from RAG pipeline
    tokens: list[str] = []
    sources_list: list[dict[str, str]] = []

    for item in answer_stream(question, rag_history):
        if isinstance(item, AnswerSources):
            sources_list = [
                {"id": s.id, "question": s.question, "category": s.category}
                for s in item.sources
            ]
        else:
            tokens.append(item)
            yield format_sse({"type": "token", "content": item}, event="token")

    full_answer = "".join(tokens)

    # 3. Persist assistant message with sources and bump conversation updated_at
    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=full_answer,
        sources=sources_list,
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    # 4. Emit final SSE event carrying sources and persistence metadata
    yield format_sse(
        {
            "type": "sources",
            "sources": sources_list,
            "conversation_id": conversation.id,
            "title": conversation.title,
            "user_message_id": user_msg.id,
            "assistant_message_id": assistant_msg.id,
        },
        event="sources",
    )


def list_user_conversations(db: Session, user: User) -> list[Conversation]:
    """Return all conversations owned by ``user``, newest activity first."""
    stmt = (
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_user_conversation(db: Session, user: User, conversation_id: int) -> Conversation:
    """Return a single conversation with ordered messages, enforcing ownership."""
    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
    )
    conversation = db.scalar(stmt)
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )
    return conversation


def rename_user_conversation(
    db: Session,
    user: User,
    conversation_id: int,
    new_title: str,
) -> Conversation:
    """Rename a conversation owned by ``user``."""
    conversation = get_user_conversation(db, user, conversation_id)
    conversation.title = new_title
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conversation)
    return conversation


def delete_user_conversation(db: Session, user: User, conversation_id: int) -> int:
    """Delete a conversation owned by ``user`` (cascading to messages and feedback)."""
    conversation = get_user_conversation(db, user, conversation_id)
    deleted_id = conversation.id
    db.delete(conversation)
    db.commit()
    return deleted_id


def submit_message_feedback(
    db: Session,
    user: User,
    payload: FeedbackCreateRequest,
) -> Feedback:
    """Record thumbs-up/down feedback on an assistant message owned by ``user``."""
    stmt = (
        select(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(
            Message.id == payload.message_id,
            Conversation.user_id == user.id,
        )
    )
    message = db.scalar(stmt)
    if message is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found",
        )

    if message.role != "assistant":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Feedback can only be submitted for assistant messages",
        )

    feedback = Feedback(
        message_id=message.id,
        rating=payload.rating,
        comment=payload.comment,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return feedback
