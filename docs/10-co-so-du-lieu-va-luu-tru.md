# Cơ sở dữ liệu & lưu trữ (SQLite + Chroma + file)

Tài liệu mô tả **toàn bộ chỗ dữ liệu “nằm đâu”**, **bảng nào**, **đồng bộ DB ↔ vector** như thế nào, và **backup** cần gì. Code tham chiếu: `rag_product/database.py`, `models_*.py`, `chroma_store.py`, `settings.py`.

---

## 1. Tổng quan: ba lớp lưu trữ

| Lớp | Công nghệ | Đường dẫn mặc định | Vai trò |
|-----|-----------|-------------------|---------|
| **Quan hệ (metadata)** | **SQLite** + SQLAlchemy 2 | `data/rag_product.db` | Tài liệu logic, phiên chat, tin nhắn, audit (tuỳ chọn) — **nguồn sự thật** cho “đã xóa / phiên bản / filter”. |
| **Vector** | **Chroma** (PersistentClient) | `data/chroma/` | Embedding từng chunk + metadata tìm kiếm — **semantic search**. |
| **File gốc** | Hệ thống file | `data/uploads/{doc_id}/v{n}/...` | Bản sao file upload để re-index / hash. |

RAG **không** chỉ dùng một DB: SQLite trả lời câu hỏi *quản trị* (tài liệu nào còn hiệu lực), Chroma trả lời *câu nào gần nghĩa* trong không gian vector. Hai nơi phải **đồng bộ** khi xóa / đổi phiên bản (xem mục 5).

```mermaid
flowchart LR
  subgraph sqlite [SQLite]
    D[documents]
    C[conversations]
    M[chat_messages]
    A[audit_events]
  end
  subgraph chroma [Chroma]
    V[vectors + chunk text + metadata]
  end
  subgraph fs [Ổ đĩa]
    U[uploads]
  end
  D -->|doc_id| V
  U --> D
  C --> M
```

---

## 2. SQLite — engine & khởi tạo

- **Kết nối:** `sqlite:///{path}` trong `rag_product/database.py`. Đường dẫn file lấy từ `rag_product/settings.py` → `SQLITE_PATH` (thường `data/rag_product.db`).
- **`check_same_thread=False`:** Cho phép cùng một `engine` dùng từ nhiều thread (uvicorn workers) — chuẩn với SQLite + FastAPI.
- **`PRAGMA foreign_keys=ON`:** (qua listener `connect`) để `ON DELETE CASCADE` trên `chat_messages` → `conversations` **có hiệu lực** (SQLite mặc định tắt FK).
- **`init_db()`:** `Base.metadata.create_all()` sau khi import các module `models_sql`, `models_chat`, `models_audit` — tạo bảng nếu chưa có (không migration tự động schema phức tạp).

**Session:** Mỗi request FastAPI nhận một `Session` (dependency `get_db`), yield xong thì đóng — tránh rò rỉ kết nối.

---

## 3. Các bảng trong `rag_product.db`

### 3.1 `documents` — tài liệu đã index

| Trường (khái niệm) | Ý nghĩa |
|--------------------|---------|
| `id` | UUID — `doc_id` dùng khắp nơi (Chroma metadata, API). |
| `source_name`, `mime_type`, `storage_path` | Tên hiển thị, loại file, đường dẫn **tương đối** từ thư mục `data/`. |
| `version` | Phiên bản file (cùng `doc_id`, tăng khi upload lên). |
| `content_hash` | SHA-256 nội dung file — dùng để **bỏ qua re-index** nếu không đổi. |
| `department` | Chuỗi lọc khi retrieve (metadata Chroma trùng tên). |
| `tags_json` | JSON mảng string (SQLite không có kiểu array native). |
| `deleted_at` | **Soft delete:** có giá trị = tài liệu “đã xóa” với API list; **không** để retrieve trả chunk này (sau khi lọc DB). |

**Quan hệ với Chroma:** Mỗi chunk vector gắn metadata `doc_id` = `id`. Xóa tài liệu: soft-delete trong DB + gọi `delete_by_doc_id` trên Chroma để không còn vector trỏ tới `doc_id` đã xóa.

---

### 3.2 `conversations` + `chat_messages` — chat đa lượt

