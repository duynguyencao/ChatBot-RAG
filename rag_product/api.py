"""
FastAPI — lớp REST cho RAG thương mại: quản lý tài liệu + query có ngữ cảnh.

Luồng tổng quát:
- **Upload / phiên bản mới**: lưu file → ghi SQLite → `index_document` (embed + Chroma).
- **Xóa**: đánh dấu `deleted_at` + xóa vector trong Chroma (tránh retrieve nhầm).
- **Query**: embed câu hỏi → Chroma top-k → lọc doc chưa xóa → Gemini sinh câu trả lời.

Chạy: `uvicorn rag_product.api:app --reload` hoặc `python run_rag_api.py`
Tài liệu: `docs/00-muc-luc-tai-lieu.md` — mục lục; vận hành: `docs/06-chat-luong-van-hanh-va-cau-hinh.md`.
"""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from rag_product.audit_service import log_audit_event, mask_api_key_header
from rag_product.chat_routes import chat_router
from rag_product.config import get_settings, rate_limit_string
from rag_product.database import get_db, init_db
from rag_product.deps import ensure_env, get_gemini_api_key, get_genai_client, get_vector_store
from rag_product.indexer import index_document, save_uploaded_file
from rag_product.limiter import limiter
from rag_product.logging_setup import setup_logging
from rag_product.middleware_http import OptionalApiKeyMiddleware, RequestIdMiddleware
from rag_product.models_sql import Document
from rag_product.request_context import get_request_id
from rag_product.retrieval_core import retrieve_contexts_for_rag
from rag_product.schemas import DocumentOut, IndexResult, QueryRequest, QueryResponse
from rag_product.settings import MAX_UPLOAD_BYTES
from rag_steps.step_generation import answer_with_context

logger = logging.getLogger(__name__)

# Giới hạn SlowAPI cho POST /query — số phút đọc từ `RATE_LIMIT_QUERY_PER_MIN`
_QUERY_RATE = rate_limit_string(get_settings().rate_limit_query_per_min)


