"""
Bước 1 — Nạp tài liệu: chuyển file PDF thành một chuỗi văn bản thuần.

pypdf đọc từng trang và gọi extract_text(). Lưu ý: PDF scan (chỉ ảnh) thường
không có text layer → kết quả rỗng; khi đó cần OCR hoặc công cụ khác.
"""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader


def doc_text_from_pdf(path: Path) -> str:
    """Trích toàn bộ text từ PDF, nối các trang bằng hai ký tự xuống dòng."""
    reader = PdfReader(str(path))
    parts: list[str] = []
    for page in reader.pages:
        t = page.extract_text()
        if t:
            parts.append(t)
    # Hai ký tự xuống dòng tách nhẹ nội dung giữa các trang (giúp chunk không
    # dính sát hai trang thành một từ nếu có xuống dòng giữa trang).
    return "\n\n".join(parts)
