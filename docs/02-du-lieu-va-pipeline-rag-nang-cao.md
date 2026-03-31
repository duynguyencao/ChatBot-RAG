# Dữ liệu & pipeline RAG nâng cao

Tài liệu mô tả **công nghệ** và **cách triển khai** cho ba nhóm yêu cầu:

1. Quản lý tài liệu (upload, xóa, phiên bản, metadata).
2. Lưu embedding bền (vector DB) và **re-index** khi tài liệu thay đổi.
3. Định dạng đầu vào: Word/HTML, PDF scan (OCR), bảng/hình (multimodal).

---

## 1. Quản lý tài liệu

### 1.1 Mục tiêu

- Mỗi file (hoặc “tài liệu logic”) có **định danh ổn định** (`doc_id`), không phụ thuộc đường dẫn tạm trên ổ đĩa.
- Có thể **thêm / xóa / cập nhật** mà không làm hỏng vector store.
- **Metadata** phục vụ lọc khi retrieve (theo phòng ban, loại tài liệu, ngày hiệu lực) và hiển thị nguồn cho người dùng.

### 1.2 Metadata đề xuất (schema tối thiểu)

| Trường | Ý nghĩa |
|--------|---------|
| `doc_id` | UUID hoặc chuỗi duy nhất do hệ thống cấp. |
| `source_name` | Tên hiển thị (tên file gốc). |
| `storage_uri` | Vị trí lưu blob: `s3://...`, `file:///...`, hoặc path DB. |
| `mime_type` | `application/pdf`, `application/vnd...word`, `text/html`, ... |
| `version` | Số nguyên hoặc chuỗi semver tăng dần mỗi lần upload mới. |
| `content_hash` | Hash nội dung (SHA-256) sau khi chuẩn hóa — dùng để phát hiện “file đổi nhưng tên giữ nguyên”. |
| `created_at` / `updated_at` | Thời điểm tạo / cập nhật bản ghi. |
| `owner_id` / `department` / `tags` | Phục vụ **phân quyền** và filter metadata khi query. |

Metadata này lưu ở **cơ sở dữ liệu quan hệ** (PostgreSQL, SQLite) hoặc document store; **vector DB** chỉ cần subset (thường `doc_id`, `chunk_index`, `version`, vài field filter).

### 1.3 Luồng upload

1. Client gửi file → API nhận multipart hoặc URL signed upload.
2. Lưu **object** vào object storage (MinIO, S3, Azure Blob) hoặc thư mục có backup.
3. Tạo bản ghi `documents` với `doc_id`, metadata, `version=1`, `content_hash` (sau khi có text hoặc hash file nhị phân tùy chính sách).
4. Đưa job **index** vào hàng đợi (Redis queue, Celery, v.v.) hoặc index đồng bộ nếu nhỏ.
5. Pipeline index (mục 2) đọc file → chunk → embed → ghi vector DB.

### 1.4 Xóa tài liệu

- **Soft delete**: đánh dấu `deleted_at` trong DB; khi retrieve **lọc bỏ** `doc_id` đã xóa; sau đó job nền **xóa vector** theo `doc_id`.
- **Hard delete**: xóa object storage + xóa vector theo `doc_id` + xóa dòng DB.

Vector store phải hỗ trợ **xóa theo filter** (`where doc_id = ...`) hoặc xóa theo id từng chunk nếu DB thiết kế theo chunk id.

### 1.5 Phiên bản (versioning)

- Mỗi lần upload **file mới thay thế** cùng `doc_id` (hoặc tạo `doc_id` mới và “thay thế” bản cũ trong UI): tăng `version`.
- **Vector cũ** của `doc_id` đó phải được **thay thế hoàn toàn**:
  - Cách A: xóa toàn bộ vector có `doc_id` + index lại bản mới.
  - Cách B: giữ nhiều version trong DB nhưng retrieve chỉ lấy `version = latest` (phức tạp hơn, ít dùng trừ khi cần audit từng bản).

Thực tế MVP: **một `doc_id` — một tập vector đang hiệu lực**; khi có version mới → **purge + re-index**.

---

## 2. Lưu embedding bền & vector database

### 2.1 Vì sao cần vector DB

- MVP giữ vector trong **RAM** không phù hợp khi: nhiều file, nhiều chunk, cần **khởi động lại** server mà không embed lại hết.
- Vector DB cung cấp: **lưu bền**, **tìm kiếm gần đúng (ANN)** nhanh trên triệu vector, **metadata filter** (theo `doc_id`, `department`).

### 2.2 Lựa chọn công nghệ (tóm tắt)

| Giải pháp | Ưu điểm | Ghi chú |
|-----------|---------|---------|
| **Chroma** | Nhẹ, nhúng app, dev nhanh | Phù hợp prototype / nhỏ; scale lớn cần đánh giá lại. |
| **Qdrant** | API rõ, filter mạnh, Docker dễ | Phổ biến cho RAG self-host. |
| **Weaviate / Milvus** | Scale cluster | Doanh nghiệp có vận hành infra. |
| **PostgreSQL + pgvector** | Một DB cho metadata + vector | Giảm số thành phần; cần tune index (IVFFlat, HNSW). |
| **Pinecone / cloud** | Không tự host | Chi phí theo usage. |

**Embedding** vẫn do service của bạn (ví dụ Gemini `embed_content`) tính ra vector rồi **upsert** vào DB; vector DB **không** thay thế bước embedding.

### 2.3 Gói dữ liệu tối thiểu mỗi vector (một chunk)

