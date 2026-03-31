# chatRAG

RAG (Retrieval-Augmented Generation) với **FastAPI**, **SQLite**, **Chroma**, **Gemini** — upload tài liệu, index, hỏi đáp và chat đa lượt có trích nguồn.

## Tài liệu (theo thứ tự)

**[docs/00-muc-luc-tai-lieu.md](docs/00-muc-luc-tai-lieu.md)** — mục lục đầy đủ (`01` … `11`).

- **Tổng quan công nghệ & lộ trình sản phẩm:** [docs/11-san-pham-cong-nghe-tu-dau-den-cuoi.md](docs/11-san-pham-cong-nghe-tu-dau-den-cuoi.md)
- **DB & lưu trữ:** [docs/10-co-so-du-lieu-va-luu-tru.md](docs/10-co-so-du-lieu-va-luu-tru.md)

## Chạy nhanh

```bash
pip install -r requirements.txt
copy .env.example .env   # điền GEMINI_API_KEY
python run_rag_api.py
```

Swagger: `http://127.0.0.1:8080/docs` (mặc định cổng **8080**; đặt `RAG_API_PORT` nếu cần khác — tránh lỗi cổng 8000 trên một số máy Windows).

## Frontend React (Vite)

```bash
cd frontend
npm install
npm run dev
```

Cần API đang chạy + `CORS_ORIGINS` có `http://127.0.0.1:5173`. Chi tiết: **[docs/09-frontend-react-vite.md](docs/09-frontend-react-vite.md)**.

## Script tiện ích

- `scripts/check_gemini_key.py` — kiểm tra API key  
- `scripts/eval_rag_regression.py` — regression theo `data/eval/golden_qa.json`  
- `scripts/backup_rag_data.ps1` / `scripts/backup_rag_data.sh` — sao lưu thư mục `data/`
