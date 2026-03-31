"""
Phụ thuộc dùng chung toàn API: biến môi trường, client Gemini, Chroma.

`lru_cache` trên factory client/store:
- Tránh tạo lại kết nối Chroma / client GenAI mỗi request (hiệu năng).
- Lưu ý: đổi `GEMINI_API_KEY` trong `.env` khi server đang chạy có thể không áp dụng
  cho đến khi restart (cache). Trong production có thể bỏ cache hoặc dùng secret manager.

`load_dotenv(..., override=True)`: ưu tiên file `.env` trong project thay vì biến hệ thống cũ.
"""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv
from google import genai

from rag_product.chroma_store import ChromaVectorStore
from rag_product.settings import PROJECT_ROOT

_load_dotenv_done = False


def ensure_env() -> None:
    """Đọc `.env` một lần từ thư mục gốc project."""
    global _load_dotenv_done
    if not _load_dotenv_done:
        load_dotenv(PROJECT_ROOT / ".env", override=True)
        _load_dotenv_done = True


def get_gemini_api_key() -> str:
    """
    Trả về key đã chuẩn hóa: strip, bỏ BOM UTF-8, bỏ ngoặc kép thừa.

    Không log key — chỉ dùng nội bộ.
    """
    ensure_env()
    raw = os.environ.get("GEMINI_API_KEY", "")
    return raw.strip().lstrip("\ufeff").strip('"').strip("'")


@lru_cache(maxsize=1)
def get_genai_client() -> genai.Client:
    """Singleton `genai.Client` — dùng chung embed + generate trong pipeline."""
    key = get_gemini_api_key()
    if not key:
        raise RuntimeError("Thiếu GEMINI_API_KEY trong .env")
    return genai.Client(api_key=key)


@lru_cache(maxsize=1)
def get_vector_store() -> ChromaVectorStore:
    """Singleton Chroma — một PersistentClient, một collection cho mọi chunk."""
    return ChromaVectorStore()
