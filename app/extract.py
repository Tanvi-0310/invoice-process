"""
Stage 1: extract raw text from an invoice PDF. Tries the text layer
first; falls back to OCR when there'"'"'s no usable text (a scan).
"""
import os
import pdfplumber

MIN_CHARS_FOR_TEXT_PDF = 30  # below this, treat it as a scanned/image PDF


def extract_text(pdf_path):
    """
    Returns (raw_text, method) where method is "text_layer" or "ocr".
    Raises RuntimeError if nothing usable could be extracted either way.
    """
    raw_text = _extract_via_text_layer(pdf_path)

    if raw_text and len(raw_text.strip()) >= MIN_CHARS_FOR_TEXT_PDF:
        return raw_text, "text_layer"

    raw_text = _extract_via_ocr(pdf_path)
    if raw_text and len(raw_text.strip()) >= MIN_CHARS_FOR_TEXT_PDF:
        return raw_text, "ocr"

    raise RuntimeError(f"Could not extract any usable text from {pdf_path}")


def _extract_via_text_layer(pdf_path):
    try:
        with pdfplumber.open(pdf_path) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
        return "\n".join(pages)
    except Exception:
        return ""


def _extract_via_ocr(pdf_path):
    try:
        import pytesseract
    except ImportError:
        return ""
    _configure_tesseract_path()
    images = _pdf_pages_to_images(pdf_path)
    if not images:
        return ""
    pages = [_ocr_page_preserving_layout(img) for img in images]
    return "\n".join(pages)


def _pdf_pages_to_images(pdf_path, dpi=300):
    """Renders each page via PyMuPDF, not pdf2image - pdf2image shells
    out to poppler, which isn'"'"'t bundled with Windows and needs a
    separate install + PATH setup. PyMuPDF needs nothing but pip."""
    try:
        import fitz  # PyMuPDF
        from PIL import Image
        import io
    except ImportError:
        return []
    doc = fitz.open(pdf_path)
    zoom = dpi / 72  # PDF points are 72/inch; scale to the requested dpi
    matrix = fitz.Matrix(zoom, zoom)
    images = [Image.open(io.BytesIO(page.get_pixmap(matrix=matrix).tobytes("png"))) for page in doc]
    doc.close()
    return images


def _configure_tesseract_path():
    """The Windows installer doesn'"'"'t reliably put tesseract on PATH -
    check the usual install locations before giving up."""
    import shutil
    if shutil.which("tesseract"):
        return
    for path in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if os.path.exists(path):
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = path
            return


def _ocr_page_preserving_layout(image, line_tolerance=10):
    """image_to_string() reads a page as one stream and loses which
    words shared a row - on a real scan this put "Total due" nowhere
    near its dollar value. Rebuilds rows from word bounding boxes
    (image_to_data) instead: cluster by y-position, sort left to right."""
    import pytesseract

    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    words = [
        {"text": data["text"][i].strip(), "left": data["left"][i], "top": data["top"][i]}
        for i in range(len(data["text"]))
        if data["text"][i].strip()
    ]
    words.sort(key=lambda w: w["top"])

    lines, current, current_top = [], [], None
    for w in words:
        if current_top is None or abs(w["top"] - current_top) <= line_tolerance:
            current.append(w)
            current_top = w["top"] if current_top is None else current_top
        else:
            lines.append(current)
            current, current_top = [w], w["top"]
    if current:
        lines.append(current)

    return "\n".join(
        " ".join(w["text"] for w in sorted(line, key=lambda item: item["left"]))
        for line in lines
    )
