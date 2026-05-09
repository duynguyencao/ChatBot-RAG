# Sản phẩm chatRAG: công nghệ từ đầu đến trạng thái hiện tại

Tài liệu này mô tả **lộ trình kỹ thuật trong repo** — từ pipeline RAG học từng bước đến **API thương mại hóa**, **chat đa lượt**, **giao diện React**, và các lớp **vận hành / bảo mật / triển khai**. Đọc kèm [00-muc-luc-tai-lieu.md](00-muc-luc-tai-lieu.md) để tra cứu từng chủ đề sâu hơn (`01` … `11`).

---

## 1. Mục tiêu sản phẩm (bản “tạm hoàn chỉnh” như hiện tại)

| Khả năng | Mô tả ngắn |
|----------|------------|
| **Nhập tài liệu** | Upload PDF, DOCX, HTML, TXT… — lưu file, metadata (phòng ban, tags, phiên bản). |
| **Index RAG** | Trích văn bản → chunk → embedding (Gemini) → lưu vector trong **Chroma**; metadata trong **SQLite**. |
| **Truy vấn** | `POST /api/v1/query`: một câu hỏi, trả lời + danh sách nguồn (chunk). |
| **Chat đa lượt** | Phiên hội thoại, lịch sử, rewrite / multi-query tùy cấu hình; lưu tin + nguồn trong SQLite. |
| **Giao diện web** | React + Vite: upload/quản lý tài liệu, chat, hỏi nhanh (`/query`), health, X-API-Key. |
| **Vận hành** | Rate limit (SlowAPI), CORS, API key tùy chọn, audit (tùy bật), Docker, script backup/eval. |

**Không** có trong phạm vi “đăng nhập người dùng cuối” đầy đủ (OAuth/RBAC) — xem [07-bao-mat-da-nguoi-dung-va-audit.md](07-bao-mat-da-nguoi-dung-va-audit.md) cho lộ trình.

---

## 2. Kiến trúc tổng quan (một sơ đồ)

```mermaid
flowchart TB
  subgraph client["Client"]
    FE["React + Vite"]
    ST["Streamlit (tuỳ chọn)"]
  end
  subgraph api["FastAPI — rag_product.api + chat_routes"]
    REST["REST: documents / query / health"]
    CHAT["Chat: conversations / messages"]
  end
  subgraph data["Dữ liệu cục bộ"]
    SQL["SQLite — metadata, chat, audit"]
    CHR["Chroma — vector + metadata chunk"]
    FS["File system — data/uploads/"]
  end
  subgraph ai["Google AI"]
    GEM["Gemini: embedding + sinh câu trả lời"]
  end
  FE --> REST
  FE --> CHAT
  ST --> CHAT
  REST --> SQL
  REST --> CHR
  REST --> FS
  CHAT --> SQL
  CHAT --> CHR
  REST --> GEM
  CHAT --> GEM
```

---

## 3. Lớp 1 — Học pipeline RAG theo bước (`rag_steps/`)

**Mục đích:** Tách **indexing** và **generation** thành module nhỏ, dễ đọc và tái sử dụng khi `rag_product` gọi.

| Thành phần | Vai trò | Công nghệ |
|------------|---------|-----------|
| `step_pdf.py` | Đọc PDF, đưa về text | Thư viện tách text (theo cấu hình dự án) |
| `step_chunk.py` | Chia đoạn có overlap | Logic chunk trong repo |
| `step_embedding.py` | Text → vector | **Google GenAI** (embedding API, cùng dòng với Gemini) |
| `step_retrieval.py` | Vector search | Tuỳ tích hợp; tầng sản phẩm dùng **Chroma** |
| `step_generation.py` | Prompt + LLM | **Gemini** sinh câu trả lời có điều kiện theo context |

**Nguyên tắc:** Cùng một **model embedding** cho index và cho câu hỏi lúc query — nếu đổi model phải **re-index** (hoặc dùng endpoint reindex có `force`).

Tham chiếu: [01-tung-buoc-rag-buoc-1.md](01-tung-buoc-rag-buoc-1.md), [02-du-lieu-va-pipeline-rag-nang-cao.md](02-du-lieu-va-pipeline-rag-nang-cao.md).

