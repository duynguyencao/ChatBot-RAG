"""
Bước 2 — Chunking: cắt văn bản dài thành nhiều đoạn ngắn hơn để embed và tìm kiếm.

- chunk_size: độ dài tối đa mỗi đoạn (theo ký tự). Quá lớn → tốn token và
  nhiễu; quá nhỏ → mất ngữ cảnh.
- overlap: số ký tự chồng lấp giữa hai đoạn liên tiếp. Giúp giảm rủi ro cắt
  đúng giữa câu/đoạn quan trọng và tăng khả năng ít nhất một chunk chứa đủ ý.

Thuật toán: cửa sổ trượt [start, end), sau mỗi bước start = end - overlap.
"""

from __future__ import annotations


def chunk_text(
    text: str,
    chunk_size: int = 1200,
    overlap: int = 200,
) -> list[str]:
    """Cắt text thành danh sách các đoạn (chunk)."""
    text = text.strip()
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= n:
            break
        # Lùi lại overlap ký tự để đoạn sau chồng lên phần cuối đoạn trước.
        start = end - overlap
        if start < 0:
            start = 0
    return chunks
