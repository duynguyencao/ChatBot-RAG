"""
Sự kiện audit (tuỳ chọn) — ghi **ai / hành động gì / tóm tắt** khi `AUDIT_ENABLED=true`.

Không lưu toàn bộ câu trả lời LLM theo mặc định (giảm PII); chỉ snippet + meta (doc_id, conversation_id).
Chi tiết compliance: `docs/07-bao-mat-da-nguoi-dung-va-audit.md`.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from rag_product.database import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    # ví dụ: rag_query | chat_message | document_upload | document_delete
    kind: Mapped[str] = mapped_column(String(64), index=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    actor_hint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    path: Mapped[str] = mapped_column(String(512))
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    def set_meta(self, data: dict[str, Any]) -> None:
        self.meta_json = json.dumps(data, ensure_ascii=False)
