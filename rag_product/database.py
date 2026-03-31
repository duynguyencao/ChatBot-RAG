"""
Kết nối SQLAlchemy 2.x và khởi tạo bảng metadata tài liệu.

Tại sao SQLite:
- Phù hợp MVP / triển khai nhỏ: một file `rag_product.db`, không cần cài PostgreSQL.
- `check_same_thread=False`: FastAPI có thể dùng cùng engine từ nhiều thread (uvicorn workers).

Nâng cấp sau: đổi `create_engine("postgresql+psycopg://...")` và giữ nguyên model ORM nếu có thể.
"""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from rag_product.settings import DATA_DIR, SQLITE_PATH


class Base(DeclarativeBase):
    """Lớp cơ sở khai báo model (SQLAlchemy 2 style)."""


DATA_DIR.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    f"sqlite:///{SQLITE_PATH}",
    connect_args={"check_same_thread": False},
    echo=False,  # bật True khi debug câu SQL
)


@event.listens_for(engine, "connect")
def _sqlite_enable_foreign_keys(dbapi_conn, _connection_record) -> None:
    """
    SQLite mặc định **không** bật FK — `ondelete='CASCADE'` trên `chat_messages` chỉ có hiệu lực sau PRAGMA này.
    """
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency inject cho FastAPI: mỗi HTTP request nhận một Session.

    Pattern: yield session → request xử lý xong → finally đóng session,
    tránh rò rỉ kết nối và đảm bảo transaction không treo.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """
    Tạo các bảng từ metadata nếu chưa tồn tại.

    Phải import các module model trước `create_all` để class ORM đăng ký vào `Base.metadata`.
    """
    from rag_product import models_audit  # noqa: F401
    from rag_product import models_chat  # noqa: F401
    from rag_product import models_sql  # noqa: F401

    Base.metadata.create_all(bind=engine)
