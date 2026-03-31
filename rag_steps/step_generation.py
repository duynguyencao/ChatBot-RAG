"""
Bước 6 — Sinh câu trả lời (generation): gọi LLM với prompt chứa các đoạn đã retrieve.

RAG “neo” câu trả lời vào trích đoạn; prompt yêu cầu không bịa khi thiếu ngữ cảnh.
"""

from __future__ import annotations

from google import genai

from rag_steps.config import CHAT_MODEL


def answer_with_context(client: genai.Client, question: str, contexts: list[str]) -> str:
    """
    Gọi model chat Gemini với ngữ cảnh (đoạn đánh số) + câu hỏi.

    Một số trường hợp (chặn nội dung, lỗi) response.text có thể None.
    """
    ctx_block = "\n\n---\n\n".join(f"[Đoạn {i+1}]\n{c}" for i, c in enumerate(contexts))
    prompt = f"""Bạn là trợ lý trả lời CHỈ dựa trên các đoạn ngữ cảnh bên dưới.
Nếu ngữ cảnh không đủ để trả lời, hãy nói rõ là không tìm thấy trong tài liệu.
Trả lời bằng tiếng Việt, ngắn gọn và đúng trọng tâm.

NGỮ CẢNH:
{ctx_block}

CÂU HỎI: {question}
"""
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
    )
    if response.text:
        return response.text
    return "(Không có nội dung trả về từ model.)"


def answer_with_context_and_history(
    client: genai.Client,
    question: str,
    contexts: list[str],
    history: list[tuple[str, str]],
) -> str:
    """
    Giống `answer_with_context` nhưng thêm vài lượt hội thoại gần (role, nội dung).

    `history`: ví dụ [("user", "..."), ("assistant", "...")] — giúp câu trả lời mạch lạc
    khi người dùng hỏi tiếp; vẫn **bắt buộc** dựa trên NGỮ CẢNH tài liệu để không bịa số liệu.
    """
    ctx_block = "\n\n---\n\n".join(f"[Đoạn {i+1}]\n{c}" for i, c in enumerate(contexts))
    hist_lines: list[str] = []
    for role, content in history[-8:]:  # tránh prompt quá dài
        r = "Người dùng" if role == "user" else "Trợ lý"
        hist_lines.append(f"{r}: {content}")
    hist_block = "\n".join(hist_lines) if hist_lines else "(Chưa có hội thoại trước.)"

    prompt = f"""Bạn là trợ lý trả lời CHỈ dựa trên các đoạn tài liệu (NGỮ CẢNH) bên dưới.
Nếu ngữ cảnh không đủ, hãy nói rõ là không tìm thấy trong tài liệu.
Có thể tham chiếu ngắn tới hội thoại gần đây để đồng nhất ngữ nghĩa, nhưng không được bịa thông tin không có trong NGỮ CẢNH tài liệu.
Trả lời bằng tiếng Việt, ngắn gọn và đúng trọng tâm.

HỘI THOẠI GẦN ĐÂY (tham khảo, không thay thế tài liệu):
{hist_block}

NGỮ CẢNH TÀI LIỆU:
{ctx_block}

CÂU HỎI HIỆN TẠI: {question}
"""
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
    )
    if response.text:
        return response.text
    return "(Không có nội dung trả về từ model.)"
