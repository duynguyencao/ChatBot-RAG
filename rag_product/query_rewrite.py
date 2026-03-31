"""
Query rewriting: biến câu hỏi phụ thuộc ngữ cảnh thành **một câu truy vấn độc lập** cho embedding.

Dùng khi người dùng viết "nó", "điều đó" — vector search cần chữ rõ ràng khớp tài liệu.

Chi phí: thêm **một** lần gọi LLM (Gemini) mỗi lượt nếu bật `use_rewrite`.
"""

from __future__ import annotations

import logging
import re

from google import genai

from rag_steps.config import CHAT_MODEL

logger = logging.getLogger(__name__)

# Heuristic đơn giản: nếu câu đủ dài và không chứa đại từ mơ hồ, có thể bỏ qua rewrite (tiết kiệm)
_VAGUE_PAT = re.compile(
    r"\b(nó|điều đó|cái đó|chỗ đó|trên|dưới đó|như vậy|thế nào|bao nhiêu)\b",
    re.IGNORECASE,
)


def should_rewrite_heuristic(user_message: str, has_history: bool) -> bool:
    """
    Nếu không có lịch sử — thường không cần rewrite.
    Nếu có lịch sử và câu ngắn / chứa đại từ — nên rewrite.
    (Có thể tắt heuristic và luôn gọi LLM — tùy sản phẩm.)
    """
    if not has_history:
        return False
    msg = user_message.strip()
    if len(msg) < 200 and _VAGUE_PAT.search(msg):
        return True
    if len(msg) < 40 and has_history:
        return True
    return False


def rewrite_query_for_retrieval(
    client: genai.Client,
    user_message: str,
    history: list[tuple[str, str]],
    model: str | None = None,
) -> str:
    """
    Sinh **một dòng** truy vấn tiếng Việt dùng cho semantic search (embed).

    `history`: các lượt trước (user/assistant), không bao gồm tin user hiện tại nếu bạn
    truyền riêng `user_message` — thường truyền 4–8 cặp gần nhất.
    """
    use_model = model or CHAT_MODEL
    hist_lines = []
    for role, content in history[-6:]:
        label = "Người dùng" if role == "user" else "Trợ lý"
        hist_lines.append(f"{label}: {content[:2000]}")
    hist_block = "\n".join(hist_lines) if hist_lines else "(Không có.)"

    prompt = f"""Dựa trên hội thoại và CÂU HỎI HIỆN TẠI, hãy viết MỘT câu truy vấn ngắn (một dòng) bằng tiếng Việt
để tìm kiếm đoạn văn liên quan trong tài liệu (semantic search). Câu truy vấn phải đủ cụ thể, không dùng đại từ mơ hồ như "nó", "cái đó".
Chỉ trả về câu truy vấn, không giải thích.

Hội thoại trước:
{hist_block}

CÂU HỎI HIỆN TẠI: {user_message}
"""
    try:
        response = client.models.generate_content(model=use_model, contents=prompt)
        text = (response.text or "").strip().split("\n")[0].strip()
        return text if text else user_message
    except Exception as e:
        logger.warning("Rewrite query lỗi, dùng câu gốc: %s", e)
        return user_message
