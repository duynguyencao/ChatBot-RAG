# Triển khai: Docker, HTTPS, backup vector store

---

## 1. API backend (REST)

- **REST**: `rag_product.api:app` — OpenAPI `/docs`.
- **WebSocket**: **chưa** triển khai trong repo; lộ trình streaming token: WebSocket hoặc **SSE** (`EventSourceResponse`) — giữ nguyên REST cho tương thích.

---

## 2. Docker

- **Dockerfile** (thư mục gốc): image Python, chạy `uvicorn` cổng `8000`.
- **docker-compose.yml**: mount `./data:/app/data` — giữ SQLite + Chroma + uploads.

```bash
cp .env.example .env
# Điền GEMINI_API_KEY
docker compose up --build
```

Mở `http://127.0.0.1:8000/docs` (map `8000` trong `docker-compose`; khác với `python run_rag_api.py` trên máy local — mặc định **8080**).

---

## 3. HTTPS (production)

- **Không** tự bật TLS trong uvicorn cho production nhiều instance — dùng **reverse proxy**:
  - **Nginx**, **Caddy**, **Traefik**, **AWS ALB**, **Cloudflare** — terminate TLS, chuyển HTTP nội bộ tới container.
- Cấu hình `X-Forwarded-For` / `X-Forwarded-Proto` để rate limit và log đúng IP gốc.

---

## 4. Backup vector store + SQLite

Dữ liệu cần sao lưu định kỳ:

| Thành phần | Đường dẫn |
|------------|-----------|
| SQLite | `data/rag_product.db` |
| Chroma persistent | `data/chroma/` |
| File upload | `data/uploads/` |

Script (chạy từ thư mục gốc repo):

- Windows: `scripts/backup_rag_data.ps1` → tạo zip trong `backups/`
- Linux/macOS: `bash scripts/backup_rag_data.sh` → tạo `backups/rag-data-*.tar.gz`

**Lưu ý**: dừng ghi hoặc snapshot nhất quán nếu có tải cao (hoặc copy khi traffic thấp).

---

## 5. Mở rộng vận hành

| Chủ đề | Gợi ý |
|--------|--------|
| PostgreSQL | Thay connection string trong `database.py` |
| Chroma → managed | Pinecone, Qdrant, Weaviate — đổi adapter trong `chroma_store.py` |
| Queue index | Celery/RQ + worker — upload không chặn HTTP |
| Giám sát | Prometheus metrics + Grafana; log tập trung (Loki, ELK) |

---

## 6. File liên quan

| File | Vai trò |
|------|---------|
| `Dockerfile` | Image API |
| `docker-compose.yml` | Chạy nhanh + volume `data/` |
| `.dockerignore` | Giảm context build |
| `scripts/backup_rag_data.*` | Sao lưu thư mục `data/` |
