"""Size limits checked BEFORE a document is decoded or rendered, so one upload cannot exhaust memory or CPU.

Every way into the pipeline goes through these checks (pdf_to_images, extract_pdf_native_words, decode_image, the Pillow
readers), so the API, the Streamlit page (LocalBackend) and the command line all get them.

    DocumentTooLarge  -> HTTP 413 in the API, a readable error line on the Streamlit page.
"""
from __future__ import annotations

import io
import re
import warnings

from PIL import Image

from ..config import MAX_IMAGE_PIXELS, MAX_PDF_PAGES

# Pillow's own decompression-bomb guard, aligned with ours: it warns above MAX_IMAGE_PIXELS and refuses above twice that,
# also for code that opens images without going through check_image_bytes().
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


class DocumentTooLarge(ValueError):
    """The document is over a size limit (pages, pixels). A ValueError, so older callers still report it as a bad input."""


def _mp(pixels: float) -> str:
    return f"{pixels / 1e6:.0f}"


def check_pdf(doc, dpi: float) -> None:
    """A PyMuPDF document: refuse it before any page is rendered or read when it has more than MAX_PDF_PAGES pages, or when
    one page rendered at `dpi` would be more than MAX_IMAGE_PIXELS pixels (a huge page size times 300 dpi)."""
    n = doc.page_count
    if n > MAX_PDF_PAGES:
        raise DocumentTooLarge(f"The PDF has {n} pages; the limit is {MAX_PDF_PAGES} (MAX_PDF_PAGES). "
                               "Split it, or send only the pages that matter.")
    for i in range(n):
        rect = doc.load_page(i).rect                         # page size in points (1/72 inch): no rendering
        w, h = rect.width * dpi / 72.0, rect.height * dpi / 72.0
        if w * h > MAX_IMAGE_PIXELS:
            raise DocumentTooLarge(f"Page {i + 1} of the PDF is {rect.width / 72:.0f} x {rect.height / 72:.0f} inches: at {dpi:.0f} dpi that is "
                                   f"{_mp(w * h)} megapixels; the limit is {_mp(MAX_IMAGE_PIXELS)} (MAX_IMAGE_PIXELS).")


def check_image_size(width: int, height: int) -> None:
    if width * height > MAX_IMAGE_PIXELS:
        raise DocumentTooLarge(f"The image is {width} x {height} px ({_mp(width * height)} megapixels); the limit is "
                               f"{_mp(MAX_IMAGE_PIXELS)} megapixels (MAX_IMAGE_PIXELS). Send a smaller picture or a lower-resolution scan.")


def check_image_bytes(data: bytes) -> None:
    """Read only the image header (no pixels decoded) and refuse a picture over MAX_IMAGE_PIXELS.
    A format Pillow cannot identify is left to the decoder, which has its own cap (OPENCV_IO_MAX_IMAGE_PIXELS, see config)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as im:
                width, height = im.size
    except Image.DecompressionBombError as exc:                # Pillow refuses above twice its limit; its message has the size
        m = re.search(r"\((\d+) pixels\)", str(exc))
        size = f"{_mp(int(m.group(1)))} megapixels" if m else "too large"
        raise DocumentTooLarge(f"The image is {size}; the limit is {_mp(MAX_IMAGE_PIXELS)} megapixels (MAX_IMAGE_PIXELS). "
                               "Send a smaller picture or a lower-resolution scan.") from None
    except Exception:
        return
    check_image_size(width, height)
