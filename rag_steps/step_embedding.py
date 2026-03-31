"""
Bước 3 — Embedding tài liệu (indexing): nhúng từng đoạn thành vector.
Bước 4 — Embedding câu hỏi: cùng model nhưng task_type khác (QUESTION_ANSWERING).

Dùng API Gemini embed_content; RETRIEVAL_DOCUMENT cho đoạn cần tìm lại,
QUESTION_ANSWERING cho câu hỏi người dùng (theo khuyến nghị Gemini cho RAG/Q&A).
"""

from __future__ import annotations

from google import genai
from google.genai import types

from rag_steps.config import EMBED_MODEL


def embed_documents(client: genai.Client, texts: list[str], batch_size: int = 64) -> list[list[float]]:
    """
    Nhúng (embed) từng đoạn tài liệu thành vector.

    embed_content có thể nhận nhiều chuỗi trong một lần gọi; ta chia batch để
    tránh payload quá lớn và giảm số round-trip tới API.

    Trả về: list vector cùng thứ tự với list `texts` (bắt buộc để retrieve đúng đoạn).
    """
    out: list[list[float]] = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        result = client.models.embed_content(
            model=EMBED_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
        )
        # Mỗi phần tử trong result.embeddings tương ứng một phần tử trong batch;
        # .values là danh sách số thực (vector).
        for emb in result.embeddings:
            out.append(list(emb.values))
    return out


def embed_question(client: genai.Client, question: str) -> list[float]:
    """
    Embedding cho câu hỏi — cùng EMBED_MODEL nhưng task khác với tài liệu.

    task_type=QUESTION_ANSWERING tối ưu cho mẫu “câu hỏi” trong Q&A.
    """
    result = client.models.embed_content(
        model=EMBED_MODEL,
        contents=[question],
        config=types.EmbedContentConfig(task_type="QUESTION_ANSWERING"),
    )
    return list(result.embeddings[0].values)
