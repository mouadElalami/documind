"""Invoices work on a fresh clone: no models/invoices_yolo.pt (models/ is git-ignored), the rules read the fields.
    pytest -q tests/test_invoice_without_model.py
"""
import io
import sys
from pathlib import Path

import pytest

from documind.inference import invoice_yolo
from documind.inference.extractor import FieldExtractor
from documind.inference.service import DocumentService

sys.path.insert(0, str(Path(__file__).parent))
from make_ruled_invoice import make  # noqa: E402

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz


def _ocr_ready() -> bool:
    try:
        from documind.ocr import installed_langs
        return "eng" in installed_langs()
    except Exception:
        return False


@pytest.fixture
def no_model_file(monkeypatch, tmp_path):
    monkeypatch.setattr(invoice_yolo, "MODEL_PATH", tmp_path / "invoices_yolo.pt")             # does not exist
    monkeypatch.setattr(invoice_yolo, "detect", lambda *a, **k: pytest.fail("no detector: nothing to detect"))


def invoice_png() -> bytes:
    buf = io.BytesIO()
    make().save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.skipif(not _ocr_ready(), reason="needs Tesseract (eng)")
def test_invoice_without_the_model_file_still_extracts_its_fields(no_model_file):
    r = DocumentService().extract(invoice_png(), "invoice.png", "invoice")
    got = {f["label"]: f["text"] for f in r["fields"]}
    assert got.get("NUMBER") == "INV-2025-0876", got
    assert "36 000" in got.get("TOTAL", ""), got
    assert len(r["items"]) == 3
    assert r["warnings"][0]["code"] == "detector_missing"
    assert r["row"]["NUMBER"] == "INV-2025-0876" and r["doc_type"] == "invoice"


def test_no_model_file_means_no_detector_and_no_error(no_model_file):
    ex = FieldExtractor()
    assert ex.yolo is None and ex.meta == {"backend": "rules", "model": None}
    assert DocumentService().available()["invoice"] is True


def _digital_invoice_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    for k, line in enumerate(["ACME Trading SARL", "12 Rue des Orangers, Casablanca", "INVOICE", "Invoice No: INV-7781",
                              "Date: 18/09/2025", "Bill To: Atlas SARL", "Subtotal 1 000,00", "VAT 20% 200,00", "Total 1 200,00 MAD"]):
        page.insert_text((60, 80 + 24 * k), line, fontsize=12)
    return doc.tobytes()


@pytest.mark.skipif(not _ocr_ready(), reason="needs Tesseract (eng)")
def test_yolo_is_skipped_on_native_text_pdf_pages(monkeypatch):
    """Even with a detector installed, a digital PDF page is read from its text layer: no detection on it."""
    class FakeYolo:
        names = {0: "NUMBER"}
        overrides = {"imgsz": 1280}

    monkeypatch.setattr(invoice_yolo, "model_available", lambda path=None: True)
    monkeypatch.setattr(invoice_yolo, "load_model", lambda path=None: FakeYolo())
    monkeypatch.setattr(invoice_yolo, "detect", lambda *a, **k: pytest.fail("YOLO ran on a native-text page"))
    ex = FieldExtractor()
    assert ex.yolo is not None
    r = ex.extract_bytes(_digital_invoice_pdf(), "invoice.pdf")
    got = {f["label"]: f["text"] for f in r["fields"]}
    assert got.get("NUMBER") == "INV-7781", got
    assert not any(w["code"] == "detector_missing" for w in r["warnings"])
