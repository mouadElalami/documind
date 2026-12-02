"""Only the PDF pages that are used get rendered: page 1 for the router and for the receipt / cheque readers.
    pytest -q tests/test_pdf_pages.py
"""
import cv2
import numpy as np
import pytest

from documind.inference import cheques, receipts, router
from documind.preprocessing import extract_pdf_native_words, limits, pdf_page_count, pdf_to_images
from documind.preprocessing import pdf as pdf_mod

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

LINES = ["SUPERMARCHE ATLAS", "12 Bd Mohammed V, Casablanca", "Tel: 05 22 11 22 33", "Date: 14/11/2026 10:42", "Ticket n 004512",
         "Lait 2 x 5,00 10,00", "SOUS-TOTAL 47,00", "TVA 20% 9,40", "TOTAL 56,40", "Merci de votre visite"]


def make_pdf(n_pages: int, width: float = 300, height: float = 600) -> bytes:
    doc = fitz.open()
    for k in range(n_pages):
        page = doc.new_page(width=width, height=height)
        for i, line in enumerate(LINES):
            page.insert_text((20, 40 + 18 * i), line if k == 0 else f"page {k + 1} {line}", fontsize=10)
    return doc.tobytes()


def png_of(pdf: bytes) -> bytes:
    return cv2.imencode(".png", pdf_to_images(pdf, 150)[0])[1].tobytes()


@pytest.fixture
def touched(monkeypatch):
    """Page numbers PyMuPDF rendered and read text from."""
    seen = {"render": [], "text": []}
    real_pixmap, real_text = fitz.Page.get_pixmap, fitz.Page.get_text

    def pixmap(self, *a, **k):
        seen["render"].append(self.number)
        return real_pixmap(self, *a, **k)

    def text(self, *a, **k):
        seen["text"].append(self.number)
        return real_text(self, *a, **k)

    monkeypatch.setattr(fitz.Page, "get_pixmap", pixmap)
    monkeypatch.setattr(fitz.Page, "get_text", text)
    return seen


@pytest.fixture
def no_detectors(monkeypatch):
    """The receipt / cheque detectors are not installed (as in this project): the text / layout readers do the work."""
    def missing(*a, **k):
        raise SystemExit("not installed")
    monkeypatch.setattr(receipts, "load_model", missing)
    monkeypatch.setattr(cheques, "load_model", missing)


# ------------------------------------------------------------------------------------------------ pdf.py
def test_pdf_to_images_renders_only_the_pages_asked_for(touched):
    data = make_pdf(5)
    assert pdf_page_count(data) == 5 and touched["render"] == []
    imgs = pdf_to_images(data, 72, pages=[0, 3, 9])                    # a page that does not exist is skipped
    assert len(imgs) == 2 and touched["render"] == [0, 3]
    words = extract_pdf_native_words(data, 72, pages=[1])
    assert len(words) == 1 and any(w["text"] == "page" for w in words[0])
    assert set(touched["text"]) == {1}


def test_the_page_limit_still_applies_to_the_whole_document(monkeypatch, touched):
    monkeypatch.setattr(limits, "MAX_PDF_PAGES", 3)
    with pytest.raises(limits.DocumentTooLarge, match="4 pages"):
        pdf_to_images(make_pdf(4), 72, pages=[0])
    with pytest.raises(limits.DocumentTooLarge):
        receipts.extract_receipt_bytes(make_pdf(4), "r.pdf")
    assert touched["render"] == []


# ------------------------------------------------------------------------------------------------ router, receipt, cheque
def test_router_renders_only_page_one(monkeypatch, touched):
    monkeypatch.setattr(router, "quick_text", lambda img, max_side=1400: "caisse ticket merci")
    r = router.detect_type(make_pdf(6), "scan.pdf")
    assert r["doc_type"] == "receipt" and touched["render"] == [0]


def test_receipt_pdf_renders_and_reads_only_page_one_and_warns(touched, no_detectors):
    r = receipts.extract_receipt_bytes(make_pdf(5), "ticket.pdf")
    assert touched["render"] == [0] and set(touched["text"]) == {0}
    assert r["n_pages"] == 5
    w = [w for w in r["warnings"] if w["code"] == "first_page_only"]
    assert len(w) == 1 and "5 pages" in w[0]["message"] and "first page" in w[0]["message"]
    assert {f["label"]: f["text"] for f in r["fields"]}.get("TOTAL", "").startswith("56")


def test_cheque_pdf_renders_only_page_one_and_warns(touched, no_detectors):
    r = cheques.extract_cheque_bytes(make_pdf(3, width=600, height=270), "cheque.pdf")
    assert touched["render"] == [0] and r["n_pages"] == 3
    assert any(w["code"] == "first_page_only" and "3 pages" in w["message"] for w in r["warnings"])


# ------------------------------------------------------------------------------------------------ single pages and pictures: unchanged
def _old_open(monkeypatch):
    """The behaviour before this change: every page rendered / read, page 1 used."""
    import documind.preprocessing as prep
    real_images, real_words = pdf_mod.pdf_to_images, pdf_mod.extract_pdf_native_words
    for mod in (pdf_mod, prep):                                   # the readers import them from the package
        monkeypatch.setattr(mod, "pdf_to_images", lambda data, dpi=None, pages=None: real_images(data, dpi))
        monkeypatch.setattr(mod, "extract_pdf_native_words", lambda data, dpi=None, min_chars=30, pages=None: real_words(data, dpi, min_chars))
    monkeypatch.setattr(receipts, "_open_first_page", receipts._open_receipt_image)
    monkeypatch.setattr(cheques, "_open_first_page", receipts._open_receipt_image)
    monkeypatch.setattr(router, "pdf_to_images", lambda data, dpi=None, pages=None: real_images(data, dpi))


def _same(a: dict, b: dict) -> bool:
    keys = ("fields", "items", "warnings", "row", "n_pages", "checks")
    return all(a.get(k) == b.get(k) for k in keys)


@pytest.mark.parametrize("kind", ["pdf", "png"])
def test_single_page_documents_and_pictures_give_the_same_results(monkeypatch, no_detectors, kind):
    pdf = make_pdf(1)
    data, name = (pdf, "one.pdf") if kind == "pdf" else (png_of(pdf), "one.png")
    cheque_pdf = make_pdf(1, width=600, height=270)
    cheque, cname = (cheque_pdf, "c.pdf") if kind == "pdf" else (png_of(cheque_pdf), "c.png")
    new = (router.detect_type(data, name), receipts.extract_receipt_bytes(data, name), cheques.extract_cheque_bytes(cheque, cname))
    with monkeypatch.context() as m:
        _old_open(m)
        old = (router.detect_type(data, name), receipts.extract_receipt_bytes(data, name), cheques.extract_cheque_bytes(cheque, cname))
    assert new[0] == old[0]
    assert _same(new[1], old[1]) and _same(new[2], old[2])
    assert not any(w["code"] == "first_page_only" for r in new[1:] for w in r["warnings"])
