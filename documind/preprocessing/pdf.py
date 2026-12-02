"""PDF -> list of page images (PyMuPDF, no external poppler needed)."""
from __future__ import annotations

import cv2
import numpy as np

from ..config import PDF_DPI
from .limits import check_pdf


def pdf_to_images(data: bytes, dpi: int | None = None) -> list[np.ndarray]:
    if dpi is None:
        dpi = PDF_DPI
    try:
        import pymupdf as fitz
    except ImportError:  # older PyMuPDF
        import fitz
    pages: list[np.ndarray] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        check_pdf(doc, dpi)                                   # page count and page size, before anything is rendered
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 1:
                arr = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
            else:
                arr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
            pages.append(arr)
    return pages


def extract_pdf_native_words(data: bytes, dpi: int | None = None, min_chars: int = 30) -> list[list[dict] | None]:
    """Extract embedded text words from a digital PDF in pixel coordinates matching `pdf_to_images(data, dpi)`.

    Returns one entry per page: a list of word dicts `{"text", "x0", "y0", "x1", "y1", "conf"}` when the page has
    at least `min_chars` non-whitespace embedded characters, or `None` for scanned pages that need OCR.
    """
    if dpi is None:
        dpi = PDF_DPI
    try:
        import pymupdf as fitz
    except ImportError:  # older PyMuPDF
        import fitz
    scale = float(dpi) / 72.0
    out: list[list[dict] | None] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        check_pdf(doc, dpi)
        for page in doc:
            raw_text = page.get_text("text") or ""
            if len("".join(raw_text.split())) <= min_chars:
                out.append(None)
                continue
            words: list[dict] = []
            for w in page.get_text("words") or []:
                text = str(w[4]).strip()
                if not text:
                    continue
                words.append({
                    "text": text,
                    "x0": float(w[0]) * scale,
                    "y0": float(w[1]) * scale,
                    "x1": float(w[2]) * scale,
                    "y1": float(w[3]) * scale,
                    "conf": 99.0,
                })
            out.append(words if words else None)
    return out
