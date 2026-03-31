"""
Model ORM `Document`: một hàng = một tài liệu logic (có thể nhiều phiên bản file qua `version`).

Quan hệ với vector store (Chroma):
- Mỗi chunk trong Chroma mang metadata `doc_id` trùng `Document.id`.
- Khi soft-delete (`deleted_at`), các chunk cũ có thể vẫn nằm trong Chroma cho đến khi
  endpoint delete gọi `delete_by_doc_id`; query RAG lọc thêm theo DB để không dùng tài liệu đã xóa.

`tags_json`: lưu chuỗi JSON mảng vì SQLite không có kiểu array native — đơn giản cho MVP.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from rag_product.database import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_name: Mapped[str] = mapped_column(String(512))
    mime_type: Mapped[str] = mapped_column(String(128), default="application/octet-stream")
    # Đường dẫn tương đối từ `data/`, ví dụ: uploads/{uuid}/v1/file.pdf — indexer ghép với DATA_DIR
    storage_path: Mapped[str] = mapped_column(String(1024))
    # SHA-256 nội dung file; dùng để bỏ qua re-index khi nội dung không đổi
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    # Phục vụ filter metadata khi query Chroma (ví dụ chỉ tìm trong tài liệu phòng HR)
    department: Mapped[str] = mapped_column(String(256), default="")
    tags_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
    # Soft delete: không xóa hàng — giữ lịch sử; API list mặc định ẩn bản ghi có deleted_at
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    def tags_list(self) -> list[str]:
        """Parse `tags_json` thành list Python an toàn khi JSON hỏng."""
        try:
            data = json.loads(self.tags_json)
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []

    def set_tags(self, tags: list[str]) -> None:
        """Ghi lại mảng tag dưới dạng JSON UTF-8."""
        self.tags_json = json.dumps(tags, ensure_ascii=False)
