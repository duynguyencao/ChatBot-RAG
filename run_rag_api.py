"""
Điểm vào chạy server HTTP (FastAPI) cho tầng `rag_product`.

Cách dùng:
  python run_rag_api.py

Cổng mặc định **8080** (tránh lỗi Windows `WinError 10013` khi cổng 8000 bị giữ / nằm trong vùng
dành riêng). Đổi cổng: biến môi trường `RAG_API_PORT` hoặc `PORT`.

Sau đó mở trình duyệt (thay 8080 nếu bạn đổi cổng):
  http://127.0.0.1:8080/docs  — Swagger UI
  http://127.0.0.1:8080/health — healthcheck (không cần Gemini)

`reload=True`: đổi code Python sẽ tự khởi động lại (chỉ dùng khi dev).
"""

from __future__ import annotations

import os

import uvicorn


def _listen_port() -> int:
    raw = (os.environ.get("RAG_API_PORT") or os.environ.get("PORT") or "8080").strip()
    return int(raw)


if __name__ == "__main__":
    uvicorn.run(
        "rag_product.api:app",
        host="127.0.0.1",
        port=_listen_port(),
        reload=True,
    )
