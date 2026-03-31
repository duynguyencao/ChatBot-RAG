"""
Multi-query: sinh nhiều truy vấn con → retrieve từng cái → gộp kết quả.

Hữu ích khi một câu hỏi gồm nhiều khía cạnh; **tăng chi phí và độ trễ** (n lần Chroma query).

Gộp chunk: khóa (doc_id, chunk_index), giữ **distance nhỏ nhất** (gần vector query nhất trong các lần thử).
"""

from __future__ import annotations

import json
import logging
from typing import Any

from google import genai

from rag_steps.config import CHAT_MODEL

logger = logging.getLogger(__name__)


def expand_queries(
    client: genai.Client,
    user_message: str,
    history: list[tuple[str, str]],
    n: int = 3,
    model: str | None = None,
) -> list[str]:
    """
    Trả về danh sách **tối đa n** câu truy vấn ngắn (JSON array trong response hoặc tách dòng).

    Luôn đảm bảo có ít nhất câu gốc (đã rewrite hoặc user) trong tập nếu model trả về rỗng.
    """
    use_model = model or CHAT_MODEL
    hist_lines = []
    for role, content in history[-4:]:
        label = "U" if role == "user" else "A"
        hist_lines.append(f"{label}: {content[:1500]}")
    hist_block = "\n".join(hist_lines)

    prompt = f"""Từ hội thoại và câu hỏi, hãy liệt kê tối đa {n} câu truy vấn ngắn (tiếng Việt) để tìm trong tài liệu,
mỗi câu một khía cạnh khác nhau nếu cần. Trả về ĐÚNG một mảng JSON, ví dụ: ["câu 1","câu 2"]

Hội thoại:
{hist_block}

Câu hỏi: {user_message}
"""
    try:
        response = client.models.generate_content(model=use_model, contents=prompt)
        raw = (response.text or "").strip()
        start = raw.find("[")
        end = raw.rfind("]")
        if start >= 0 and end > start:
            arr = json.loads(raw[start : end + 1])
            if isinstance(arr, list):
                out = [str(x).strip() for x in arr if str(x).strip()]
                return out[:n] if out else [user_message]
    except Exception as e:
        logger.warning("Multi-query expand lỗi: %s", e)
    return [user_message]


def merge_chunk_results(
    results: list[tuple[list[str], list[dict[str, Any]]]],
) -> tuple[list[str], list[dict[str, Any]]]:
    """
    Gộp nhiều lần retrieve: key = (doc_id, chunk_index), giữ distance tốt nhất (nhỏ nhất).

    Thứ tự output: sắp theo distance tăng dần.
    """
    best: dict[tuple[str, str], tuple[float, str, dict[str, Any]]] = {}
    for contexts, sources in results:
        for text, src in zip(contexts, sources, strict=True):
            did = str(src.get("doc_id") or "")
            idx = str(src.get("chunk_index") or "")
            dist = float(src.get("distance") if src.get("distance") is not None else 1e9)
            key = (did, idx)
            if key not in best or dist < best[key][0]:
                best[key] = (dist, text, src)

    sorted_items = sorted(best.values(), key=lambda x: x[0])
    contexts_out = [x[1] for x in sorted_items]
    sources_out = [x[2] for x in sorted_items]
    return contexts_out, sources_out
