"""
Cấu hình tập trung theo môi trường (dev / staging / prod).

Đọc biến môi trường và file `.env` ở thư mục gốc project — **không** đưa secret vào code.
Chi tiết vận hành: `docs/06-chat-luong-van-hanh-va-cau-hinh.md`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Hằng số vận hành — override bằng biến môi trường (UPPER_SNAKE)."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["dev", "staging", "prod"] = Field(
        default="dev",
        validation_alias="APP_ENV",
        description="Môi trường chạy — ảnh hưởng log chi tiết, CORS, bảo vệ /docs.",
    )

    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    # --- Rate limit (SlowAPI) — IP / phút ---
    rate_limit_default_per_min: int = Field(
        default=120,
        validation_alias="RATE_LIMIT_DEFAULT_PER_MIN",
        ge=1,
        le=10_000,
    )
    rate_limit_query_per_min: int = Field(
        default=40,
        validation_alias="RATE_LIMIT_QUERY_PER_MIN",
        ge=1,
        le=1000,
    )
    rate_limit_chat_per_min: int = Field(
        default=30,
        validation_alias="RATE_LIMIT_CHAT_PER_MIN",
        ge=1,
        le=1000,
    )

    # --- CORS (Streamlit / SPA) — danh sách origin cách nhau bởi dấu phẩy ---
    cors_origins: str = Field(
        default="",
        validation_alias="CORS_ORIGINS",
        description="Ví dụ: http://localhost:8501,https://app.congty.com — rỗng = tắt CORS middleware.",
    )

    # --- API key tùy chọn (BFF / server-to-server) — không thay thế đăng nhập người dùng đầy đủ ---
    api_keys: str = Field(
        default="",
        validation_alias="RAG_API_KEYS",
        description="Nhiều key cách nhau bởi dấu phẩy. Rỗng = không bắt buộc header.",
    )

    # Đường dẫn không yêu cầu API key (khi RAG_API_KEYS bật)
    api_key_exempt_paths: str = Field(
        default="/health,/docs,/openapi.json,/redoc,/favicon.ico",
        validation_alias="API_KEY_EXEMPT_PATHS",
    )

    # --- Audit (SQLite) ---
    audit_enabled: bool = Field(default=False, validation_alias="AUDIT_ENABLED")

    @field_validator("log_level")
    @classmethod
    def _upper_log(cls, v: str) -> str:
        return (v or "INFO").upper()

    def api_key_list(self) -> list[str]:
        return [k.strip() for k in self.api_keys.split(",") if k.strip()]

    def exempt_path_set(self) -> set[str]:
        return {p.strip() for p in self.api_key_exempt_paths.split(",") if p.strip()}

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Singleton cấu hình — gọi sau khi process đã set biến môi trường (Docker, systemd)."""
    return Settings()


def rate_limit_string(per_min: int) -> str:
    """Chuỗi giới hạn SlowAPI, ví dụ `40/minute`."""
    return f"{per_min}/minute"
