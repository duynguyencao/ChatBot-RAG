# Mục lục tài liệu (từ cơ bản → hoàn thiện sản phẩm)

Thứ tự đọc gợi ý cho người mới và khi triển khai production. Tên file dùng **tiền tố số** `01` … `11` trong thư mục `docs/`.

---

## Phần A — Nền tảng RAG & pipeline

| # | Tài liệu | Nội dung |
|---|----------|----------|
| **1** | [01-tung-buoc-rag-buoc-1.md](01-tung-buoc-rag-buoc-1.md) | Thực hành từng bước: PDF → chunk → embed → hỏi (CLI) |
| **2** | [02-du-lieu-va-pipeline-rag-nang-cao.md](02-du-lieu-va-pipeline-rag-nang-cao.md) | Khái niệm nâng cao: metadata, hybrid, đánh giá chất lượng |

---

## Phần B — Sản phẩm API & dữ liệu

| # | Tài liệu | Nội dung |
|---|----------|----------|
| **3** | [03-rag-product-api-va-kien-truc.md](03-rag-product-api-va-kien-truc.md) | FastAPI, SQLite, Chroma, upload, index, query đơn lượt |
| **4** | [04-trai-nghiem-rag-chat-va-session.md](04-trai-nghiem-rag-chat-va-session.md) | Chat đa lượt, phiên hội thoại, rewrite, multi-query |
| **5** | [05-rag-chat-ui-va-api.md](05-rag-chat-ui-va-api.md) | Endpoint chat, Streamlit, biến môi trường |

---

## Lưu trữ & schema (tham chiếu chi tiết)

| # | Tài liệu | Nội dung |
|---|----------|----------|
| **10** | [10-co-so-du-lieu-va-luu-tru.md](10-co-so-du-lieu-va-luu-tru.md) | SQLite (bảng), Chroma (vector), file upload, đồng bộ DB ↔ vector, backup |

---

## Phần C — Chất lượng, vận hành, bảo mật, triển khai

| # | Tài liệu | Nội dung |
|---|----------|----------|
| **6** | [06-chat-luong-van-hanh-va-cau-hinh.md](06-chat-luong-van-hanh-va-cau-hinh.md) | Đánh giá/regression, logging, rate limit, cấu hình dev/staging/prod, secret |
| **7** | [07-bao-mat-da-nguoi-dung-va-audit.md](07-bao-mat-da-nguoi-dung-va-audit.md) | Đăng nhập/RBAC (lộ trình), API key, audit, compliance |
| **8** | [08-trien-khai-san-xuat.md](08-trien-khai-san-xuat.md) | Docker, HTTPS, backup vector store + DB, WebSocket (gợi ý) |

---

## Phần D — Giao diện web (SPA)

| # | Tài liệu | Nội dung |
|---|----------|----------|
| **9** | [09-frontend-react-vite.md](09-frontend-react-vite.md) | Frontend **React + Vite** + FastAPI (proxy dev, build production) |

---

## Phần E — Tổng quan sản phẩm & công nghệ (đọc một lần)

| # | Tài liệu | Nội dung |
|---|----------|----------|
| **11** | [11-san-pham-cong-nghe-tu-dau-den-cuoi.md](11-san-pham-cong-nghe-tu-dau-den-cuoi.md) | **Lộ trình từ pipeline → API → chat → React → vận hành**; bảng stack; sơ đồ kiến trúc |

---

## Tài liệu ngoài `docs/`

| # | Tài liệu | Ghi chú |
|---|----------|---------|
| **—** | [README.md](../README.md) (thư mục gốc) | Điểm vào nhanh, lệnh chạy, link mục lục và doc **11** |

---

*Khi thêm file mới, tiếp tục đánh số hoặc bổ sung bảng phù hợp.*
