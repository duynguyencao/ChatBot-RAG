"""
Schema Pydantic cho API **chat đa lượt** (phiên hội thoại + tin nhắn + nguồn).

Tách file riêng khỏi `schemas.py` để giữ module document/query gọn và dễ đọc OpenAPI.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    """Body tạo phiên mới (tiêu đề tùy chọn — có thể gán sau từ câu hỏi đầu)."""

    title: str | None = Field(None, max_length=512)
    department: str = Field(
        "",
        description="Lọc retrieve mặc định (metadata `department` khi index), rỗng = không lọc",
    )


class ConversationOut(BaseModel):
    """Một phiên hội thoại (danh sách sidebar / audit)."""

    id: str
    title: str | None
    department: str
    created_at: datetime | None
    updated_at: datetime | None

    class Config:
        from_attributes = True


class ChatMessageOut(BaseModel):
    """Một tin (user hoặc assistant) kèm nguồn nếu là assistant."""

    id: str
    role: str
    content: str
    sources: list[dict] = Field(default_factory=list)
    retrieval_query: str | None = None
    created_at: datetime | None

    class Config:
        from_attributes = True


class SendMessageRequest(BaseModel):
    """Body gửi tin user trong một phiên — backend sẽ retrieve + sinh assistant."""

    content: str = Field(..., min_length=1, description="Nội dung câu hỏi / tin nhắn")
    top_k: int = Field(5, ge=1, le=50)
    use_rewrite: bool = Field(
        True,
        description="Nếu true: có thể gọi LLM để viết lại câu truy vấn khi phụ thuộc ngữ cảnh (heuristic).",
    )
    use_multi_query: bool = Field(
        False,
        description="Nếu true: sinh vài truy vấn con, retrieve từng cái rồi gộp (tốn hơn).",
    )


class SendMessageResponse(BaseModel):
    """Hai bản ghi vừa tạo: tin user + tin assistant (có sources)."""

    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
