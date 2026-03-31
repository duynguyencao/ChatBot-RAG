# Chất lượng & vận hành (đánh giá, logging, quota, cấu hình)

Tài liệu đi kèm code: `rag_product/config.py`, `logging_setup.py`, `middleware_http.py`, `limiter.py`, `scripts/eval_rag_regression.py`.

---

## 1. Đánh giá & regression

### Vấn đề

Đổi **prompt** (`rag_steps/step_generation.py`), **model** (`rag_steps/config.py`), hoặc **chunking** có thể làm lệch câu trả lời — cần bộ **Q&A mẫu** và chạy lại sau mỗi thay đổi.

### Cách làm trong repo

1. Sao chép `data/eval/golden_qa.example.json` → `data/eval/golden_qa.json` (không commit nếu chứa nội dung nhạy cảm — thư mục `data/` đã `.gitignore`).
2. Điền các `cases` với `question`, `expect_answer_contains_any` (mảng chuỗi — khớp **một** chuỗi là PASS).
3. **API đang chạy**, gọi:

   ```bash
   python scripts/eval_rag_regression.py --base-url http://127.0.0.1:8080 --golden data/eval/golden_qa.json
   ```

4. Nếu bật `RAG_API_KEYS`.

   ```bash
   set RAG_API_KEY=your-key
   ```

Heuristic này **không** thay thế đánh giá LLM-as-judge hay benchmark có nhãn — phù hợp **smoke/regression** nhanh.

---

## 2. Logging & correlation id

- **Log**: `setup_logging()` trong `lifespan` — format có `request_id`, level `LOG_LEVEL`.
- **Request ID**: middleware gán `X-Request-ID` (hoặc nhận từ client) và đưa vào context để mọi log cùng một lượt dùng chung id.
- **Giám sát lỗi**: tích hợp với APM (Sentry, Datadog, OpenTelemetry) là bước tiếp theo — hiện chuẩn bị sẵn log `stdout` cho Docker/Kubernetes.

---

## 3. Giới hạn tốc độ (quota)

- **SlowAPI** + `limiter` — giới hạn theo **IP** (`get_remote_address`).
- Biến môi trường:
  - `RATE_LIMIT_QUERY_PER_MIN` — `POST /api/v1/query`
  - `RATE_LIMIT_CHAT_PER_MIN` — `POST .../conversations/.../messages`
  - `RATE_LIMIT_DEFAULT_PER_MIN` — dự phòng mở rộng
- Đặt sau **reverse proxy** tin cậy và cấu hình `X-Forwarded-For` đúng nếu cần giới hạn theo IP thật của client.

---

## 4. Cấu hình theo môi trường

| Biến | Ý nghĩa |
|------|---------|
| `APP_ENV` | `dev` \| `staging` \| `prod` — trả về trong `/health`, dùng để tắt chi tiết lỗi ở client (mở rộng sau) |
| `LOG_LEVEL` | `DEBUG`, `INFO`, … |
| `CORS_ORIGINS` | Danh sách origin (cách nhau dấu phẩy), ví dụ Streamlit `http://127.0.0.1:8501` |

Xem đầy đủ: [`.env.example`](../.env.example).

---

## 5. Bảo mật secret (key không lộ client)

- **`GEMINI_API_KEY`**: chỉ trên **server** hoặc secret manager — **không** đưa vào Streamlit/SPA build.
- **Streamlit / trình duyệt**: chỉ gọi API backend; backend giữ Gemini. Nếu bật **`RAG_API_KEYS`**, gửi `X-API-Key` từ **server-side BFF** hoặc biến môi trường máy chạy Streamlit (không hard-code trong repo).

---

## 6. File liên quan

| File | Vai trò |
|------|---------|
| `rag_product/config.py` | `Settings` / `get_settings()` |
| `rag_product/logging_setup.py` | Format log + `request_id` |
| `rag_product/request_context.py` | ContextVar request id |
| `rag_product/middleware_http.py` | Request id + API key tùy chọn |
| `rag_product/limiter.py` | SlowAPI |
| `scripts/eval_rag_regression.py` | Regression golden JSON |