---

## 4. Lớp 2 — Sản phẩm API (`rag_product/`)

### 4.1 Framework & runtime

| Công nghệ | Dùng để làm gì |
|-----------|----------------|
| **Python 3.x** | Ngôn ngữ chính |
| **FastAPI** | HTTP API, OpenAPI/Swagger tại `/docs` |
| **Uvicorn** | ASGI server (qua `run_rag_api.py`) |
| **Pydantic v2** | Schema request/response (`schemas.py`, `schemas_chat.py`) |
| **SQLAlchemy 2** | ORM, SQLite |
| **SlowAPI** | Giới hạn tốc độ theo IP (rate limit); trên Windows có thể cần file stub env — xem `rag_product/slowapi_env_stub` |

### 4.2 Dữ liệu

| Kho | Nội dung | File / thư mục điển hình |
|-----|----------|---------------------------|
| **SQLite** | Bảng `documents`, `conversations`, `chat_messages`, `audit_events`, … | `data/rag_product.db` (cấu hình qua settings) |
| **Chroma** | Vector các chunk, metadata (`doc_id`, …) | `data/chroma/` |
| **Upload** | Bản sao file gốc theo `doc_id` / version | `data/uploads/` |

Chi tiết schema & đồng bộ DB ↔ vector: [10-co-so-du-lieu-va-luu-tru.md](10-co-so-du-lieu-va-luu-tru.md).

### 4.3 Trích xuất tài liệu

| Module | Nội dung |
|--------|----------|
| `extractors.py` | PDF, DOCX, HTML, TXT → text phục vụ chunk |
| `multimodal_gemini.py` | (Tuỳ pipeline) mô tả ảnh bằng Gemini Vision — tham chiếu trong [03-rag-product-api-va-kien-truc.md](03-rag-product-api-va-kien-truc.md) |

### 4.4 Index & retrieve

| Module | Nội dung |
|--------|----------|
| `indexer.py` | Hash nội dung, gọi chunk/embed, upsert Chroma, cập nhật SQLite |
| `chroma_store.py` | Bọc thao tác Chroma (thêm/xóa theo `doc_id`) |
| `retrieval_core.py` | Embed câu hỏi, query Chroma, lọc doc đã xóa mềm |
| `query_rewrite.py`, `multi_query.py` | Cải thiện truy vấn trong luồng chat |

### 4.5 Chat

| Module | Nội dung |
|--------|----------|
| `chat_routes.py` | `POST/GET /api/v1/conversations`, `.../messages` |
| `chat_service.py` | Một lượt: history → rewrite (tuỳ chọn) → retrieve → sinh câu trả lời có history |

Thiết kế trải nghiệm: [04-trai-nghiem-rag-chat-va-session.md](04-trai-nghiem-rag-chat-va-session.md), API/UI: [05-rag-chat-ui-va-api.md](05-rag-chat-ui-va-api.md).

### 4.6 Google Gemini

- **Embedding** và **chat/completion** qua client thống nhất (`deps.py`, biến `GEMINI_API_KEY` trong `.env`).
- Không đưa key xuống trình duyệt — chỉ server gọi Gemini.

### 4.7 HTTP: middleware & an toàn

| Thành phần | Ghi chú |
|------------|---------|
| `middleware_http.py` | Request ID, **X-API-Key** tùy chọn (`RAG_API_KEYS`) |
| CORS | `CORS_ORIGINS` — cần có origin của Vite khi dev |
| `audit_service.py` | Ghi sự kiện (khi bật `AUDIT_ENABLED`) |

Chi tiết: [06-chat-luong-van-hanh-va-cau-hinh.md](06-chat-luong-van-hanh-va-cau-hinh.md), [07-bao-mat-da-nguoi-dung-va-audit.md](07-bao-mat-da-nguoi-dung-va-audit.md).

---

## 5. Lớp 3 — Giao diện

### 5.1 React + Vite (`frontend/`)

