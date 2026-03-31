"""
Package `rag_product` — tầng sản phẩm RAG:

- **API** (FastAPI): upload, phiên bản tài liệu, xóa (soft), re-index, hỏi đáp RAG.
- **SQLite**: metadata (`doc_id`, version, hash, phòng ban, tags).
- **Chroma**: vector bền trên đĩa; không mất khi restart server.
- **Ingestion**: PDF / DOCX / HTML / PDF scan (OCR tùy chọn).
- **Lõi nhúng & sinh câu trả lời**: tái sử dụng `rag_steps` (Gemini).

Chạy server: `python run_rag_api.py` — tài liệu: `docs/03-rag-product-api-va-kien-truc.md`.
"""
