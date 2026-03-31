"""
Đường dẫn và hằng số cấu hình cho tầng sản phẩm (rag_product).

Thiết kế:
- Mọi dữ liệu chạy thời gian (DB, upload, Chroma) nằm dưới `data/` để dễ backup/xóa.
- `PROJECT_ROOT` trỏ thư mục `chatRAG/` — chạy lệnh từ đây để đường dẫn tương đối đúng.
"""

from __future__ import annotations

from pathlib import Path

# Thư mục gốc dự án (thư mục cha của package `rag_product`)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Gốc lưu trữ: SQLite, uploads, và thư mục persistent của Chroma
DATA_DIR = PROJECT_ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
CHROMA_DIR = DATA_DIR / "chroma"
SQLITE_PATH = DATA_DIR / "rag_product.db"

# Một collection Chroma chứa toàn bộ chunk của mọi tài liệu; phân biệt bằng metadata `doc_id`
CHROMA_COLLECTION_NAME = "rag_documents"

# Giới hạn kích thước file upload — tránh chiếm RAM/ổ đĩa quá mức và giảm rủi ro DoS
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
