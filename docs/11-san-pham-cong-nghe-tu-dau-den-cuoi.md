# Sản phẩm chatRAG — từ code thực tế: lộ triển khai, công nghệ và giải pháp

Tài liệu này **bám sát repository** (đường dẫn file, luồng gọi hàm, giá trị mặc định trong code), không chỉ mô tả khái niệm chung. Đọc kèm [00-muc-luc-tai-lieu.md](00-muc-luc-tai-lieu.md); các mục `01`–`10` đi sâu từng chủ đề.

---

## Mục lục nhanh trong tài liệu

1. [Mục tiêu & phạm vi](#1-mục-tiêu--phạm-vi-so-với-code-hiện-tại)  
2. [Lộ trình triển khai “trong repo” (theo lớp kiến trúc)](#2-lộ-trình-triển-khai-trong-repo-theo-lớp-kiến-trúc)  
3. [Sơ đồ runtime: ai gọi ai](#3-sơ-đồ-runtime-ai-gọi-ai)  
4. [Pipeline ingestion: từ file upload đến vector](#4-pipeline-ingestion-từ-file-upload-đến-vector)  
5. [Pipeline truy vấn: embed câu hỏi → Chroma → Gemini](#5-pipeline-truy-vấn-embed-câu-hỏi--chroma--gemini)  
6. [Chat đa lượt: khác `/query` chỗ nào](#6-chat-đa-lượt-khác-query-chỗ-nào)  
7. [Công nghệ & file “bản đồ”](#7-công-nghệ--file-bản-đồ)  
8. [Cấu hình môi trường (gắn với `rag_product/config.py`)](#8-cấu-hình-môi-trường-gắn-với-rag_productconfigpy)  
9. [Frontend ↔ API (ứng với code SPA)](#9-frontend--api-ứng-với-code-spa)  
10. [Giới hạn đã biết (tránh kỳ vọng sai)](#10-giới-hạn-đã-biết-tránh-kỳ-vọng-sai)  
11. [Đọc thêm trong `docs/`](#11-đọc-thêm-trong-docs)

---

## 1. Mục tiêu & phạm vi (so với code hiện tại)

Hệ thống là một **backend RAG tự host** + **SQLite** + **Chroma** + **Google Gemini** (embedding + sinh văn bản). Người dùng đưa tài liệu vào kho → server trích text → chia chunk → nhúng vector → khi hỏi, retrieve đoạn gần nghĩa → LM chỉ trả lời dựa trên đoạn đó và trả kèm **metadata nguồn** để đối chiếu.

| Khả năng | Nơi thể hiện trong code |
|----------|--------------------------|
| REST API tài liệu + query + health | `rag_product/api.py` |
| REST API chat phiên / tin nhắn (+ xóa phiên) | `rag_product/chat_routes.py` |
| Orchestrator một lượt chat | `rag_product/chat_service.py` |
| Index / re-index / lưu file | `rag_product/indexer.py`, `rag_product/settings.py` |
| SPA React | `frontend/src/App.tsx`, `frontend/src/components/DocumentsSection.tsx` |
| Chuẩn hóa cấu hình | `rag_product/config.py` |

**Không có** trong repo: đăng nhập người dùng cuối đầy đủ (OAuth/RBAC đa tenant) — xem [07-bao-mat-da-nguoi-dung-va-audit.md](07-bao-mat-da-nguoi-dung-va-audit.md).

---

## 2. Lộ trình triển khai “trong repo” (theo lớp kiến trúc)

Dưới đây là **thứ tự hợp lý để đọc code**, tương ứng cách một dự án thường **được xây dần** từ thí nghiệm đến sản phẩm — không phải ngày tháng cụ thể, nhưng phản ánh **phụ thuộc module trong tree**.

### Bước 0 — Chuẩn hóa bước RAG có thể tái sử dụng (`rag_steps/`)

- **Ý nghĩa:** Tách nhỏ các bước “học RAG”: chunk, embed tài liệu, embed câu hỏi, sinh câu trả lời có context.  
- **Model embedding / chat** được cố định tại **`rag_steps/config.py`** (`EMBED_MODEL`, `CHAT_MODEL`). Mọi nơi gọi API Gemini cho embed/generate trong pipeline chính cần **không tự đổi model lệch nhau** mà không re-index — nguyên tắc được diễn giải ngay trong comment file đó.

```text
rag_steps/step_chunk.py    → chunk_text (chunk_size/overlap)
rag_steps/step_embedding.py→ embed_documents (RETRIEVAL_DOCUMENT), embed_question (QUESTION_ANSWERING)
rag_steps/step_generation.py→ prompt + Gemini trả lời
rag_steps/step_pdf.py      → luồng PDF minh họa (CLI / học); tầng sản phẩm dùng extractors khác — xem bước 2)
```

### Bước 1 — Chốt chỗ lưu dữ liệu (`rag_product/settings.py`)

- **`DATA_DIR`** = `project/data/` — gom SQLite, uploads, Chroma một chỗ cho backup (`scripts/backup_rag_data.*`).
- **`MAX_UPLOAD_BYTES`** trong `settings.py`: **25 MB** (guard DoS/RAM).

### Bước 2 — Ingestion đa định dạng (`rag_product/extractors.py`)

- **`extract_text(path, mime)`** là **cửa vào duy nhất**: theo đuôi/`mime` chọn nhánh PDF / DOCX / HTML / TXT.  
- **PDF:**  
  1. Đọc **text layer** bằng **pypdf** (`PdfReader`).  
  2. Nếu text sau khi strip **quá ngắn** (mặc định `min_chars_for_skip_ocr`, code dùng 80 trong `extract_from_pdf`), **cố gắng OCR** qua **`_ocr_pdf_with_tesseract`** (PyMuPDF render trang → PNG → **pytesseract**).  
- **Điều kiện OCR hoạt động trong thực tế:** cài binary **Tesseract** + `pip install pytesseract Pillow`; trong `requirements.txt` dòng `pytesseract` **đang comment** → **mặc định cài deps xong OCR vẫn có thể “tắt”**.

### Bước 3 — Index & vector store (`rag_product/indexer.py`, `chroma_store.py`)

Hàm cốt lõi **`index_document`**:

1. Lấy file tuyệt đối: `DATA_DIR` + `Document.storage_path` (`absolute_upload_path`).  
2. **SHA-256 toàn file** (`file_sha256`) — khớp `content_hash` trong DB và `force=False` thì **`skipped`** (tiết kiệm embed).  
3. `extract_text` → **`chunk_text`** (mặc định **`chunk_size=1200`, `overlap=200`** trong `rag_steps/step_chunk.py`).  
4. **`embed_documents`** (batch, `RETRIEVAL_DOCUMENT`).  
5. **`store.delete_by_doc_id`** rồi **`add_chunks`** — ID chunk dạng `` `{doc.id}_v{version}_{i}` `` để không đụng nhau giữa version.  
6. Metadata Chroma (`department`): rỗng → **`_none_`** (comment trong indexer: filter ổn định trên Chroma).  
7. Cập nhật `doc.content_hash` + commit SQLite.

### Bước 4 — API FastAPI (`rag_product/api.py` + `chat_routes.py`)

- **`api.py`:** upload/version/reindex/query/health/root.  
- **`chat_routes.py`:** conversations CRUD-lite (create, list, messages, delete), post message có **SlowAPI** rate limit đọc từ `Settings.rate_limit_chat_per_min`.

### Bước 5 — Trải nghiệm & triển khai

- **`run_rag_api.py`**: Uvicorn, host `127.0.0.1`, port **`RAG_API_PORT` / `PORT` / mặc định `8080`** (tránh một số lỗi cổng trên Windows).  
- **`frontend/`**: proxy `/api`, `/health` sang backend.  
- **Docker**, script eval/góp ý trong `Dockerfile`, `docker-compose.yml`, `scripts/`.

---

## 3. Sơ đồ runtime: ai gọi ai

### 3.1. Thành phần

```mermaid
flowchart LR
  subgraph clients
    SPA[frontend Vite/React]
    ST[streamlit_chat.py]
  end
  subgraph server
    API[FastAPI rag_product.api:app]
    CHAT[/api/v1/... conversations]
    REST[/api/v1/documents query health]
  end
  subgraph persistence
    SQL[(SQLite data/rag_product.db)]
    VEC[(Chroma data/chroma/)]
    FS[uploads trong data/uploads/]
  end
  subgraph cloud
    GEM[Google Gemini API]
  end
  SPA --> REST
  SPA --> CHAT
  ST --> CHAT
  REST --> FS
  REST --> SQL
  REST --> VEC
  CHAT --> SQL
  CHAT --> VEC
  REST --> GEM
  CHAT --> GEM
```

### 3.2. Sequence — upload và index (rút gọn theo đúng thứ tự gọi)

```mermaid
sequenceDiagram
  participant U as Người dùng UI
  participant API as rag_product.api upload_document
  participant FS as uploads trên ổ đĩa
  participant DB as SQLite ORM Document
  participant IDX as indexer.index_document
  participant CHR as chroma_store
  participant G as Gemini embed_documents

  U->>API: POST multipart file
  API->>FS: save_uploaded_file(doc_id,v,...)
  API->>DB: insert Document, commit
  API->>IDX: index_document(..., force=True)
  IDX->>IDX: file_sha256, extract_text
  IDX->>IDX: chunk_text
  IDX->>G: embed_documents(chunks)
  IDX->>CHR: delete_by_doc_id + add_chunks
  IDX->>DB: content_hash commit
```

---

## 4. Pipeline ingestion: từ file upload đến vector

| Thời điểm | Việc xảy ra | Code / chỗ cần nhớ |
|-----------|-------------|---------------------|
| Nhận file | Kiểm tra kích thước | `rag_product/settings.py` → `MAX_UPLOAD_BYTES` được dùng từ `api.py` (import `MAX_UPLOAD_BYTES`) |
| Lưu đĩa | `uploads/{doc_id}/v{N}/{filename}` | `indexer.save_uploaded_file`, đường tương đối từ `DATA_DIR` |
| Trích text | PDF có thể kích hoạt OCR | `extractors.extract_from_pdf(use_ocr_if_short=True)` |
| Chunk | Sliding window | `step_chunk.chunk_text(..., chunk_size=1200, overlap=200)` |
| Embed | Batch, task cho tài liệu | `step_embedding.embed_documents` → `task_type="RETRIEVAL_DOCUMENT"` |
| Vector | xóa cũ theo doc → thêm mới | `ChromaVectorStore.delete_by_doc_id` + `add_chunks` |

Nếu thấy thông báo lỗi index kiểu **“Không trích được văn bản”** / **“Chunk rỗng”**, tra ngược **`extract_text`** và (với PDF scan) **OCR có bật thật không**.

---

## 5. Pipeline truy vấn: embed câu hỏi → Chroma → Gemini

Hàm dùng chung: **`retrieve_contexts_for_rag`** trong **`rag_product/retrieval_core.py`**:

1. **`embed_question`** — trong `rag_steps/step_embedding.py` — dùng **cùng `EMBED_MODEL`** nhưng **`task_type="QUESTION_ANSWERING"`** (đúng gợi ý Gemini cho luồng Q&A trong comment file).  
2. **`store.query`** với **`where`** lọc `department` **chỉ khi** tham số không rỗng (conversation hoặc `QueryRequest.department`).  
3. **Lọc an toàn:** chỉ chunk thuộc `doc_id` còn trong SQLite và **`deleted_at IS NULL`** (tránh ghost vector sau soft-delete tài liệu).  

Sau đó **`api.query_rag`** hoặc **`chat_service.run_chat_turn`** gọi **`answer_with_context`** / **`answer_with_context_and_history`** (`rag_steps/step_generation.py`) để sinh câu trả lời.

---

## 6. Chat đa lượt: khác `/query` chỗ nào

| Khía cạnh | `POST /api/v1/query` | Chat `.../conversations/.../messages` |
|-----------|----------------------|----------------------------------------|
| Lưu lịch sử | Không | Có — `ChatMessage` + `Conversation` |
| Ngữ cảnh hội thoại | Không | Có — `chat_service.load_history_tuples` (giới hạn cặp gần nhất) |
| Rewrite / multi-query | Không | Có — body `use_rewrite`, `use_multi_query` (`schemas_chat.SendMessageRequest`) |
| Filter phòng ban mặc định | Chỉ từ body `department` | Từ **`Conversation.department`** khi retrieve |
| Rate limit SlowAPI | `rate_limit_query_per_min` | `rate_limit_chat_per_min` |

Xóa phiên: **`DELETE /api/v1/conversations/{id}`** — cascade xóa tin khi SQLite bật FK (`database.py` listener `PRAGMA foreign_keys=ON`).

---

## 7. Công nghệ & file “bản đồ”

### 7.1. Stack (bám dependency & import thực tế)

| Lớp | Công nghệ | File / package tiêu biểu |
|-----|-----------|---------------------------|
| Runtime | Python 3 | toàn repo |
| HTTP | FastAPI, Uvicorn | `rag_product/api.py`, `run_rag_api.py` |
| Validate / settings | Pydantic v2, pydantic-settings | `rag_product/config.py` |
| ORM | SQLAlchemy 2 | `rag_product/models_sql.py`, `models_chat.py`, `database.py` |
| Vector | Chroma persistent | `rag_product/chroma_store.py`, `deps.py` (singleton client) |
| LLM | `google-genai` | `deps.get_genai_client`, `rag_steps/step_*.py` |
| OCR (tuỳ chọn) | PyMuPDF + pytesseract + Pillow | `extractors._ocr_pdf_with_tesseract` |
| Rate limit | SlowAPI | `rag_product/limiter.py`, gắn `app.state.limiter` trong `api.py` |
| Frontend | React 18, TypeScript, Vite 5 | `frontend/` |
| Demo UI | Streamlit | `streamlit_chat.py` |

### 7.2. Middleware & bảo vệ tầng HTTP

- **`RequestIdMiddleware`**, **`OptionalApiKeyMiddleware`** — `rag_product/middleware_http.py`.  
- **`RAG_API_KEYS`**: danh sách key trong `Settings.api_keys`; đường dẫn miễn trừ `API_KEY_EXEMPT_PATHS`.  
- **CORS**: chỉ khi `cors_origins` không rỗng — xử lý trong `api.py` sau middleware (comment về thứ tự Starlette).

---

## 8. Cấu hình môi trường (gắn với `rag_product/config.py`)

Lớp **`Settings`** đọc **`.env` ở thư mục gốc project** (`_ENV_FILE = project/.env`), encoding UTF-8.

| Biến (ví dụ) | Tác dụng trong code |
|--------------|---------------------|
| `GEMINI_API_KEY` | Đọc qua `deps` / `ensure_env` — thiếu thì query/chat trả 503 |
| `APP_ENV`, `LOG_LEVEL` | Vận hành & log |
| `RATE_LIMIT_*` | SlowAPI — xem `rate_limit_string` |
| `CORS_ORIGINS` | Danh sách origin cho SPA / Streamlit |
| `RAG_API_KEYS`, `API_KEY_EXEMPT_PATHS` | Khóa REST tùy chọn |
| `AUDIT_ENABLED` | Ghi `audit_events` khi chỗ gọi `log_audit_event` không nuốt lỗi |

Chi tiết vận hành: [06-chat-luong-van-hanh-va-cau-hinh.md](06-chat-luong-van-hanh-va-cau-hinh.md).

---

## 9. Frontend ↔ API (ứng với code SPA)

Dev: **`vite.config.ts`** proxy `^/api` và **`^/health`** → **`VITE_PROXY_TARGET`** hoặc `http://127.0.0.1:8080`.

| Hành vi UI | Endpoint |
|------------|-----------|
| Upload tài liệu | `POST /api/v1/documents` |
| Phiên bản mới | `POST /api/v1/documents/{id}/versions` |
| Liệt kê / có `include_deleted` | `GET /api/v1/documents` |
| Reindex | `POST /api/v1/documents/{id}/reindex?force=...` |
| Xóa tài liệu (soft + vector) | `DELETE /api/v1/documents/{id}` |
| Tạo / xóa phiên | `POST /api/v1/conversations`, `DELETE /api/v1/conversations/{id}` |
| Gửi tin chat | `POST /api/v1/conversations/{id}/messages` |
| Hỏi nhanh | `POST /api/v1/query` |
| Trạng thái backend | `GET /health` |

Lỗi HTTP: frontend parse **`detail`** FastAPI qua `getApiErrorMessage` trong `frontend/src/api.ts`.

Chi tiết UI: [09-frontend-react-vite.md](09-frontend-react-vite.md).

---

## 10. Giới hạn đã biết (tránh kỳ vọng sai)

1. **PDF scan:** OCR **có trong code** nhưng **không bật sẵn** nếu không cài Tesseract + `pytesseract`.  
2. **Đổi `EMBED_MODEL` trong `rag_steps/config.py`:** vector cũ không cùng không gian — cần **re-index** (`force=true` hoặc đổi hash).  
3. **Đa người dùng / phân quyền tài liệu:** chưa có tenant id trên retrieve — chỉ **`department`** + API key nhẹ.  
4. **`/health` trong code:** không gọi Gemini; chỉ báo process sống (xem handler trong `api.py`).

---

## 11. Đọc thêm trong `docs/`

| Mục | Nội dung |
|-----|----------|
| [01](01-tung-buoc-rag-buoc-1.md) | Thực hành CLI / bước đầu RAG |
| [02](02-du-lieu-va-pipeline-rag-nang-cao.md) | Metadata, hybrid, đánh giá — khung lý thuyết |
| [03](03-rag-product-api-va-kien-truc.md) | API sản phẩm |
| [04](04-trai-nghiem-rag-chat-va-session.md) | Trải nghiệm chat |
| [05](05-rag-chat-ui-va-api.md) | Endpoint chat + Streamlit |
| [06](06-chat-luong-van-hanh-va-cau-hinh.md) | Vận hành |
| [07](07-bao-mat-da-nguoi-dung-va-audit.md) | Bảo mật / audit |
| [08](08-trien-khai-san-xuat.md) | Production |
| [09](09-frontend-react-vite.md) | React + Vite |
| [10](10-co-so-du-lieu-va-luu-tru.md) | SQLite + Chroma + backup |

---

*Tài liệu này thay thế vai trò mô tả “tổng quan lỏng” — ưu tiên **truy vết file và luồng gọi** để đọc song song với IDE.*
