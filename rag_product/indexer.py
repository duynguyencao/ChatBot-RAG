"""
Index / re-index: trích text → chunk → embed (Gemini) → ghi Chroma.

Luong chinh:
1. Doc file tu disk (duong dan trong `Document.storage_path` la tuong doi tu `data/`).
2. So sanh SHA-256 voi `content_hash` — neu giong va khong `force` thi skip (tiet kiem API).
3. `extract_text` → `chunk_text` (rag_steps) → `embed_documents` (rag_steps).
4. Xoa vector cu theo `doc_id` trong Chroma, roi add batch chunk moi.
5. Cap nhat `content_hash` trong SQLite.

Luu y: `department` rong duoc luu trong metadata Chroma la `_none_` de co gia tri filter
on dinh (tranh o trong metadata).
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from google import genai
from sqlalchemy.orm import Session

from rag_product.chroma_store import ChromaVectorStore
from rag_product.extractors import extract_text
from rag_product.models_sql import Document
from rag_product.settings import DATA_DIR, UPLOADS_DIR
from rag_steps.step_chunk import chunk_text
from rag_steps.step_embedding import embed_documents

logger = logging.getLogger(__name__)


def file_sha256(path: Path) -> str:
    """
    Hash SHA-256 toan bo file theo block 1MB — phu hop file lon ma khong doc het vao RAM.

    Dung de phat hien thay doi noi dung: hash khac => can index lai (neu khong force skip).
    """
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def absolute_upload_path(rel: str) -> Path:
    """Ghep `DATA_DIR` voi duong dan luu trong DB (vi du `uploads/...`)."""
    return DATA_DIR / rel


def index_document(
    db: Session,
    doc: Document,
    genai_client: genai.Client,
    store: ChromaVectorStore,
    *,
    force: bool = False,
) -> dict[str, str | int]:
    """
    Thuc hien index mot ban ghi Document.

    - `force=True`: bo qua so sanh hash (ep index lai, vi du sau khi doi cau hinh chunk).
    - `force=False`: neu hash file khong doi so voi `doc.content_hash` => khong goi API embed.

    Returns:
        dict { status, chunks, message } — status: indexed | skipped | error
    """
    path = absolute_upload_path(doc.storage_path)
    if not path.is_file():
        return {"status": "error", "chunks": 0, "message": f"Không tìm thấy file: {path}"}

    digest = file_sha256(path)
    if not force and doc.content_hash == digest:
        return {
            "status": "skipped",
            "chunks": 0,
            "message": "Hash không đổi — bỏ qua re-index.",
        }

    try:
        text = extract_text(path, doc.mime_type)
    except Exception as e:
        logger.exception("Extract lỗi")
        return {"status": "error", "chunks": 0, "message": str(e)}

    if not text.strip():
        return {"status": "error", "chunks": 0, "message": "Không trích được văn bản."}

    chunks = chunk_text(text)
    if not chunks:
        return {"status": "error", "chunks": 0, "message": "Chunk rỗng."}

    embeddings = embed_documents(genai_client, chunks)

    # Xóa toàn bộ vector cũ của doc_id (mọi version cũ trong Chroma)
    store.delete_by_doc_id(doc.id)

    dept = doc.department.strip() or "_none_"
    ids: list[str] = []
    metas: list[dict[str, str | int | float | bool]] = []
    for i, _ in enumerate(chunks):
        cid = f"{doc.id}_v{doc.version}_{i}"
        ids.append(cid)
        metas.append(
            {
                "doc_id": doc.id,
                "version": str(doc.version),
                "chunk_index": str(i),
                "source_name": doc.source_name,
                "department": dept,
            }
        )

    store.add_chunks(
        ids=ids,
        embeddings=embeddings,
        documents=chunks,
        metadatas=metas,
    )

    doc.content_hash = digest
    db.add(doc)
    db.commit()

    return {"status": "indexed", "chunks": len(chunks), "message": "OK"}


def save_uploaded_file(
    doc_id: str,
    version: int,
    filename: str,
    data: bytes,
) -> tuple[str, str]:
    """
    Ghi bytes nhan duoc tu UploadFile vao dia theo cau truc thu muc phien ban.

    Returns:
        (duong_dan_tuong_doi_tu DATA_DIR, mime doan tu duoi file)

    `safe_name` chi lay ten file — tranh path traversal (../).
    """
    safe_name = Path(filename).name
    folder = UPLOADS_DIR / doc_id / f"v{version}"
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / safe_name
    dest.write_bytes(data)
    rel = dest.relative_to(DATA_DIR).as_posix()
    suffix = dest.suffix.lower()
    mime = "application/octet-stream"
    if suffix == ".pdf":
        mime = "application/pdf"
    elif suffix == ".docx":
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif suffix in (".html", ".htm"):
        mime = "text/html"
    elif suffix == ".txt":
        mime = "text/plain"
    return rel, mime
