# Từng bước: RAG với PDF + Python + Gemini API

Tài liệu này **khớp với** package `rag_steps/` (mỗi bước một module). Sản phẩm gọi các bước này qua **`rag_product/`** (API upload + index + query); không còn script CLI riêng trong repo.

### Ánh xạ file ↔ bước

| Bước | File | Hàm / nội dung |
|------|------|----------------|
| Cấu hình model | `rag_steps/config.py` | `EMBED_MODEL`, `CHAT_MODEL` |
| 1 | `rag_steps/step_pdf.py` | `doc_text_from_pdf` |
| 2 | `rag_steps/step_chunk.py` | `chunk_text` |
| 3–4 | `rag_steps/step_embedding.py` | `embed_documents`, `embed_question` |
| 5 | `rag_steps/step_retrieval.py` | `cosine_similarity`, `retrieve_top_k` |
| 6 | `rag_steps/step_generation.py` | `answer_with_context` |

Import gọn: `from rag_steps import doc_text_from_pdf, chunk_text, ...` (xem `rag_steps/__init__.py`).

---

## Chuẩn bị (trước khi chạy)

| Việc | Ghi chú |
|------|---------|
| Python 3.10+ | Khuyến nghị dùng venv |
| Cài phụ thuộc | `pip install -r requirements.txt` |
| API key | [Google AI Studio](https://aistudio.google.com/apikey) → tạo key, ghi vào file `.env` (copy từ `.env.example`) |
| Biến môi trường | `GEMINI_API_KEY=...` — **không** commit file `.env` lên git |

---

## Bước 1 — Nạp tài liệu: từ PDF ra chuỗi văn bản

**Mục đích:** LLM và embedding làm việc trên **text**; PDF là định dạng đóng gói, cần **trích xuất** nội dung chữ.

**Trong code:** `rag_steps/step_pdf.py` — `doc_text_from_pdf()`

- Dùng **pypdf** (`PdfReader`) đọc từng trang, gọi `extract_text()`.
- Các trang được nối bằng hai ký tự xuống dòng để tách nhẹ giữa các trang.
- **Hạn chế:** PDF chỉ là **ảnh scan** (không có lớp text) thì `extract_text()` thường rỗng — cần OCR hoặc công cụ khác (ngoài phạm vi script này).

---

## Bước 2 — Chunking: chia văn bản thành các đoạn nhỏ

**Mục đích:** Không thể embed cả tài liệu dài một lần một cách hiệu quả; cần **đoạn vừa đủ** để:
- vừa giữ **ngữ cảnh cục bộ** (một đoạn văn liền mạch),
- vừa khớp giới hạn token / chi phí API.

**Trong code:** `rag_steps/step_chunk.py` — `chunk_text()`

- `chunk_size` (mặc định 1200 ký tự): độ dài tối đa mỗi đoạn.
- `overlap` (mặc định 200): phần **chồng lấp** giữa hai đoạn liên tiếp — giúp tránh **cắt giữa câu/ý** và tăng cơ hội câu hỏi “trúng” ít nhất một chunk có đủ thông tin.
- Cơ chế: cửa sổ trượt `start → end`, sau mỗi lần lùi `start` về `end - overlap`.

---

## Bước 3 — Embedding tài liệu (indexing / chỉ mục)

**Mục đích:** Chuyển mỗi đoạn text thành **vector số** (embedding) trong không gian nhiều chiều. Hai đoạn **gần nghĩa** thường có vector **gần nhau** (đo bằng cosine similarity).

**Trong code:** `rag_steps/step_embedding.py` — `embed_documents()`; model: `rag_steps/config.py` → `EMBED_MODEL`

- Model: `gemini-embedding-001` (theo tài liệu Gemini API; có thể đổi khi Google cập nhật).
- `task_type="RETRIEVAL_DOCUMENT"`: tối ưu cho **đoạn cần được tìm lại** (tài liệu nguồn).
- Gọi theo **lô** (`batch_size`, mặc định 64) để giảm số request và tránh vượt giới hạn.

**Đầu ra:** Danh sách vector, thứ tự **khớp** với danh sách chunk (quan trọng cho bước retrieve).

---

## Bước 4 — Embedding câu hỏi người dùng

**Mục đích:** Đưa câu hỏi vào **cùng không gian vector** với các chunk để so sánh “độ gần”.

**Trong code:** `rag_steps/step_embedding.py` — `embed_question()`

- Cùng model `EMBED_MODEL` với bước 3 (bắt buộc nhất quán).
- `task_type="QUESTION_ANSWERING"`: tối ưu cho **câu hỏi** trong kịch bản Q&A / chatbot (khác với embedding đoạn tài liệu).

---

## Bước 5 — Truy vấn (retrieval): chọn đoạn liên quan nhất

**Mục đích:** Tìm **top-k** chunk có vector **gần** vector câu hỏi nhất.

**Trong code:** `rag_steps/step_retrieval.py` — `cosine_similarity()`, `retrieve_top_k()`

- **Cosine similarity:** từ -1 đến 1; càng cao càng gần về hướng trong không gian (phù hợp embedding).
- Duyệt từng cặp (điểm, đoạn), sắp xếp giảm dần theo điểm, lấy `k` đoạn đầu (`--top-k` trên dòng lệnh).

**Lưu ý:** Đây là RAG **đơn giản** (in-memory, không vector DB). Khi dữ liệu lớn, bước tiếp theo thường là lưu vector vào Chroma/Qdrant/pgvector và dùng ANN search.

---

## Bước 6 — Sinh câu trả lời (generation)

**Mục đích:** LLM chỉ **tổng hợp** câu trả lời từ các đoạn đã chọn — không cần “nhớ” cả file.

**Trong code:** `rag_steps/step_generation.py` — `answer_with_context()`; model: `config.py` → `CHAT_MODEL`

- Prompt gom **ngữ cảnh** (các đoạn đánh số) + **câu hỏi**; hướng dẫn trả lời đúng theo tài liệu, không bịa khi thiếu thông tin.
- Gọi `generate_content` với model chat (ví dụ `gemini-2.5-flash`, cấu hình trong `rag_steps/config.py` → `CHAT_MODEL`).

---

## Luồng tổng hợp trong sản phẩm (`rag_product`)

1. Upload PDF (hoặc DOCX/HTML, …) qua `POST /api/v1/documents` — lưu file, index: extract → chunk → embed → Chroma (xem `rag_product/indexer.py`).
2. Hỏi qua `POST /api/v1/query` hoặc chat đa lượt — embed câu hỏi → retrieve từ Chroma → `answer_with_context` / `answer_with_context_and_history`.

Chạy API: `python run_rag_api.py` — chi tiết [03-rag-product-api-va-kien-truc.md](03-rag-product-api-va-kien-truc.md).

---

## Mở rộng (không có trong script hiện tại)

- Lưu vector + metadata vào **vector database** để không embed lại mỗi lần chạy.
- **Re-ranking** sau retrieve để chọn lại top đoạn chất lượng hơn.
- **Đánh giá** (ground truth Q&A) để tinh chỉnh `chunk_size`, `k`, và prompt.