def _doc_to_out(doc: Document) -> DocumentOut:
    """Chuyển ORM → schema Pydantic trả về JSON (OpenAPI)."""
    return DocumentOut(
        id=doc.id,
        source_name=doc.source_name,
        mime_type=doc.mime_type,
        version=doc.version,
        department=doc.department,
        tags=doc.tags_list(),
        content_hash=doc.content_hash,
        storage_path=doc.storage_path,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        deleted=doc.deleted_at is not None,
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    """
    Vòng đời ứng dụng: cấu hình logging (request id), tạo bảng SQLite nếu thiếu.
    """
    ensure_env()
    setup_logging()
    init_db()
    yield


app = FastAPI(
    title="RAG Product API",
    description="Quản lý tài liệu + Chroma + Gemini — xem docs/00-muc-luc-tai-lieu.md",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Middleware: Starlette gọi **middleware thêm sau cùng** trước khi vào route — thêm CORS cuối cùng
# để preflight trình duyệt xử lý trước (ngoài cùng).
_cfg = get_settings()
app.add_middleware(RequestIdMiddleware)
app.add_middleware(OptionalApiKeyMiddleware)
if _cfg.cors_origin_list():
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cfg.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(chat_router)


@app.get("/health")
def health():
    """Healthcheck cho load balancer / Docker; không gọi Gemini (nhanh)."""
    return {"status": "ok", "app_env": get_settings().app_env}


@app.post("/api/v1/documents", response_model=DocumentOut)
async def upload_document(
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    department: str = Form(""),
    tags_json: str = Form("[]"),
):
    """
    Tạo **tài liệu mới**: sinh `doc_id` UUID, `version=1`, lưu file dưới `data/uploads/...`.

    - `tags_json`: mảng JSON, ví dụ `["nhan-su","2026"]` — lưu trong cột `tags_json`.
    - Sau khi commit DB, gọi `index_document(..., force=True)` vì đây là lần index đầu.

    Lỗi index: trả 500 — file đã lưu nhưng vector có thể thiếu; vận hành thật nên dùng job retry.
    """
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File quá lớn")

    try:
        tags = json.loads(tags_json)
        if not isinstance(tags, list):
            tags = []
    except json.JSONDecodeError:
        tags = []

    doc_id = str(uuid.uuid4())
    version = 1
    rel, mime = save_uploaded_file(doc_id, version, file.filename or "upload.bin", data)

    doc = Document(
        id=doc_id,
        source_name=file.filename or "unknown",
        mime_type=mime,
        storage_path=rel,
        version=version,
        department=department.strip(),
    )
    doc.set_tags([str(t) for t in tags])
    db.add(doc)
    db.commit()
    db.refresh(doc)

    try:
        client = get_genai_client()
        store = get_vector_store()
        result = index_document(db, doc, client, store, force=True)
        logger.info("Index sau upload: %s", result)
    except Exception as e:
        logger.exception("Index lỗi sau upload")
        raise HTTPException(500, f"Index lỗi: {e}") from e

    db.refresh(doc)
    return _doc_to_out(doc)


@app.post("/api/v1/documents/{doc_id}/versions", response_model=DocumentOut)
async def upload_new_version(
    doc_id: str,
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
):
    """
    **Phiên bản mới** cùng `doc_id`: tăng `version`, lưu file vào thư mục `v{version}`.

    `content_hash` reset `None` trước index — `index_document` sẽ tính hash mới sau khi embed.

    Index xóa vector cũ theo `doc_id` trong Chroma rồi thêm chunk mới (xem `indexer.py`).
    """
    doc = db.get(Document, doc_id)
    if not doc or doc.deleted_at is not None:
        raise HTTPException(404, "Không tìm thấy tài liệu")

    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File quá lớn")

    doc.version += 1
    rel, mime = save_uploaded_file(doc_id, doc.version, file.filename or "upload.bin", data)
    doc.source_name = file.filename or doc.source_name
    doc.mime_type = mime
    doc.storage_path = rel
    doc.content_hash = None
    doc.updated_at = datetime.now(timezone.utc)
    db.add(doc)
    db.commit()
    db.refresh(doc)

    try:
        client = get_genai_client()
        store = get_vector_store()
        index_document(db, doc, client, store, force=True)
    except Exception as e:
        logger.exception("Index lỗi")
        raise HTTPException(500, f"Index lỗi: {e}") from e

    db.refresh(doc)
    return _doc_to_out(doc)


@app.get("/api/v1/documents", response_model=list[DocumentOut])
def list_documents(db: Annotated[Session, Depends(get_db)], include_deleted: bool = False):
    """
    Liệt kê metadata. Mặc định **ẩn** bản ghi đã soft-delete (`deleted_at` khác null).

    Sắp xếp theo `updated_at` giảm dần — tài liệu sửa gần nhất lên trước.
    """
    stmt = select(Document)
    if not include_deleted:
        stmt = stmt.where(Document.deleted_at.is_(None))
    stmt = stmt.order_by(Document.updated_at.desc())
    docs = db.scalars(stmt).all()
    return [_doc_to_out(d) for d in docs]


@app.get("/api/v1/documents/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: str, db: Annotated[Session, Depends(get_db)]):
    """Chi tiết một tài liệu theo `doc_id` (kể cả đã xóa mềm — client tự đọc `deleted`)."""
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Không tìm thấy")
    return _doc_to_out(doc)


@app.delete("/api/v1/documents/{doc_id}")
def delete_document(doc_id: str, db: Annotated[Session, Depends(get_db)]):
    """
    **Soft delete** trong DB + **xóa hết vector** của `doc_id` trong Chroma.

    Lý do xóa vector ngay: tránh query trả về chunk của tài liệu đã “xoá” (dù vẫn có lọc DB sau).
    """
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Không tìm thấy")
    doc.deleted_at = datetime.now(timezone.utc)
    db.add(doc)
    db.commit()
    get_vector_store().delete_by_doc_id(doc_id)
    return {"ok": True, "doc_id": doc_id}


@app.post("/api/v1/documents/{doc_id}/reindex", response_model=IndexResult)
def reindex_document(
    doc_id: str,
    db: Annotated[Session, Depends(get_db)],
    force: bool = False,
):
    """
    Gọi lại pipeline index (sau khi sửa tay file trên đĩa — hiếm — hoặc đổi model embedding).

    - `force=false`: nếu hash file = `content_hash` đã lưu → **skipped** (tiết kiệm API).
    - `force=true`: bỏ qua so sánh hash, embed lại toàn bộ.
    """
    doc = db.get(Document, doc_id)
    if not doc or doc.deleted_at is not None:
        raise HTTPException(404, "Không tìm thấy tài liệu")
    client = get_genai_client()
    store = get_vector_store()
    result = index_document(db, doc, client, store, force=force)
    return IndexResult(
        status=str(result.get("status", "")),
        chunks=int(result.get("chunks", 0)),
        message=str(result.get("message", "")),
    )


@app.post("/api/v1/query", response_model=QueryResponse)
@limiter.limit(_QUERY_RATE)
def query_rag(
    request: Request,
    body: QueryRequest,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Endpoint RAG đầy đủ:

    1. `embed_question` — cùng model/task với lúc index tài liệu (xem `rag_steps`).
    2. `Chroma.query` — vector gần nhất; `where` lọc `department` nếu client gửi.
    3. Lọc bỏ chunk thuộc `doc_id` đã soft-delete (đồng bộ DB ↔ vector).
    4. `answer_with_context` — Gemini chỉ trả lời dựa trên các đoạn đã chọn.

    Trả về `sources` để UI hiển thị trích dẫn (tên file, chunk index, distance).
    """
    if not get_gemini_api_key():
        raise HTTPException(503, "Chưa cấu hình GEMINI_API_KEY")

    client = get_genai_client()
    store = get_vector_store()
    contexts, sources = retrieve_contexts_for_rag(
        db,
        client,
        store,
        body.question,
        body.top_k,
        body.department,
    )

    if not contexts:
        raise HTTPException(
            404,
            "Không tìm thấy chunk phù hợp (kho trống, lọc quá hẹp, hoặc tài liệu đã xóa).",
        )

    answer = answer_with_context(client, body.question, contexts)
    try:
        doc_ids = sorted({str(s.get("doc_id")) for s in sources if s.get("doc_id")})
        log_audit_event(
            db,
            kind="rag_query",
            path=str(request.url.path),
            request_id=get_request_id(),
            actor_hint=mask_api_key_header(request.headers.get("X-API-Key")),
            summary=body.question[:500],
            meta={"doc_ids": doc_ids, "top_k": body.top_k},
        )
    except Exception:
        logger.warning("Ghi audit thất bại (bỏ qua)", exc_info=True)

    return QueryResponse(answer=answer, sources=sources)


@app.get("/")
def root():
    """Gợi ý đường dẫn hữu ích cho người mới mở trang gốc."""
    return {
        "docs": "/docs",
        "health": "/health",
        "documentation_index": "docs/00-muc-luc-tai-lieu.md",
    }
