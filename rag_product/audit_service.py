"""
Ghi audit vào SQLite — chỉ khi `AUDIT_ENABLED=true` (xem `rag_product.config`).

Gọi từ các endpoint nhạy cảm (query RAG, chat, upload) sau khi xử lý thành công hoặc lỗi có kiểm soát.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from rag_product.config import get_settings
from rag_product.models_audit import AuditEvent


def mask_api_key_header(val: str | None) -> str:
    """Không lưu key đầy đủ trong audit — chỉ vài ký tự đầu."""
    if not val:
        return "anonymous"
    v = val.strip()
    if len(v) <= 6:
        return "***"
    return f"{v[:6]}…"


def log_audit_event(
    db: Session,
    *,
    kind: str,
    path: str,
    request_id: str | None,
    actor_hint: str,
    summary: str | None,
    meta: dict[str, Any] | None,
) -> None:
    if not get_settings().audit_enabled:
        return
    row = AuditEvent(
        id=str(uuid.uuid4()),
        kind=kind,
        request_id=request_id,
        actor_hint=actor_hint,
        path=path[:512],
        summary=(summary[:4000] if summary else None),
    )
    if meta:
        row.set_meta(meta)
    db.add(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
