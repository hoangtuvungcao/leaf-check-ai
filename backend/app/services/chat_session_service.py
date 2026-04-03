from __future__ import annotations

"""Quan ly session chatbot phia server va compaction lich su."""

import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import cai_dat
from app.models.chat import ChatMessage, ChatSession
from app.utils.time_utils import utc_now


class ChatSessionService:
    def get_or_create_session(
        self,
        db: Session,
        *,
        session_id: str | None,
        user_id: int | None,
    ) -> ChatSession:
        session = None
        if session_id:
            session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
        if session is None:
            session = ChatSession(
                id=uuid.uuid4().hex,
                user_id=user_id,
                title="Phiên chat chẩn đoán cây trồng",
                status="active",
            )
            db.add(session)
            db.commit()
            db.refresh(session)
        elif user_id and session.user_id is None:
            session.user_id = user_id
            db.commit()
            db.refresh(session)
        return session

    def add_message(
        self,
        db: Session,
        *,
        session: ChatSession,
        role: str,
        content: str,
        message_type: str = "text",
        image_label: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ChatMessage:
        message = ChatMessage(
            session_id=session.id,
            role=role,
            message_type=message_type,
            content=content,
            image_label=image_label,
            metadata_json=json.dumps(metadata, ensure_ascii=False) if metadata else None,
        )
        db.add(message)
        now = utc_now()
        if role == "user":
            session.last_user_message_at = now
        else:
            session.last_model_message_at = now
        db.commit()
        db.refresh(message)
        self.compact_session(db, session)
        return message

    def update_message_metadata(
        self,
        db: Session,
        *,
        message: ChatMessage,
        metadata: dict[str, Any] | None,
    ) -> ChatMessage:
        message.metadata_json = json.dumps(metadata, ensure_ascii=False) if metadata else None
        db.commit()
        db.refresh(message)
        return message

    def get_recent_messages(self, db: Session, session: ChatSession) -> list[ChatMessage]:
        return (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.id.asc())
            .all()
        )

    def compact_session(self, db: Session, session: ChatSession) -> None:
        messages = self.get_recent_messages(db, session)
        max_messages = max(4, cai_dat.CHAT_SESSION_MAX_MESSAGES)
        keep_recent = max(4, cai_dat.CHAT_SESSION_COMPACTION_KEEP_RECENT)
        if len(messages) <= max_messages:
            return

        old_messages = messages[:-keep_recent]
        recent_messages = messages[-keep_recent:]
        summary_lines = []
        for message in old_messages[-(max_messages - keep_recent):]:
            prefix = "Người dùng" if message.role == "user" else "AI"
            compact = " ".join((message.content or "").split())
            summary_lines.append(f"- {prefix}: {compact[:180]}")
        session.summary = "\n".join(summary_lines)[: cai_dat.CHAT_SESSION_SUMMARY_MAX_CHARS]
        for message in old_messages:
            db.delete(message)
        db.commit()
        db.refresh(session)

    def build_history_payload(self, db: Session, session: ChatSession) -> list[dict[str, Any]]:
        payload: list[dict[str, Any]] = []
        if session.summary:
            payload.append(
                {
                    "role": "system",
                    "parts": [{"text": f"Tóm tắt lịch sử hội thoại trước đó:\n{session.summary}"}],
                }
            )
        for message in self.get_recent_messages(db, session):
            payload.append(
                {
                    "role": "user" if message.role == "user" else "model",
                    "parts": [{"text": message.content}],
                }
            )
        return payload

    def set_session_evidence(self, db: Session, session: ChatSession, evidence: list[dict[str, Any]]) -> None:
        session.evidence_json = json.dumps(evidence, ensure_ascii=False)
        db.commit()


chat_session_service = ChatSessionService()
