# Frontend React (Vite) + FastAPI

Thư mục **`frontend/`**: SPA **React 18 + TypeScript + Vite**, gọi REST API `rag_product` (chat đa lượt + nguồn).

---

## Giao diện

**Sidebar**

- **Khối giải thích:** bot trả lời từ tài liệu đã **upload** và server đã **index** (Chroma + SQLite).
- **Tài liệu:** upload `POST /api/v1/documents` (phòng ban, tags); danh sách `GET /api/v1/documents` (tuỳ chọn `include_deleted`); cập nhật phiên bản, xóa, reindex; metadata (hash, đường dẫn, thời gian) trong phần thu gọn.
- **Phiên chat:** tạo phiên kèm **phòng ban** (lọc retrieve — khớp `ConversationCreate.department`); danh sách hiển thị phòng ban từng phiên.
- **Trạng thái backend:** `GET /health` (proxy dev — xem dưới); ô **X-API-Key** nếu bật `RAG_API_KEYS`.

**Khu vực chính (main)**

- Hai tab: **Chat (phiên đã lưu)** — `POST /api/v1/conversations/{id}/messages` với `top_k`, rewrite, multi-query; **Hỏi nhanh** — `POST /api/v1/query` (không lưu hội thoại).
- Tin assistant: **Nguồn** (chunk); **Truy vấn retrieve (debug)** khi có `retrieval_query`.

Tổng quan stack và luồng sản phẩm: **[11-san-pham-cong-nghe-tu-dau-den-cuoi.md](11-san-pham-cong-nghe-tu-dau-den-cuoi.md)**.

---

## Chạy dev (hai terminal)

1. **Backend** (cổng mặc định **8080**):

   ```bash
   python run_rag_api.py
   ```

2. Trong `.env` gốc project (hoặc biến môi trường), bật CORS cho Vite:

   ```env
   CORS_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
   ```

   Khởi động lại API sau khi sửa.

3. **Frontend**:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

   Mở **http://127.0.0.1:5173** — Vite **proxy** request `/api/...` và **`/health`** → `http://127.0.0.1:8080` (không cần `VITE_API_BASE` khi dev).

Proxy target đổi cổng backend:

```bash
set VITE_PROXY_TARGET=http://127.0.0.1:8765
npm run dev
```

---

## API key (tuỳ chọn)

Nếu server bật `RAG_API_KEYS`, nhập key trong ô sidebar (lưu `localStorage`) — header `X-API-Key`. **Không** đưa `GEMINI_API_KEY` lên trình duyệt.

---

## Build production

```bash
cd frontend
npm run build
```

Thư mục `frontend/dist/` — phục vụ bằng Nginx / S3 / CDN. Đặt:

```env
VITE_API_BASE=https://api.ten-mien-cua-ban.com
```

rồi `npm run build` lại (URL API được embed vào bundle).

---

## Vue thay cho React

Có thể tạo `frontend-vue/` với `npm create vite@latest` chọn Vue — cùng pattern: proxy dev, `VITE_API_BASE` production, gọi `/api/v1/...` giống file `frontend/src/api.ts`.
