"""
Model ORM cho **phiên hội thoại** và **tin nhắn** (chat đa lượt).

- `Conversation`: một cuộc hội thoại = nhiều `ChatMessage` xếp theo thời gian.
- `ChatMessage.sources_json`: lưu JSON danh sách nguồn (trích dẫn) cho tin assistant —
  hiển thị UI “xem nguồn” mà không cần tính lại retrieve.
- `retrieval_query`: câu thực tế đưa vào embedding (sau rewrite) — hữu ích khi debug
  “vì sao retrieve ra chunk này”.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from rag_product.database import Base


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # Filter mặc định khi retrieve (cùng semantics với metadata `department` trong Chroma)
    department: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    messages: Mapped[list["ChatMessage"]] = relationship(
        "ChatMessage",
        back_populates="conversation",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
    )
    role: Mapped[str] = mapped_column(String(16))  # "user" | "assistant"
    content: Mapped[str] = mapped_column(Text)
    # JSON list: [{ "doc_id", "chunk_index", "source_name", "distance" }, ...]
    sources_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieval_query: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    conversation: Mapped["Conversation"] = relationship("Conversation", back_populates="messages")

    def sources_list(self) -> list[dict[str, Any]]:
        if not self.sources_json:
            return []
        try:
            data = json.loads(self.sources_json)
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []

    def set_sources(self, sources: list[dict[str, Any]]) -> None:
        self.sources_json = json.dumps(sources, ensure_ascii=False)
