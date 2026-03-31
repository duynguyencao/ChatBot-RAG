"""
Tùy chọn multimodal: mô tả nội dung ảnh bằng Gemini Vision, ghép vào luồng text RAG.

Khi nào dùng:
- Slide/báo cáo nhiều hình, cần trả lời theo nội dung hình.
- Chi phí: mỗi ảnh một lần gọi `generate_content` (tính token/giá theo Google).

Cách tích hợp vào pipeline đầy đủ (chưa làm sẵn trong indexer):
- Trích ảnh từ PDF/DOCX → gọi `describe_image_bytes` → nối chuỗi mô tả vào text trước `chunk_text`.

Module tách riêng để không bắt buộc phụ thuộc khi chỉ index văn bản thuần.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from rag_steps.config import CHAT_MODEL

if TYPE_CHECKING:
    from google import genai

logger = logging.getLogger(__name__)


def describe_image_bytes(
    client: "genai.Client",
    image_bytes: bytes,
    mime_type: str = "image/png",
    model: str | None = None,
) -> str:
    """
    Gửi ảnh (bytes) + prompt tới model đa phương thức; trả về mô tả tiếng Việt ngắn.

    Dùng `types.Part.from_bytes` của SDK `google-genai` (embedding ảnh vào request).

    Returns:
        Chuỗi rỗng nếu API lỗi (log cảnh báo, không raise để pipeline text vẫn chạy).
    """
    from google.genai import types

    use_model = model or CHAT_MODEL
    part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
    prompt = (
        "Mô tả ngắn gọn nội dung hình ảnh bằng tiếng Việt, "
        "tập trung thông tin có thể dùng để trả lời câu hỏi tài liệu."
    )
    try:
        resp = client.models.generate_content(
            model=use_model,
            contents=[prompt, part],
        )
        return (resp.text or "").strip()
    except Exception as e:
        logger.warning("Vision mô tả ảnh lỗi: %s", e)
        return ""
