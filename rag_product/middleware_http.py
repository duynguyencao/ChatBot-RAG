"""
Middleware HTTP: gán **request id**, kiểm tra **API key** tùy chọn.

`GEMINI_API_KEY` chỉ tồn tại trên server — middleware này không liên quan tới Gemini;
`RAG_API_KEYS` dùng khi bạn muốn khóa REST trước BFF hoặc partner (không thay thế OAuth đầy đủ).
"""

from __future__ import annotations

import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from rag_product.config import get_settings
from rag_product.request_context import set_request_id


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Đọc header `X-Request-ID` hoặc sinh UUID; đưa vào context cho log."""

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        set_request_id(rid)
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response


class OptionalApiKeyMiddleware(BaseHTTPMiddleware):
    """
    Nếu `RAG_API_KEYS` không rỗng: mọi đường dẫn không nằm trong exempt phải có `X-API-Key` khớp.
    """

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        keys = settings.api_key_list()
        path = request.url.path

        if not keys or path in settings.exempt_path_set():
            return await call_next(request)

        presented = request.headers.get("X-API-Key")
        if not presented or presented not in keys:
            return JSONResponse(
                status_code=401,
                content={"detail": "Thiếu hoặc sai API key (header X-API-Key)."},
            )
        return await call_next(request)
