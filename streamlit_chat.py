"""
Giao diện chat đơn giản (Streamlit) gọi REST API `rag_product.api`.

Chạy API trước: `python run_rag_api.py` (mặc định cổng 8080) hoặc `uvicorn rag_product.api:app --host 127.0.0.1 --port 8080`
Chạy UI: `streamlit run streamlit_chat.py`

Biến môi trường:
- `RAG_API_BASE` — ví dụ `http://127.0.0.1:8080` (không có dấu / cuối; khớp cổng API).
- `RAG_API_KEY` — nếu server bật `RAG_API_KEYS` (header `X-API-Key`).

Chi tiết: `docs/05-rag-chat-ui-va-api.md`, mục lục: `docs/00-muc-luc-tai-lieu.md`.
"""

from __future__ import annotations

import os

import requests
import streamlit as st

# Base URL backend — mặc định local dev
API_BASE = os.environ.get("RAG_API_BASE", "http://127.0.0.1:8080").rstrip("/")


def _api_headers() -> dict[str, str]:
    key = (os.environ.get("RAG_API_KEY") or "").strip()
    return {"X-API-Key": key} if key else {}


def _get(path: str) -> dict | list:
    r = requests.get(f"{API_BASE}{path}", headers=_api_headers(), timeout=120)
    r.raise_for_status()
    return r.json()


def _post(path: str, json_body: dict | None = None) -> dict:
    r = requests.post(
        f"{API_BASE}{path}",
        json=json_body or {},
        headers=_api_headers(),
        timeout=300,
    )
    r.raise_for_status()
    return r.json()


def _delete(path: str) -> dict:
    r = requests.delete(f"{API_BASE}{path}", headers=_api_headers(), timeout=120)
    r.raise_for_status()
    return r.json()


def main() -> None:
    st.set_page_config(page_title="RAG Chat", layout="wide")
    st.title("RAG — Chat đa lượt")
    st.caption(f"API: `{API_BASE}` — đặt `RAG_API_BASE` nếu khác.")

    if "conversation_id" not in st.session_state:
        st.session_state.conversation_id = None

    with st.sidebar:
        st.subheader("Phiên hội thoại")
        if st.button("Tạo phiên mới"):
            try:
                row = _post("/api/v1/conversations", {"title": None, "department": ""})
                st.session_state.conversation_id = row["id"]
                st.success(f"Đã tạo: {row['id'][:8]}…")
            except requests.HTTPError as e:
                st.error(f"Lỗi API: {e}")

        try:
            convs = _get("/api/v1/conversations?limit=30")
        except requests.RequestException as e:
            st.warning(f"Không đọc được danh sách phiên: {e}")
            convs = []

        options = {c["id"]: (c.get("title") or c["id"][:8]) for c in convs}
        if options:
            ids = list(options.keys())
            labels = [options[i] for i in ids]
            idx = ids.index(st.session_state.conversation_id) if st.session_state.conversation_id in ids else 0
            choice = st.selectbox("Chọn phiên", range(len(ids)), format_func=lambda i: labels[i], index=idx)
            st.session_state.conversation_id = ids[choice]

        if (
            st.session_state.conversation_id
            and st.button("🗑 Xóa phiên đang chọn", key="del_conv_btn")
        ):
            try:
                cid_del = st.session_state.conversation_id
                _delete(f"/api/v1/conversations/{cid_del}")
                st.session_state.conversation_id = None
                st.success("Đã xóa phiên.")
                st.rerun()
            except requests.HTTPError as e:
                st.error(f"Lỗi xóa: {e.response.text if e.response else e}")

    cid = st.session_state.conversation_id
    if not cid:
        st.info("Tạo phiên mới hoặc chọn API đang chạy.")
        return

    # Tải lịch sử
    try:
        messages = _get(f"/api/v1/conversations/{cid}/messages")
    except requests.RequestException as e:
        st.error(f"Không tải tin nhắn: {e}")
        return

    for m in messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m["role"] == "assistant" and m.get("sources"):
                with st.expander("Nguồn (đoạn / tên file)"):
                    for s in m["sources"]:
                        name = s.get("source_name") or s.get("doc_id") or "?"
                        chunk = s.get("chunk_index")
                        st.write(f"**{name}** — chunk `{chunk}` — distance `{s.get('distance')}`")
            if m.get("retrieval_query") and st.session_state.get("debug_retrieval"):
                st.caption(f"Truy vấn retrieve: {m['retrieval_query'][:500]}")

    st.session_state.debug_retrieval = st.checkbox("Hiện truy vấn retrieve (debug)", value=False)

    prompt = st.chat_input("Câu hỏi…")
    if prompt:
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Đang trả lời…"):
                try:
                    data = _post(
                        f"/api/v1/conversations/{cid}/messages",
                        {
                            "content": prompt,
                            "top_k": 5,
                            "use_rewrite": True,
                            "use_multi_query": False,
                        },
                    )
                    am = data["assistant_message"]
                    st.markdown(am["content"])
                    if am.get("sources"):
                        with st.expander("Nguồn (đoạn / tên file)"):
                            for s in am["sources"]:
                                name = s.get("source_name") or s.get("doc_id") or "?"
                                chunk = s.get("chunk_index")
                                st.write(
                                    f"**{name}** — chunk `{chunk}` — distance `{s.get('distance')}`"
                                )
                except requests.HTTPError as e:
                    st.error(f"Lỗi: {e.response.text if e.response else e}")


if __name__ == "__main__":
    main()
