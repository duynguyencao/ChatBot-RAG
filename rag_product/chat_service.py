"""
Orchestration cho **một lượt chat**: đọc lịch sử → (tuỳ chọn) rewrite / multi-query → retrieve → sinh câu trả lời → lưu DB.

Chi tiết thiết kế: `docs/04-trai-nghiem-rag-chat-va-session.md` và `docs/05-rag-chat-ui-va-api.md`.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from google import genai
from sqlalchemy import select
from sqlalchemy.orm import Session

from rag_product.chroma_store import ChromaVectorStore
from rag_product.models_chat import ChatMessage, Conversation
from rag_product.multi_query import expand_queries, merge_chunk_results
from rag_product.query_rewrite import rewrite_query_for_retrieval, should_rewrite_heuristic
from rag_product.retrieval_core import retrieve_contexts_for_rag
from rag_product.schemas_chat import ChatMessageOut, SendMessageRequest
from rag_steps.step_generation import answer_with_context_and_history

logger = logging.getLogger(__name__)

# Số cặp user/assistant gần nhất đưa vào prompt generation + rewrite (giới hạn chi phí).
_MAX_HISTORY_PAIRS = 8


def chat_message_to_out(msg: ChatMessage) -> ChatMessageOut:
    """ORM → schema JSON (sources từ `sources_json`)."""
    return ChatMessageOut(
        id=msg.id,
        role=msg.role,
        content=msg.content,
        sources=msg.sources_list(),
        retrieval_query=msg.retrieval_query,
        created_at=msg.created_at,
    )


def load_history_tuples(db: Session, conversation_id: str) -> list[tuple[str, str]]:
    """
    Lấy tin nhắn theo thời gian tăng dần, chỉ các cặp user→assistant hoàn chỉnh
    (tin user cuối chưa có assistant tương ứng thì **không** đưa vào history cho retrieve).
    """
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at.asc())
    )
    rows = db.scalars(stmt).all()
    pairs: list[tuple[str, str]] = []
    pending_user: str | None = None
    for m in rows:
        if m.role == "user":
            pending_user = m.content
        elif m.role == "assistant" and pending_user is not None:
            pairs.append((pending_user, m.content))
            pending_user = None
    return pairs[-_MAX_HISTORY_PAIRS:]


def _resolve_retrieval_query(
    client: genai.Client,
    user_content: str,
    history: list[tuple[str, str]],
    use_rewrite: bool,
) -> tuple[str, str]:
    """
    Trả về (câu đưa vào embedding, chuỗi lưu `retrieval_query` để debug).

    - Nếu không bật rewrite hoặc heuristic nói không cần: embedding = câu user.
    - Nếu rewrite: gọi LLM một lần để có câu đứng một mình (không đại từ mơ hồ).
    """
    if not use_rewrite or not should_rewrite_heuristic(user_content, bool(history)):
        return user_content, user_content
    rewritten = rewrite_query_for_retrieval(client, user_content, history)
    return rewritten, rewritten


def _retrieve_for_turn(
    db: Session,
    client: genai.Client,
    store: ChromaVectorStore,
    department: str,
    retrieval_seed: str,
    user_content: str,
    history: list[tuple[str, str]],
    top_k: int,
    use_multi_query: bool,
) -> tuple[list[str], list[dict], str]:
    """
    Một lần retrieve hoặc multi-query rồi merge.

    Trả về (contexts, sources, retrieval_query_stored) — chuỗi lưu DB có thể là JSON array
    nếu multi-query để tiện đọc log.
    """
    dept = department.strip() or None

    if not use_multi_query:
        ctx, src = retrieve_contexts_for_rag(
            db, client, store, retrieval_seed, top_k, dept
        )
        return ctx, src, retrieval_seed

    # Multi-query: sinh vài câu từ cùng “hạt giống” (đã rewrite nếu có).
    queries = expand_queries(client, retrieval_seed, history, n=3)
    nq = max(1, len(queries))
    # Chia top_k cho các truy vấn để tổng chi phí Chroma ~ tương đương một lần query lớn.
    sub_k = max(2, min(top_k, top_k // nq + 2))
    results: list[tuple[list[str], list[dict]]] = []
    for q in queries:
        c, s = retrieve_contexts_for_rag(db, client, store, q, sub_k, dept)
        if c:
            results.append((c, s))
    if not results:
        return [], [], json.dumps(queries, ensure_ascii=False)
    merged_ctx, merged_src = merge_chunk_results(results)
    return merged_ctx[:top_k], merged_src[:top_k], json.dumps(queries, ensure_ascii=False)


def append_user_and_assistant(
    db: Session,
    conversation_id: str,
    user_content: str,
    answer: str,
    sources: list[dict],
    retrieval_query_stored: str | None,
) -> tuple[ChatMessage, ChatMessage]:
    """Tạo hai UUID, ghi user rồi assistant, cập nhật `conversation.updated_at`."""
    uid = str(uuid.uuid4())
    aid = str(uuid.uuid4())
    user_msg = ChatMessage(
        id=uid,
        conversation_id=conversation_id,
        role="user",
        content=user_content,
    )
    asst_msg = ChatMessage(
        id=aid,
        conversation_id=conversation_id,
        role="assistant",
        content=answer,
    )
    asst_msg.set_sources(sources)
    asst_msg.retrieval_query = retrieval_query_stored

    conv = db.get(Conversation, conversation_id)
    if conv:
        conv.updated_at = datetime.now(timezone.utc)
        # Tiêu đề mặc định từ vài chữ đầu câu hỏi đầu tiên (nếu chưa có).
        if not (conv.title and conv.title.strip()):
            conv.title = (user_content.strip()[:80] + ("…" if len(user_content) > 80 else "")) or None
        db.add(conv)

    db.add(user_msg)
    db.add(asst_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(asst_msg)
    return user_msg, asst_msg


def run_chat_turn(
    db: Session,
    client: genai.Client,
    store: ChromaVectorStore,
    conversation: Conversation,
    body: SendMessageRequest,
) -> tuple[ChatMessage, ChatMessage]:
    """
    Luồng đầy đủ một lượt: history → rewrite seed → retrieve → `answer_with_context_and_history` → lưu.
    """
    history = load_history_tuples(db, conversation.id)

    embedding_seed, rq_single = _resolve_retrieval_query(
        client, body.content, history, body.use_rewrite
    )

    contexts, sources, rq_merged = _retrieve_for_turn(
        db,
        client,
        store,
        conversation.department,
        embedding_seed,
        body.content,
        history,
        body.top_k,
        body.use_multi_query,
    )

    # Chuỗi lưu DB: multi-query đã là JSON trong rq_merged; đơn truy vấn dùng rq_single (trùng embedding_seed khi không multi).
    retrieval_stored = rq_merged if body.use_multi_query else rq_single

    if not contexts:
        raise HTTPException(
            404,
            "Không tìm thấy đoạn tài liệu phù hợp (kho trống, lọc department, hoặc cần đổi câu hỏi).",
        )

    answer = answer_with_context_and_history(
        client, body.content, contexts, history
    )

    return append_user_and_assistant(
        db,
        conversation.id,
        body.content,
        answer,
        sources,
        retrieval_stored,
    )
