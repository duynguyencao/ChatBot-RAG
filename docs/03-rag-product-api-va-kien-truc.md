# RAG Product API — kiến trúc & hướng dẫn vận hành

Tài liệu đi kèm code trong package `rag_product/`: **FastAPI** + **SQLite** (metadata) + **Chroma** (vector bền) + tái sử dụng **`rag_steps`** (chunk, embedding Gemini, generation).

**Giải thích chi tiết lớp dữ liệu (bảng SQLite, Chroma, đồng bộ, backup):** [10-co-so-du-lieu-va-luu-tru.md](10-co-so-du-lieu-va-luu-tru.md).

---

## 1. Stack (lựa chọn phổ biến trên thị trường)

| Thành phần | Công nghệ | Vai trò |
|------------|-----------|---------|
| API HTTP | **FastAPI** | Upload, CRUD metadata, query RAG, OpenAPI `/docs` |
| Metadata DB | **SQLite** + **SQLAlchemy 2** | `doc_id`, phiên bản, hash, phòng ban, tags, soft-delete |
| Vector DB | **Chroma** (PersistentClient) | Lưu embedding + metadata chunk; cosine; không cần server riêng |
| Embedding / chat | **Gemini API** (`google-genai`) | Cùng pipeline `rag_steps/` (embed + generation) |
| PDF text | **pypdf** | Text layer |
| PDF scan (OCR) | **PyMuPDF** + **pytesseract** (tùy chọn) | Cần cài [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) |
| Word | **python-docx** | `.docx` |
| HTML | **BeautifulSoup** + **lxml** | Bỏ script/style |
| Multimodal (tùy chọn) | **`multimodal_gemini.py`** | Mô tả ảnh bằng Gemini Vision → đưa vào text index |

---

## 2. Cấu trúc thư mục dữ liệu

| Đường dẫn | Nội dung |
|-----------|----------|
| `data/rag_product.db` | SQLite |
| `data/chroma/` | Chroma persistent |
| `data/uploads/{doc_id}/v{n}/` | File gốc đã upload |

Thư mục `data/` nên **không commit** (đã có trong `.gitignore`).

---

## 3. Cài đặt & chạy

```bash
cd chatRAG
pip install -r requirements.txt
# .env: GEMINI_API_KEY=...

python run_rag_api.py
```

Mở trình duyệt: **http://127.0.0.1:8080/docs** (Swagger UI) khi chạy `python run_rag_api.py` — cổng mặc định **8080** (tránh lỗi cổng trên Windows); đổi bằng biến `RAG_API_PORT`. Docker: xem mục 08 (thường map `8000`).

**Mục lục tài liệu (thứ tự từ cơ bản → production):** [00-muc-luc-tai-lieu.md](00-muc-luc-tai-lieu.md). **Cấu hình & vận hành:** [06-chat-luong-van-hanh-va-cau-hinh.md](06-chat-luong-van-hanh-va-cau-hinh.md), file mẫu [`.env.example`](../.env.example).

- **Health**: `GET /health` (không gọi Gemini; trả thêm `app_env`).
- **Upload**: `POST /api/v1/documents` — form: `file`, `department`, `tags_json` (mảng JSON, ví dụ `["a","b"]`).
- **Phiên bản mới**: `POST /api/v1/documents/{doc_id}/versions` — file mới.
- **Danh sách / chi tiết**: `GET /api/v1/documents`, `GET /api/v1/documents/{doc_id}`.
- **Xóa (soft + vector)**: `DELETE /api/v1/documents/{doc_id}`.
- **Re-index**: `POST /api/v1/documents/{doc_id}/reindex?force=false` — nếu hash file không đổi thì **skipped** (không embed lại cả kho).
- **Hỏi RAG**: `POST /api/v1/query` — JSON `{ "question": "...", "top_k": 5, "department": null }`.
- **Chat đa lượt (phiên + lịch sử + nguồn)**: `POST/GET /api/v1/conversations`, `.../messages` — xem [05-rag-chat-ui-va-api.md](05-rag-chat-ui-va-api.md).

---

## 4. Luồng dữ liệu

### Upload / version mới

1. Lưu file vào `data/uploads/...`.
2. Ghi bản ghi `documents` (version, department, tags).
3. **Index**: `extract → chunk → embed_documents → xóa vector cũ theo `doc_id` → add Chunks vào Chroma**.
4. Cập nhật `content_hash` (SHA-256 file) để lần sau **reindex** có thể bỏ qua nếu không đổi.

### Query

1. `embed_question` (Gemini).
2. `Chroma.query` + filter `department` (nếu có).
3. Loại chunk thuộc `doc_id` đã soft-delete trong SQLite.
4. `answer_with_context` (Gemini chat).

---

## 5. Mở rộng

- **PostgreSQL**: đổi `SQLITE_PATH` / connection string trong `database.py`.
- **Queue (Celery / RQ)**: chuyển `index_document` sang worker để upload không chặn request.
- **OCR**: bật `pytesseract` + cài Tesseract; xem comment trong `extractors.py`.
- **Multimodal**: gọi `describe_image_bytes` trong `multimodal_gemini.py`, nối chuỗi vào text trước khi chunk (tùy pipeline).

---

## 6. File liên quan trong repo

| File | Mô tả |
|------|--------|
| `rag_product/settings.py` | Đường dẫn `data/`, giới hạn upload |
| `rag_product/database.py` | Engine SQLite, session, `Base` |
| `rag_product/models_sql.py` | Bảng `documents` |
| `rag_product/extractors.py` | PDF / DOCX / HTML / OCR |
| `rag_product/chroma_store.py` | Chroma wrapper |
| `rag_product/indexer.py` | Hash, index, save upload |
| `rag_product/api.py` | FastAPI routes + include chat |
| `rag_product/config.py` | Cấu hình môi trường (`APP_ENV`, rate limit, CORS, API keys) |
| `rag_product/chat_routes.py` | API phiên hội thoại / tin nhắn |
| `rag_product/chat_service.py` | Rewrite, multi-query, retrieve, generation |
| `rag_product/models_chat.py` | Bảng `conversations`, `chat_messages` |
| `rag_product/models_audit.py` | Bảng `audit_events` (khi `AUDIT_ENABLED`) |
| `rag_product/deps.py` | Client Gemini, vector store |
| `Dockerfile`, `docker-compose.yml` | Triển khai container — xem [08-trien-khai-san-xuat.md](08-trien-khai-san-xuat.md) |
| `run_rag_api.py` | Entry uvicorn |

---

## 7. Tham chiếu khái niệm

Tài liệu tổng quan pipeline nâng cao (không trùng lặp chi tiết API): [02-du-lieu-va-pipeline-rag-nang-cao.md](02-du-lieu-va-pipeline-rag-nang-cao.md).