| Bảng | Vai trò |
|------|---------|
| `conversations` | Một phiên: `id`, `title`, `department` (filter mặc định khi retrieve trong phiên), thời gian. |
| `chat_messages` | Từng tin: `role` (`user` / `assistant`), `content`, `sources_json` (JSON danh sách nguồn đã trích — phục vụ UI mà không cần retrieve lại), `retrieval_query` (câu đưa vào embedding sau rewrite — debug), FK `conversation_id` → CASCADE. |

**Lưu ý:** Nội dung hội thoại **không** nằm trong Chroma; Chroma chỉ phục vụ **tìm đoạn tài liệu** cho từng lượt hỏi.

---

### 3.3 `audit_events` — (tuỳ chọn, `AUDIT_ENABLED=true`)

Ghi sự kiện tối thiểu (query, chat, …): `kind`, `request_id`, `actor_hint`, `path`, `summary`, `meta_json`. Chi tiết chính sách: [07-bao-mat-da-nguoi-dung-va-audit.md](07-bao-mat-da-nguoi-dung-va-audit.md).

---

## 4. Chroma — vector store

- **Client:** `chromadb.PersistentClient(path=data/chroma)` — **không** cần server Chroma riêng; dữ liệu là thư mục trên đĩa.
- **Collection:** Một collection tên `rag_documents` (hằng `CHROMA_COLLECTION_NAME` trong `settings.py`) chứa **toàn bộ chunk** mọi tài liệu; phân biệt bằng metadata `doc_id`, `chunk_index`, …
- **Mỗi điểm:** `embedding` do Gemini tính (pipeline `rag_steps`); trường `document` trong Chroma lưu **text chunk** để trả về khi query mà không đọc lại file; `metadata` (dict) lưu `doc_id`, `source_name`, `department`, `version`, … để filter và xóa theo `doc_id`.
- **Khoảng cách:** `hnsw:space: cosine` — phù hợp embedding chuẩn hóa / cosine similarity.

**Chroma không thay** SQLite: không lưu “danh sách tài liệu đã xóa” đầy đủ — vì vậy luồng query **luôn** lọc chunk theo `doc_id` còn tồn tại và `deleted_at IS NULL` trong SQLite.

---

## 5. Đồng bộ DB quan hệ ↔ Chroma / file

| Thao tác | SQLite | Chroma | File `uploads/` |
|----------|--------|--------|-----------------|
| Upload / index mới | Insert/Update `documents` | Xóa vector cũ theo `doc_id` (nếu có), `add` chunk mới | Ghi file phiên bản |
| Soft delete tài liệu | Set `deleted_at` | `delete_by_doc_id` | Giữ file (có thể dọn sau bằng job) |
| Re-index cùng `doc_id` | Cập nhật hash, version | Xóa vector cũ theo `doc_id`, add lại | File mới |

---

## 6. File upload & `storage_path`

- Đường dẫn lưu trong DB là **relative** (ví dụ `uploads/...`) — `DATA_DIR` ghép khi đọc file (index, hash).
- **Backup:** copy cả `data/` (SQLite + `chroma/` + `uploads/`) để có thể khôi phục đúng trạng thái.

---

## 7. Backup & an toàn dữ liệu

- Script: `scripts/backup_rag_data.ps1` / `backup_rag_data.sh`.
- Chi tiết triển khai: [08-trien-khai-san-xuat.md](08-trien-khai-san-xuat.md) (mục backup).

---

## 8. Nâng cấp sau (PostgreSQL / vector managed)

- **PostgreSQL:** Đổi `create_engine` trong `database.py` — giữ ORM nếu có thể.
- **Vector DB khác (Qdrant, Pinecone, …):** Thay adapter trong `chroma_store.py` — giữ contract `query` + metadata `doc_id`.

---

## 9. File liên quan trong repo

| File | Nội dung |
|------|----------|
| `rag_product/settings.py` | `DATA_DIR`, `SQLITE_PATH`, `CHROMA_DIR`, `CHROMA_COLLECTION_NAME` |
| `rag_product/database.py` | Engine, session, `init_db`, PRAGMA FK |
| `rag_product/models_sql.py` | Bảng `documents` |
| `rag_product/models_chat.py` | `conversations`, `chat_messages` |
| `rag_product/models_audit.py` | `audit_events` |
| `rag_product/chroma_store.py` | PersistentClient, collection, query |
