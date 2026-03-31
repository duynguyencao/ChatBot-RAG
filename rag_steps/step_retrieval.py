"""
Bước 5 — Truy vấn (retrieval): so khớp vector câu hỏi với vector từng chunk,
lấy top-k đoạn có độ tương đồng cosinus cao nhất.

Lưu trữ trong RAM (danh sách Python). Với triệu đoạn, cần vector DB và ANN.
"""

from __future__ import annotations

import numpy as np


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """
    Độ tương đồng cosinus giữa hai vector embedding.

    Giá trị trong khoảng [-1, 1]; càng gần 1 càng “giống nghĩa”. Tránh chia cho 0
    nếu vector lỗi toàn số 0.
    """
    va = np.array(a, dtype=np.float64)
    vb = np.array(b, dtype=np.float64)
    denom = np.linalg.norm(va) * np.linalg.norm(vb)
    if denom == 0:
        return 0.0
    return float(np.dot(va, vb) / denom)


def retrieve_top_k(
    question_vec: list[float],
    chunk_texts: list[str],
    chunk_vecs: list[list[float]],
    k: int = 4,
) -> list[tuple[float, str]]:
    """
    Tìm k đoạn văn có vector gần vector câu hỏi nhất.

    Trả về: danh sách (điểm cosine, nội dung đoạn), sắp xếp điểm giảm dần.
    """
    scores: list[tuple[float, str]] = []
    for text, vec in zip(chunk_texts, chunk_vecs, strict=True):
        scores.append((cosine_similarity(question_vec, vec), text))
    scores.sort(key=lambda x: x[0], reverse=True)
    return scores[:k]
