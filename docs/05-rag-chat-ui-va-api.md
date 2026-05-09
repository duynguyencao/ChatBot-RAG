# Chat đa lượt: API và giao diện Streamlit

Tài liệu đi kèm code trong `rag_product/chat_routes.py`, `rag_product/chat_service.py`, `streamlit_chat.py`. Thiết kế tổng quát: [04-trai-nghiem-rag-chat-va-session.md](04-trai-nghiem-rag-chat-va-session.md). **Mục lục tài liệu:** [00-muc-luc-tai-lieu.md](00-muc-luc-tai-lieu.md).

**Giao diện React (SPA) tách khỏi backend:** [09-frontend-react-vite.md](09-frontend-react-vite.md) — thư mục `frontend/`.

---

## Chạy nhanh

1. Cấu hình `.env` có `GEMINI_API_KEY` (và các biến embedding như phần còn lại của dự án).
2. Khởi động API:

   ```bash
   python run_rag_api.py
   # hoặc: uvicorn rag_product.api:app --reload --host 127.0.0.1 --port 8080
   ```

3. (Tuỳ chọn) Giao diện Streamlit:

   ```bash
   set RAG_API_BASE=http://127.0.0.1:8080
   set RAG_API_KEY=...   # nếu API bật RAG_API_KEYS
   streamlit run streamlit_chat.py
   ```

   Trên Linux/macOS: `export RAG_API_BASE=...` (và `RAG_API_KEY` nếu cần).

4. OpenAPI tương tác: `http://127.0.0.1:8080/docs` — nhóm tag **chat** (khớp cổng API).

---

## Endpoint

### `POST /api/v1/conversations`

Tạo phiên hội thoại mới.

**Body (JSON)**

| Trường | Kiểu | Mô tả |
|--------|------|--------|
| `title` | string hoặc null | Tiêu đề hiển thị; có thể để trống — server có thể gán sau từ câu đầu. |
| `department` | string | Filter retrieve mặc định (metadata `department` lúc index). Rỗng = không lọc. |

**Response:** `ConversationOut` — `id`, `title`, `department`, `created_at`, `updated_at`.

---

### `GET /api/v1/conversations`

Danh sách phiên, `updated_at` mới nhất trước.

**Query:** `limit` (mặc định 50, tối đa 200).

---

### `DELETE /api/v1/conversations/{conversation_id}`

Xóa phiên và toàn bộ tin nhắn trong phiên (FK `ON DELETE CASCADE` trên `chat_messages`, với SQLite đã bật `PRAGMA foreign_keys=ON` trong `database.py`).

**Response:** `{ "ok": true, "conversation_id": "..." }`

---

### `GET /api/v1/conversations/{conversation_id}/messages`

Toàn bộ tin trong phiên, thời gian tăng dần.

**Mỗi phần tử:** `ChatMessageOut`

| Trường | Mô tả |
|--------|--------|
| `role` | `"user"` hoặc `"assistant"` |
| `content` | Nội dung |
| `sources` | Danh sách dict: `doc_id`, `chunk_index`, `source_name`, `distance` |
| `retrieval_query` | Câu/các câu đưa vào embedding (một dòng hoặc JSON mảng nếu multi-query) |

---

### `POST /api/v1/conversations/{conversation_id}/messages`

Gửi **một** tin user; server retrieve + sinh assistant + lưu hai bản ghi.

**Body (JSON)**

| Trường | Mặc định | Mô tả |
|--------|-----------|--------|
| `content` | (bắt buộc) | Câu hỏi / tin nhắn |
| `top_k` | 5 | Số chunk tối đa sau khi gộp (single hoặc multi-query) |
| `use_rewrite` | true | Bật rewrite có điều kiện (heuristic: câu ngắn / đại từ khi có lịch sử) |
| `use_multi_query` | false | Sinh vài truy vấn con, Chroma nhiều lần, rồi merge |

**Response:** `SendMessageResponse`

- `user_message`, `assistant_message`: mỗi cái là `ChatMessageOut`.

**Lỗi:** `503` nếu thiếu API key; `404` nếu không có phiên hoặc không retrieve được chunk nào.

---

## Luồng xử lý (server)

1. Đọc lịch sử đã lưu → tạo `history` (cặp user/assistant hoàn chỉnh, giới hạn độ dài).
2. Nếu `use_rewrite` và heuristic cho phép → một lần gọi Gemini để **rewrite** câu truy vấn cho embedding.
3. Nếu `use_multi_query` → Gemini sinh vài câu → mỗi câu `retrieve_contexts_for_rag` → `merge_chunk_results` → cắt `top_k`.
4. Ngược lại → một lần `retrieve_contexts_for_rag`.
5. `answer_with_context_and_history` — câu trả lời chỉ dựa trên chunk, có thể tham chiếu ngắn hội thoại cho mạch lạc.
6. Ghi user + assistant; `sources_json` và `retrieval_query` trên tin assistant.

---

## Trích nguồn và “trang”

Hiện tại metadata gồm **tên file** (`source_name`) và **chunk_index**. Số **trang** PDF có thể bổ sung sau ở indexer (metadata `page`) — UI chỉ cần hiển thị thêm trường khi có.

---

## Endpoint RAG một lượt (không phiên)

`POST /api/v1/query` vẫn dùng chung `retrieve_contexts_for_rag` với chat — hành vi retrieve đồng nhất.
