"""PDF -> list of page images (PyMuPDF, no external poppler needed)."""
from __future__ import annotations

from collections.abc import Iterable

import cv2
import numpy as np

from ..config import PDF_DPI
from .limits import check_pdf


def _fitz():
    try:
        import pymupdf as fitz
    except ImportError:  # older PyMuPDF
        import fitz
    return fitz


def _selected(doc, pages: Iterable[int] | None):
    """The pages to work on: all of them, or the given 0-based indices that exist (in the order given)."""
    if pages is None:
        return list(doc)
    return [doc.load_page(i) for i in pages if 0 <= i < doc.page_count]


def pdf_page_count(data: bytes) -> int:
    """Number of pages, without rendering or reading any of them."""
    with _fitz().open(stream=data, filetype="pdf") as doc:
        return doc.page_count


def pdf_to_images(data: bytes, dpi: int | None = None, pages: Iterable[int] | None = None) -> list[np.ndarray]:
    """Render the PDF's pages (all, or only the 0-based `pages`, e.g. pages=[0] for the first one) as BGR pictures.
    The size limits are checked on the WHOLE document first, whatever is rendered."""
    if dpi is None:
        dpi = PDF_DPI
    out: list[np.ndarray] = []
    with _fitz().open(stream=data, filetype="pdf") as doc:
        check_pdf(doc, dpi)                                   # page count and page size, before anything is rendered
        for page in _selected(doc, pages):
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 1:
                arr = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
            else:
                arr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
            out.append(arr)
    return out


def extract_pdf_native_words(data: bytes, dpi: int | None = None, min_chars: int = 30, pages: Iterable[int] | None = None) -> list[list[dict] | None]:
    """Extract embedded text words from a digital PDF in pixel coordinates matching `pdf_to_images(data, dpi)`.

    `pages`: only these 0-based pages (default: all). Returns one entry per page read: a list of word dicts `{"text", "x0", "y0", "x1", "y1", "conf"}` when the page has
    at least `min_chars` non-whitespace embedded characters, or `None` for scanned pages that need OCR.
    """
    if dpi is None:
        dpi = PDF_DPI
    scale = float(dpi) / 72.0
    out: list[list[dict] | None] = []
    with _fitz().open(stream=data, filetype="pdf") as doc:
        check_pdf(doc, dpi)
        for page in _selected(doc, pages):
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
