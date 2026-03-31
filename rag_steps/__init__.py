"""
Pipeline RAG tách theo bước (mỗi module một giai đoạn).

- config          — hằng model Gemini
- step_pdf        — bước 1: PDF → văn bản
- step_chunk      — bước 2: chunking
- step_embedding  — bước 3–4: embedding tài liệu / câu hỏi
- step_retrieval  — bước 5: cosine + top-k
- step_generation — bước 6: sinh câu trả lời
"""

from rag_steps.config import CHAT_MODEL, EMBED_MODEL
from rag_steps.step_chunk import chunk_text
from rag_steps.step_embedding import embed_documents, embed_question
from rag_steps.step_generation import answer_with_context, answer_with_context_and_history
from rag_steps.step_pdf import doc_text_from_pdf
from rag_steps.step_retrieval import cosine_similarity, retrieve_top_k

__all__ = [
    "CHAT_MODEL",
    "EMBED_MODEL",
    "answer_with_context",
    "answer_with_context_and_history",
    "chunk_text",
    "cosine_similarity",
    "doc_text_from_pdf",
    "embed_documents",
    "embed_question",
    "retrieve_top_k",
]
