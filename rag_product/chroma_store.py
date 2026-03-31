"""
Lớp lưu vector bền bằng Chroma `PersistentClient` — pattern phổ biến trong RAG Python.

Điểm quan trọng:
- Chroma **không** tự gọi Gemini: embedding do `rag_steps.step_embedding.embed_documents` tính,
  sau đó `collection.add(..., embeddings=...)` đưa vào đây.
- Trường `documents` trong `add` lưu **nội dung text chunk** — tiện trả về khi query mà không
  cần đọc lại file gốc.
- `metadata` gắn mỗi vector: `doc_id`, `department`, `version`, … để `where` filter và `delete`.

`hnsw:space: cosine`: khoảng cách cosine; embedding Gemini thường so khớp tốt với cosine similarity.
"""

from __future__ import annotations

from typing import Any

import chromadb
from chromadb.config import Settings

from rag_product.settings import CHROMA_COLLECTION_NAME, CHROMA_DIR


class ChromaVectorStore:
    """
    Vo boc một collection Chroma duy nhat cho toan bo du an.

    - delete_by_doc_id: truoc khi ghi phien ban moi, xoa het vector cua tai lieu do
      (tranh chunk cu + chunk moi chong lan).
    - add_chunks: upsert theo id chunk (id duy nhat toan cuc).
    - query: tim top-k gan vector cau hoi, co the loc `where` (metadata).
    """

    def __init__(self) -> None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def delete_by_doc_id(self, doc_id: str) -> None:
        """
        Xoa moi diem co metadata doc_id bang.

        Goi truoc khi index lai cung doc_id (phien ban moi hoac noi dung doi).
        """
        self._collection.delete(where={"doc_id": doc_id})

    def add_chunks(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        """
        Them mot loat chunk.

        Do dai bon list phai bang nhau. Metadata khong duoc nested dict (gioi han Chroma).
        """
        if not ids:
            return
        self._collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def query(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        where: dict[str, Any] | None = None,
    ) -> tuple[list[str], list[float], list[dict[str, Any]]]:
        """
        Tra ve bo ba song song:
        - documents: noi dung chunk text
        - distances: khoang cach theo metric collection (voi cosine space, cang nho cang gan)
        - metadatas: dict metadata da luu luc add
        """
        res = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=["documents", "distances", "metadatas"],
        )
        # Chroma tra ve ket dang { key: [[...]] } — lay batch dau (mot query)
        docs = (res.get("documents") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        return docs, dists, metas
