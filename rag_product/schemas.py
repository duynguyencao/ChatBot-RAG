"""
Schema Pydantic cho request/response HTTP — tách khỏi ORM để:
- OpenAPI/Swagger sinh mô tả rõ ràng
- Validate đầu vào (độ dài câu hỏi, top_k trong khoảng hợp lệ)
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    """Metadata tài liệu trả về client sau upload/list/get."""

    id: str
    source_name: str
    mime_type: str
    version: int
    department: str
    tags: list[str] = Field(default_factory=list)
    content_hash: str | None = None
    storage_path: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    deleted: bool = False

    class Config:
        from_attributes = True


class IndexResult(BaseModel):
    """Kết quả bước index/re-index: trạng thái + số chunk + thông điệp (lỗi hoặc skipped)."""

    status: str
    chunks: int = 0
    message: str = ""


class QueryRequest(BaseModel):
    """Body POST /api/v1/query."""

    question: str = Field(..., min_length=1, description="Câu hỏi tiếng Việt hoặc Anh")
    top_k: int = Field(
        5,
        ge=1,
        le=50,
        description="Số đoạn lấy từ Chroma trước khi đưa vào LLM",
    )
    department: str | None = Field(
        None,
        description="Nếu có — chỉ retrieve chunk có metadata department khớp (metadata lưu khi index)",
    )


class QueryResponse(BaseModel):
    """Câu trả lời + danh sách nguồn (chunk) để hiển thị trích dẫn."""

    answer: str
    sources: list[dict[str, str | int | float | None]]
