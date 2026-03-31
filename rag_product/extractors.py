"""
Trích văn bản từ nhiều định dạng — tầng ingestion thường gặp trong RAG doanh nghiệp.

Chiến lược PDF:
1. Luôn thử **text layer** trước (pypdf) — nhanh, không cần OCR.
2. Nếu số ký tự quá ít (`min_chars_for_skip_ocr`), có thể là PDF scan → thử **OCR**
   (PyMuPDF render trang → PNG → Tesseract). Cần cài Tesseract trên máy và `pytesseract`.

Word / HTML: thư viện chuyên dụng; bảng phức tạp có thể cần pipeline riêng (ngoài phạm vi MVP).

Module `multimodal_gemini` xử lý ảnh độc lập — không import vòng tại đây.
"""

from __future__ import annotations

import io
import logging
from pathlib import Path

from pypdf import PdfReader

logger = logging.getLogger(__name__)


def _read_pdf_text_layer(path: Path) -> str:
    """Đọc text có sẵn trong PDF (không OCR). Trang nối bằng hai dòng mới."""
    reader = PdfReader(str(path))
    parts: list[str] = []
    for page in reader.pages:
        t = page.extract_text()
        if t:
            parts.append(t)
    return "\n\n".join(parts)


def _ocr_pdf_with_tesseract(path: Path, max_pages: int = 30) -> str:
    """
    OCR từng trang: render bitmap (PyMuPDF) → PIL Image → pytesseract.

    Yêu cầu:
    - `pip install pymupdf pytesseract Pillow`
    - Cài [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) và có trong PATH
    - `lang="vie+eng"`: gói ngôn ngữ Việt + Anh (cài thêm nếu cần)

    `max_pages`: tránh file hàng nghìn trang làm treo request.
    """
    try:
        import fitz  # PyMuPDF — import trong hàm để không bắt buộc nếu chỉ dùng PDF text
        from PIL import Image
        import pytesseract
    except ImportError as e:
        logger.warning("OCR không khả dụng (thiếu thư viện): %s", e)
        return ""

    parts: list[str] = []
    try:
        doc = fitz.open(str(path))
    except Exception as e:
        logger.warning("Không mở được PDF cho OCR: %s", e)
        return ""

    n = min(len(doc), max_pages)
    for i in range(n):
        try:
            page = doc.load_page(i)
            pix = page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes("png")
            img = Image.open(io.BytesIO(img_bytes))
            text = pytesseract.image_to_string(img, lang="vie+eng")
            if text.strip():
                parts.append(text.strip())
        except Exception as e:
            logger.warning("OCR lỗi trang %s: %s", i, e)
    doc.close()
    return "\n\n".join(parts)


def extract_from_pdf(path: Path, *, use_ocr_if_short: bool = True, min_chars_for_skip_ocr: int = 80) -> str:
    """
    Nếu text layer đủ dài → không tốn OCR.

    Nếu ngắn → gọi OCR; chọn bản dài hơn giữa text layer và OCR (heuristic đơn giản).
    """
    text = _read_pdf_text_layer(path)
    if use_ocr_if_short and len(text.strip()) < min_chars_for_skip_ocr:
        ocr_text = _ocr_pdf_with_tesseract(path)
        if len(ocr_text.strip()) > len(text.strip()):
            return ocr_text
    return text


def extract_from_docx(path: Path) -> str:
    """
    Chỉ lấy paragraph — không trích bảng ô phức tạp (python-docx có API bảng riêng nếu cần).
    """
    try:
        import docx
    except ImportError as e:
        raise RuntimeError("Cần cài: pip install python-docx") from e
    d = docx.Document(str(path))
    return "\n\n".join(p.text.strip() for p in d.paragraphs if p.text.strip())


def extract_from_html(path: Path, encoding: str = "utf-8") -> str:
    """
    Loại bỏ script/style để không đưa JS/CSS vào index.

    Ưu tiên parser `lxml` (nhanh); fallback `html.parser` nếu lxml lỗi.
    """
    raw = path.read_bytes()
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")

    try:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(text, "lxml")
    except Exception:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(text, "html.parser")

    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)


def extract_text(path: Path, mime: str | None = None) -> str:
    """
    Điểm vào duy nhất: chọn hàm con theo đuôi file hoặc chuỗi mime (từ upload).

    Raises:
        RuntimeError: định dạng chưa hỗ trợ — API nên báo 400/500 tùy ngữ cảnh.
    """
    suffix = path.suffix.lower()
    mt = (mime or "").lower()

    if suffix == ".pdf" or "pdf" in mt:
        return extract_from_pdf(path)

    if suffix in (".docx",) or "wordprocessingml" in mt or "officedocument" in mt:
        return extract_from_docx(path)

    if suffix in (".html", ".htm") or "html" in mt:
        return extract_from_html(path)

    if suffix == ".txt" or "text/plain" in mt:
        return path.read_text(encoding="utf-8", errors="replace")

    raise RuntimeError(f"Không hỗ trợ định dạng: {suffix} ({mime})")
