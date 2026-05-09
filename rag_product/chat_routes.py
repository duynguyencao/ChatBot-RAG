"""
Router FastAPI cho **chat đa lượt**: tạo phiên, liệt kê, đọc lịch sử, gửi tin (retrieve + sinh câu trả lời).

Tách khỏi `api.py` để file chính gọn; include bằng `app.include_router(chat_router)` trong `rag_product.api`.
"""

from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from rag_product.audit_service import log_audit_event, mask_api_key_header
from rag_product.chat_service import chat_message_to_out, run_chat_turn
from rag_product.config import get_settings, rate_limit_string
from rag_product.database import get_db
from rag_product.deps import get_gemini_api_key, get_genai_client, get_vector_store
from rag_product.limiter import limiter
from rag_product.models_chat import ChatMessage, Conversation
from rag_product.request_context import get_request_id
from rag_product.schemas_chat import (
    ConversationCreate,
    ConversationOut,
    SendMessageRequest,
    SendMessageResponse,
)

logger = logging.getLogger(__name__)

chat_router = APIRouter(prefix="/api/v1", tags=["chat"])

_CHAT_RATE = rate_limit_string(get_settings().rate_limit_chat_per_min)


@chat_router.post("/conversations", response_model=ConversationOut)
def create_conversation(
    body: ConversationCreate,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Tạo phiên hội thoại mới (UUID). `department` dùng làm filter mặc định khi retrieve
    (cùng ý nghĩa với query đơn `/api/v1/query`).
    """
    cid = str(uuid.uuid4())
    row = Conversation(
        id=cid,
        title=(body.title.strip() if body.title else None),
        department=(body.department or "").strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@chat_router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    db: Annotated[Session, Depends(get_db)],
    limit: int = 50,
):
    """Danh sách phiên gần nhất (theo `updated_at` giảm dần)."""
    stmt = (
        select(Conversation)
        .order_by(Conversation.updated_at.desc())
        .limit(max(1, min(limit, 200)))
    )
    return list(db.scalars(stmt).all())


@chat_router.get("/conversations/{conversation_id}/messages")
def get_messages(
    conversation_id: str,
    db: Annotated[Session, Depends(get_db)],
):
    """Toàn bộ tin trong phiên, thời gian tăng dần — để vẽ lại UI chat."""
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(404, "Không tìm thấy phiên hội thoại")
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at.asc())
    )
    rows = db.scalars(stmt).all()
    return [chat_message_to_out(m) for m in rows]


@chat_router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Xóa phiên và **toàn bộ tin nhắn** (SQLite `FOREIGN KEY ... ON DELETE CASCADE` khi đã bật PRAGMA).
    """
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(404, "Không tìm thấy phiên hội thoại")
    db.delete(conv)
    db.commit()
    return {"ok": True, "conversation_id": conversation_id}


@chat_router.post("/conversations/{conversation_id}/messages", response_model=SendMessageResponse)
@limiter.limit(_CHAT_RATE)
def post_message(
    request: Request,
    conversation_id: str,
    body: SendMessageRequest,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Gửi một tin user; server retrieve (rewrite / multi-query tùy body) + sinh assistant + lưu DB.

    Cần `GEMINI_API_KEY` (giống `/api/v1/query`).
    """
    if not get_gemini_api_key():
        raise HTTPException(503, "Chưa cấu hình GEMINI_API_KEY")

    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(404, "Không tìm thấy phiên hội thoại")

    client = get_genai_client()
    store = get_vector_store()
    user_msg, asst_msg = run_chat_turn(db, client, store, conv, body)
    try:
        srcs = asst_msg.sources_list()
        log_audit_event(
            db,
            kind="chat_message",
            path=str(request.url.path),
            request_id=get_request_id(),
            actor_hint=mask_api_key_header(request.headers.get("X-API-Key")),
            summary=body.content[:500],
            meta={
                "conversation_id": conversation_id,
                "assistant_message_id": asst_msg.id,
                "sources_count": len(srcs),
            },
        )
    except Exception:
        logger.warning("Ghi audit thất bại (bỏ qua)", exc_info=True)

    return SendMessageResponse(
        user_message=chat_message_to_out(user_msg),
        assistant_message=chat_message_to_out(asst_msg),
    )
