"""
Cấu hình logging gốc: level, format có `request_id`, filter gắn id từ context.

Gọi một lần lúc khởi động ứng dụng (`lifespan` trong `api.py`).
"""

from __future__ import annotations

import logging
import sys

from rag_product.config import get_settings
from rag_product.request_context import get_request_id


class RequestIdFilter(logging.Filter):
    """Thêm thuộc tính `request_id` vào mỗi LogRecord (đọc từ context)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()  # type: ignore[attr-defined]
        return True


def setup_logging() -> None:
    s = get_settings()
    level = getattr(logging, s.log_level, logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)

    fmt = "%(asctime)s | %(levelname)s | %(request_id)s | %(name)s | %(message)s"
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(fmt))
    handler.addFilter(RequestIdFilter())

    root.handlers.clear()
    root.addHandler(handler)

    # Giảm ồn từ thư viện (tuỳ chỉnh khi debug)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)
