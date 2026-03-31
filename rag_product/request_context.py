"""
Request ID theo từng HTTP request — đưa vào log để truy vết (correlation id).

Dùng `contextvars` nên an toàn với async nhiều request đồng thời trên cùng worker.
"""

from __future__ import annotations

from contextvars import ContextVar

_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


def set_request_id(rid: str) -> None:
    _request_id_ctx.set(rid)


def get_request_id() -> str:
    return _request_id_ctx.get()