| Công nghệ | Vai trò |
|-----------|---------|
| **TypeScript** | Kiểu tĩnh, chia `types.ts` khớp schema API |
| **React 18** | SPA: sidebar tài liệu + hội thoại, tab Chat / Hỏi nhanh |
| **Vite 5** | Dev server, HMR, build production |
| **Proxy dev** | `vite.config.ts`: `/api` và `/health` → backend (mặc định `127.0.0.1:8080`) — tránh CORS |

**Biến build:** `VITE_API_BASE` — khi deploy static riêng, trỏ URL API; để trống khi dev dùng proxy.

Chi tiết chạy & build: [09-frontend-react-vite.md](09-frontend-react-vite.md).

### 5.2 Streamlit (tuỳ chọn)

- `streamlit_chat.py`: UI nhanh, gọi cùng API — phù hợp demo hoặc nội bộ không cần SPA.
- Không thay thế React nếu cần UX tích hợp upload/quản lý tài liệu đầy đủ như hiện tại.

---

## 6. Lớp 4 — Triển khai & vận hành

| Thành phần | Ghi chú |
|------------|---------|
| `Dockerfile`, `docker-compose.yml` | Đóng gói API (và tuỳ chỉnh thêm frontend/nginx) |
| `scripts/backup_rag_data.*` | Sao lưu thư mục `data/` |
| `scripts/eval_rag_regression.py` | So khớp câu hỏi mẫu (golden QA) sau khi đổi pipeline |
| `scripts/check_gemini_key.py` | Kiểm tra kết nối key |

Chi tiết production: [08-trien-khai-san-xuat.md](08-trien-khai-san-xuat.md).

---

## 7. Luồng end-to-end (tóm tắt một lượt hỏi qua chat)

1. Người dùng mở SPA → tạo **phiên** (có thể gắn **phòng ban** để lọc metadata khi retrieve).
2. Gửi tin → `POST /api/v1/conversations/{id}/messages` với `content`, `top_k`, `use_rewrite`, `use_multi_query`.
3. Server (tuỳ chọn) rewrite câu hỏi → embed → Chroma top-k → lọc chunk theo SQLite (doc chưa xóa).
4. Gemini sinh câu trả lời kèm lịch sử ngắn → lưu user + assistant message; assistant có **sources** và **retrieval_query** (debug).

Luồng **hỏi nhanh** không lưu phiên: `POST /api/v1/query` — cùng retrieve + generate, khác chỗ không ghi `chat_messages`.

---

## 8. Bảng “một dòng” — stack hiện tại

| Tầng | Công nghệ |
|------|-----------|
| Ngôn ngữ backend | Python |
| API | FastAPI, Uvicorn, Pydantic |
| DB quan hệ | SQLite + SQLAlchemy |
| Vector | Chroma (embedded / persistent folder) |
| LLM & embedding | Google Gemini / GenAI SDK |
| Frontend | TypeScript, React, Vite |
| UI tùy chọn | Streamlit |
| Container | Docker |
| Giới hạn tốc độ | SlowAPI |

---

## 9. Đọc thêm theo chủ đề

- API & kiến trúc tài liệu: [03-rag-product-api-va-kien-truc.md](03-rag-product-api-va-kien-truc.md)  
- Chat & session: [04-trai-nghiem-rag-chat-va-session.md](04-trai-nghiem-rag-chat-va-session.md), [05-rag-chat-ui-va-api.md](05-rag-chat-ui-va-api.md)  
- Cấu hình & chất lượng: [06-chat-luong-van-hanh-va-cau-hinh.md](06-chat-luong-van-hanh-va-cau-hinh.md)  
- Bảo mật & audit: [07-bao-mat-da-nguoi-dung-va-audit.md](07-bao-mat-da-nguoi-dung-va-audit.md)  
- Production: [08-trien-khai-san-xuat.md](08-trien-khai-san-xuat.md)  
- Frontend: [09-frontend-react-vite.md](09-frontend-react-vite.md)  
- Lưu trữ: [10-co-so-du-lieu-va-luu-tru.md](10-co-so-du-lieu-va-luu-tru.md)  

---

*Tài liệu gốc `HUONG-DAN-RAG-CHATBOT.md` (đã gỡ khỏi repo) được thay bằng bản tổng hợp này cùng các mục `01`–`11` để tránh trùng lặp và bám sát code.*
