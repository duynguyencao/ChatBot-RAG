#!/usr/bin/env python3
"""
Đánh giá hồi quy (regression) cho RAG: gọi `POST /api/v1/query` theo bộ **golden Q&A** JSON.

Dùng sau khi đổi prompt (`rag_steps/step_generation.py`), model (`rag_steps/config.py`),
hoặc chunking — so sánh câu trả lời có chứa ít nhất một chuỗi kỳ vọng (heuristic đơn giản).

Chạy (API đang bật):
  python scripts/eval_rag_regression.py --base-url http://127.0.0.1:8080 --golden data/eval/golden_qa.json

Biến môi trường:
  RAG_API_KEY — nếu server bật `RAG_API_KEYS`.

Chi tiết: `docs/06-chat-luong-van-hanh-va-cau-hinh.md`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_golden(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if "cases" not in data:
        raise SystemExit("File golden thiếu key 'cases'")
    return data


def run_case(
    base: str,
    case: dict[str, Any],
    session: requests.Session,
    timeout: float,
) -> tuple[bool, str]:
    q = case["question"]
    body = {
        "question": q,
        "top_k": int(case.get("top_k", 5)),
        "department": case.get("department"),
    }
    r = session.post(f"{base}/api/v1/query", json=body, timeout=timeout)
    if r.status_code == 503:
        return False, "API 503 — thiếu GEMINI_API_KEY trên server?"
    if r.status_code == 404:
        return False, f"404 — không retrieve được chunk: {r.text[:200]}"
    if r.status_code != 200:
        return False, f"HTTP {r.status_code}: {r.text[:300]}"

    payload = r.json()
    answer = (payload.get("answer") or "").lower()
    expected = case.get("expect_answer_contains_any") or case.get("expect_answer_contains")
    if isinstance(expected, str):
        expected = [expected]
    if not expected:
        return True, "ok (không có expect — chỉ kiểm tra 200)"

    ok = any((exp or "").lower() in answer for exp in expected)
    return ok, payload.get("answer", "")[:500]


def main() -> None:
    ap = argparse.ArgumentParser(description="Regression RAG qua golden JSON")
    ap.add_argument(
        "--base-url",
        default=os.environ.get("RAG_EVAL_BASE_URL", "http://127.0.0.1:8080"),
        help="Gốc API (không dấu / cuối)",
    )
    ap.add_argument(
        "--golden",
        type=Path,
        default=PROJECT_ROOT / "data" / "eval" / "golden_qa.json",
        help="Đường dẫn file golden (mặc định data/eval/golden_qa.json)",
    )
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()

    golden_path = args.golden
    if not golden_path.is_file():
        example = PROJECT_ROOT / "data" / "eval" / "golden_qa.example.json"
        print(
            f"Không thấy {golden_path}. Sao chép từ {example} và chỉnh nội dung.",
            file=sys.stderr,
        )
        sys.exit(2)

    data = load_golden(golden_path)
    base = args.base_url.rstrip("/")

    session = requests.Session()
    key = os.environ.get("RAG_API_KEY", "").strip()
    if key:
        session.headers["X-API-Key"] = key

    failed = 0
    for case in data["cases"]:
        cid = case.get("id", "?")
        ok, detail = run_case(base, case, session, args.timeout)
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {cid}: {detail[:200]}")
        if not ok:
            failed += 1

    if failed:
        print(f"\nThất bại: {failed}/{len(data['cases'])}", file=sys.stderr)
        sys.exit(1)
    print(f"\nTất cả đạt: {len(data['cases'])} case.")


if __name__ == "__main__":
    main()
