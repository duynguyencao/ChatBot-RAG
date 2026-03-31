"""
SlowAPI limiter dùng chung — gắn `app.state.limiter` trong FastAPI.

Giới hạn theo IP (`get_remote_address`); production nên đặt sau reverse proxy tin cậy
và cấu hình `X-Forwarded-For` đúng (xem `docs/08-trien-khai-san-xuat.md`).

Truyền `config_filename` trỏ tới file stub ASCII: SlowAPI mặc định đọc `.env` trong thư mục
chạy lệnh với `open()` không chỉ định UTF-8 — trên Windows dễ `UnicodeDecodeError` nếu `.env` có tiếng Việt.
"""

from __future__ import annotations

from pathlib import Path

from slowapi import Limiter
from slowapi.util import get_remote_address

_STUB = Path(__file__).resolve().parent / "slowapi_env_stub"

limiter = Limiter(key_func=get_remote_address, config_filename=str(_STUB))