- `id`: id chunk duy nhất (ví dụ `uuid` hoặc `doc_id + chunk_index + version`).
- `vector`: mảng float (cùng chiều với model embedding).
- `metadata`: ít nhất `doc_id`, `chunk_index`, `source_name`, `version`, các field filter (`department`, …).
- (Tuỳ chọn) `text`: lưu luôn nội dung chunk để trả nguồn không cần đọc lại file — trade-off dung lượng.

### 2.4 Re-index khi file đổi (không embed lại cả kho)

**Ý tưởng:** chỉ xử lý **tài liệu thay đổi** hoặc **chưa có vector**.

1. **So sánh hash**
   - Khi upload / định kỳ quét: tính `content_hash` (trên nội dung text sau extract, hoặc hash file nhị phân).
   - Nếu `content_hash` trùng bản đã index → **bỏ qua**.
   - Nếu khác → đánh dấu `needs_reindex` cho `doc_id`.

2. **Re-index một `doc_id`**
   - Xóa vector cũ có `doc_id` đó (hoặc `doc_id` + `version` cũ).
   - Chạy lại: extract → chunk → embed → upsert.

3. **Job nền**
   - Hàng đợi chứa `doc_id` cần index; worker giới hạn song song để không vượt quota API embedding.

4. **Incremental toàn kho (hiếm khi cần)**
   - Đổi **model embedding** → toàn bộ vector cũ không còn tương thích → **re-embed toàn kho** (một lần migration). Đây là ngoại lệ, không phải “mỗi lần chạy app”.

---

## 3. Định dạng đầu vào

### 3.1 Word (`.docx`)

- **Thư viện**: `python-docx` đọc đoạn văn; hoặc framework **Unstructured**, **LlamaIndex** loaders.
- **Hạn chế**: layout phức tạp, text box — có thể cần chuyển PDF rồi OCR hoặc export HTML.
- **Pipeline**: `.docx` → text (theo đoạn) → cùng bước chunk như PDF.

### 3.2 HTML

- **BeautifulSoup** / **lxml**: bỏ `script`/`style`, lấy text; hoặc giữ cấu trúc heading để chunk theo `h1`–`h3` (chunk ngữ nghĩa tốt hơn cắt theo ký tự).
- **Metadata**: URL, `title`, `fetched_at` nếu crawl web nội bộ.

### 3.3 PDF scan (không có text layer)

- **OCR**: Tesseract (`pytesseract` + `pdf2image`), hoặc **Google Document AI**, **Azure Form Recognizer**, **AWS Textract** — độ chính xác và chi phí khác nhau.
- Luồng: PDF → ảnh từng trang → OCR → text → chunk → embed.
- **Lưu ý**: OCR sai chữ → retrieve kém; nên lưu **confidence** hoặc **review** tài liệu quan trọng.

### 3.4 Bảng, hình (multimodal)

- **Bảng trong PDF**: một số extractor trả CSV-like; hoặc multimodal embedding (ảnh + text) nếu dùng model hỗ trợ.
- **Hình ảnh**: caption bằng **vision model** (mô tả ảnh) rồi đưa mô tả vào text index; hoặc **embedding đa phương thức** (Gemini có embedding multimodal trong một số model — cần đọc bản doc API tại thời điểm triển khai).
- **Chiến lược MVP**: ưu tiên **text**; hình chỉ index khi có nhu cầu rõ (tài liệu kỹ thuật, catalogue).

---

## 4. Kiến trúc tổng thể gợi ý

```mermaid
flowchart LR
  subgraph ingest [Ingestion]
    U[Upload API]
    O[Object storage]
    M[(Metadata DB)]
    Q[Queue]
  end
  subgraph index [Indexing workers]
    E[Extract / OCR]
    C[Chunk]
    Emb[Embed API]
    V[(Vector DB)]
  end
  subgraph query [Query]
    Qry[User question]
    Emb2[Embed query]
    V --> Ret[Retrieve top-k]
    Emb2 --> Ret
    Ret --> LLM[LLM + context]
  end
  U --> O
  U --> M
  M --> Q
  Q --> E
  O --> E
  E --> C --> Emb --> V
```

- **Tách** đường **ghi** (ingest/index) và **đọc** (query) giúp scale và retry độc lập.

---

## 5. Rủi ro và thứ tự triển khai gợi ý

1. **Bước 1**: Metadata DB + object storage + `doc_id` + xóa/re-index theo `doc_id`.
2. **Bước 2**: Tích hợp **một** vector DB (Chroma local hoặc Qdrant Docker) + upsert/delete theo filter.
3. **Bước 3**: Hash + job queue cho re-index tăng dần.
4. **Bước 4**: Thêm loader Word/HTML; OCR và multimodal khi có yêu cầu thực tế.

---

## 6. Liên kết & triển khai trong repo `chatRAG`

- **Lõi RAG (CLI):** `rag_steps/` — PDF text → chunk → embed → retrieve → generate.
- **Tầng sản phẩm:** `rag_product/` — FastAPI + SQLite (metadata, phiên bản, hash) + Chroma (vector bền) + extract PDF / DOCX / HTML (OCR PDF scan tùy chọn). Chi tiết vận hành: **[03-rag-product-api-va-kien-truc.md](03-rag-product-api-va-kien-truc.md)**.

---

*Tài liệu mang tính định hướng kỹ thuật; khi chọn cụ thể vector DB và cloud, cần đối chiếu phiên bản API và giới hạn quota embedding/LLM của nhà cung cấp.*
