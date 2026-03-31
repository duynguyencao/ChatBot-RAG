"""
Logic retrieve dùng chung: embed câu hỏi (hoặc câu đã rewrite) → Chroma → lọc doc còn hiệu lực.

Tách khỏi `api.py` để endpoint `/query` và chat đa lượt gọi cùng một hàm, tránh lệch hành vi.
"""

from __future__ import annotations

from google import genai
from sqlalchemy import select
from sqlalchemy.orm import Session

from rag_product.chroma_store import ChromaVectorStore
from rag_product.models_sql import Document
from rag_steps.step_embedding import embed_question


def retrieve_contexts_for_rag(
    db: Session,
    client: genai.Client,
    store: ChromaVectorStore,
    question_for_embedding: str,
    top_k: int,
    department: str | None,
) -> tuple[list[str], list[dict]]:
    """
    Trả về (danh sách nội dung chunk, danh sách metadata nguồn cho UI).

    `question_for_embedding`: thường là câu đã **rewrite** nếu bật rewrite; không thì câu gốc.
    """
    qvec = embed_question(client, question_for_embedding)
    where: dict | None = None
    if department and department.strip():
        where = {"department": department.strip()}

    docs, dists, metas = store.query(
        query_embedding=qvec,
        top_k=top_k,
        where=where,
    )

    valid_ids = set(
        db.scalars(select(Document.id).where(Document.deleted_at.is_(None))).all()
    )

    contexts: list[str] = []
    sources: list[dict] = []
    for text, dist, meta in zip(docs, dists, metas, strict=True):
        did = (meta or {}).get("doc_id")
        if did and did not in valid_ids:
            continue
        contexts.append(text)
        sources.append(
            {
                "doc_id": did,
                "chunk_index": (meta or {}).get("chunk_index"),
                "source_name": (meta or {}).get("source_name"),
                "distance": dist,
            }
        )
    return contexts, sources
