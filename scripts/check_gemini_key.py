"""
Kiểm tra GEMINI_API_KEY có gọi được Gemini API không (embedding + tùy chọn chat).

Chạy từ thư mục chatRAG:
  python scripts/check_gemini_key.py

Hoặc truyền key tạm (không ghi vào file):
  python scripts/check_gemini_key.py --key AIza...

File .env mặc định: thư mục gốc project (cùng chỗ `run_rag_api.py`).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from rag_steps.config import CHAT_MODEL, EMBED_MODEL

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _configure_stdio_utf8() -> None:
    """Tranh loi Unicode khi in tieng Viet tren console Windows (cp1252)."""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        pass


def load_key_from_env(env_path: Path) -> str:
    # override=True: uu tien gia tri trong .env, khong bi GEMINI_API_KEY cu trong Windows/terminal
    load_dotenv(env_path, override=True)
    raw = os.environ.get("GEMINI_API_KEY", "")
    return raw.strip().lstrip("\ufeff").strip('"').strip("'")


def mask_key(k: str) -> str:
    if len(k) <= 8:
        return "(quá ngắn)"
    return f"{k[:4]}...{k[-4:]} (độ dài {len(k)} ký tự)"


def main() -> int:
    _configure_stdio_utf8()
    parser = argparse.ArgumentParser(description="Kiểm tra API key Gemini")
    parser.add_argument(
        "--key",
        default=None,
        help="API key (tùy chọn; mặc định đọc từ .env)",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=_PROJECT_ROOT / ".env",
        help="Đường dẫn file .env",
    )
    parser.add_argument(
        "--skip-chat",
        action="store_true",
        help="Chỉ thử embedding, không gọi generate_content",
    )
    args = parser.parse_args()

    if args.key:
        api_key = args.key.strip().lstrip("\ufeff").strip('"').strip("'")
    else:
        api_key = load_key_from_env(args.env_file)

    if not api_key:
        print(
            f"Không có GEMINI_API_KEY. Điền vào {args.env_file} hoặc dùng --key.",
            file=sys.stderr,
        )
        return 1

    print("Key đang dùng (đã che):", mask_key(api_key))
    print("File .env:", args.env_file.resolve())
    print()

    client = genai.Client(api_key=api_key)

    # --- Test 1: embedding (dung trong RAG) ---
    print(f"[1/2] Thử embed_content model={EMBED_MODEL!r} ...")
    try:
        result = client.models.embed_content(
            model=EMBED_MODEL,
            contents=["kiem tra key"],
            config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
        )
        dim = len(result.embeddings[0].values)
        print(f"      OK — vector có {dim} chiều.")
    except genai_errors.ClientError as e:
        print(f"      LỖI: {e.code} — {e.message}", file=sys.stderr)
        if e.code == 400:
            print(
                "\nGợi ý: key sai, hết hạn, hoặc bị hạn chế API. "
                "Tạo key mới tại https://aistudio.google.com/apikey",
                file=sys.stderr,
            )
        return 2
    except OSError as e:
        print(f"      LỖI mạng / kết nối: {e}", file=sys.stderr)
        return 3

    if args.skip_chat:
        print("\nHoàn tất (bỏ qua bước chat).")
        return 0

    # --- Test 2: generate (dung trong tra loi RAG) ---
    print(f"[2/2] Thử generate_content model={CHAT_MODEL!r} ...")
    try:
        resp = client.models.generate_content(
            model=CHAT_MODEL,
            contents='Tra loi mot tu: "OK"',
        )
        text = (resp.text or "").strip()[:200]
        print(f"      OK — phản hồi (rút gọn): {text!r}")
    except genai_errors.ClientError as e:
        print(f"      LỖI: {e.code} — {e.message}", file=sys.stderr)
        print(
            "\nEmbedding đã OK nhưng chat lỗi — có thể model không khả dụng với key/vùng. "
            f"Thử đổi CHAT_MODEL trong rag_steps/config.py (ví dụ gemini-2.5-flash).",
            file=sys.stderr,
        )
        return 4
    except OSError as e:
        print(f"      LỖI mạng / kết nối: {e}", file=sys.stderr)
        return 3

    print("\nAPI key hoạt động cho cả embedding và chat.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
