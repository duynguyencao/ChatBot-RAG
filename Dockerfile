# API RAG — image tối giản cho triển khai (xem docs/08-trien-khai-san-xuat.md)
FROM python:3.12-slim-bookworm

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Dữ liệu SQLite + Chroma + upload: mount volume tại /app/data khi chạy container
EXPOSE 8000

CMD ["uvicorn", "rag_product.api:app", "--host", "0.0.0.0", "--port", "8000"]
