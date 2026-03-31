# Trải nghiệm & sản phẩm: chat đa lượt, phiên hội thoại, rewrite & multi-query

Tài liệu mô tả **công nghệ**, **vấn đề cần giải quyết** và **cách triển khai** cho:

1. Giao diện chat (web/app), đa lượt, **trích nguồn** (đoạn + tên file; số trang nếu có metadata).
2. **Phiên / lịch sử** hội thoại (lưu DB hoặc local).
3. **Rewrite query** / **multi-query** khi câu hỏi phụ thuộc ngữ cảnh.

Triển khai mẫu trong repo: `rag_product/` (API) + `streamlit_chat.py` (UI). Chi tiết API: [05-rag-chat-ui-va-api.md](05-rag-chat-ui-va-api.md). **Mục lục tài liệu:** [00-muc-luc-tai-lieu.md](00-muc-luc-tai-lieu.md).

---

## 1. Giao diện chat & trích nguồn

### Vấn đề

- RAG một lượt (`POST /query`) chỉ phù hợp **một câu độc lập**; người dùng thường hỏi tiếp: *“Ý đó là gì?”*, *“So sánh với mục trên”* — cần **lịch sử** để hiểu và **hiển thị nguồn** để tin cậy.

### Công nghệ phổ biến

| Thành phần | Lựa chọn thị trường | Ghi chú |
|------------|---------------------|---------|
| UI gọn, Python | **Streamlit** | Nhanh cho MVP nội bộ; gọi API backend qua HTTP. |
| UI tách frontend | **React/Vue + FastAPI** | Sản phẩm công ty, UX tùy biến. |
| Trích nguồn | Metadata chunk (`source_name`, `chunk_index`, `doc_id`) + (tuỳ chọn) **số trang** nếu indexer lưu `page` khi extract PDF theo trang | Hiện tại repo dùng **tên file + chunk_index**; mở rộng trang sau. |

### Cách giải quyết

- Backend trả về JSON **mỗi lượt**: `answer` + `sources[]` (đã có ở `/query`).
- Chat đa lượt: lưu **mỗi tin nhắn** (user/assistant) + `sources_json` cho tin assistant; UI render bản copy có thể **mở rộng** (expander) để xem nguồn.

---

## 2. Phiên hội thoại & lịch sử

### Vấn đề

- Cần **định danh cuộc hội thoại** (`conversation_id`) để load/ghi tin nhắn theo thứ tự thời gian.

### Công nghệ

| Cách | Khi nào |
|------|---------|
| **SQLite / PostgreSQL** (bảng `conversations`, `chat_messages`) | Đa thiết bị, cần audit, backup. |
| **localStorage** (browser) | Chỉ demo một máy; không đồng bộ server. |

### Cách giải quyết (repo này)

- **Hai bảng**: `conversations` (tiêu đề, filter `department` mặc định tùy chọn), `chat_messages` (role, `content`, `sources_json`, `retrieval_query` để debug).

---

## 3. Rewrite query (để retrieve đúng)

### Vấn đề

- Câu hỏi **phụ thuộc ngữ cảnh** (*“nó”*, *“điều đó”*) embed trực tiếp sẽ **không khớp** vector tài liệu.

### Cách làm phổ biến

1. **Query rewriting**: Gọi LLM **có điều kiện** — đầu vào = vài lượt hội thoại gần nhất + câu mới; đầu ra = **một câu đứng tự tìm kiếm** (tiếng Việt rõ ràng) dùng cho `embed_content` + Chroma.
2. **HyDE** (tùy nâng cao): Tạo “đoạn giả định” rồi embed — không triển khai trong MVP này.

### Lưu ý

- Tăng **chi phí** (thêm 1 gọi LLM mỗi lượt nếu bật rewrite).
- Có thể **chỉ** rewrite khi phát hiện đại từ / câu ngắn (heuristic) — tùy sản phẩm.

---

## 4. Multi-query

### Vấn đề

- Một câu hỏi phức tạp có thể cần **nhiều góc nhìn** từ kho tài liệu.

### Cách làm phổ biến

1. LLM sinh **2–3 truy vấn** con từ câu hỏi (và lịch sử).
2. **Embed từng truy vấn** → Chroma `query` mỗi lần lấy top-k nhỏ.
3. **Gộp** kết quả: loại trùng chunk (theo `doc_id` + `chunk_index`), giữ **distance** tốt nhất, **sắp xếp** rồi lấy top-K cho prompt.

### Trade-off

- **Độ trễ và chi phí** tăng; nên bật tùy chọn (`use_multi_query`) hoặc chỉ với câu hỏi dài.

---

## 5. Sinh câu trả lời có lịch sử (generation)

- **Retrieve** dùng câu đã rewrite (hoặc gốc).
- **Generate** có thể đưa **vài lượt hội thoại gần** vào prompt (không thay thế tài liệu RAG) để câu trả lời **mạch lạc** (ví dụ “như đã nói ở trên…”).

---

## 6. Số trang trong trích dẫn

- **Hiện trạng**: chunk theo ký tự — không có số trang chính xác.
- **Hướng tốt hơn**: khi extract PDF **theo trang**, lưu `page` trong metadata Chroma; hoặc map `chunk_index` → trang bằng bảng offset (nâng cao).

---

## 7. Thứ tự triển khai gợi ý

1. DB + API `POST /conversations`, `POST .../messages` (chat một lượt có lưu).
2. UI Streamlit đọc/ghi qua API.
3. Bật **rewrite** (tùy chọn query param).
4. Bật **multi-query** (tùy chọn).
5. (Sau) trang PDF trong metadata.

---

*Tài liệu định hướng; tham số mặc định và endpoint cụ thể xem `docs/05-rag-chat-ui-va-api.md`.*
