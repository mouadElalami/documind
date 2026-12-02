"""Unit tests for receipt_text fallback, native PDF text extraction, and multi-type routing without .pt weights."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image

from documind.inference import cheques, contracts, invoice_yolo, receipt_text, receipts, router, service
from documind.preprocessing.pdf import extract_pdf_native_words


def _words_from_lines(lines: list[str], start_y: float = 20.0, line_h: float = 28.0) -> list[dict]:
    words: list[dict] = []
    for idx, line in enumerate(lines):
        y0 = start_y + idx * line_h
        y1 = y0 + 18.0
        x = 20.0
        for tok in line.split():
            w = max(12.0, len(tok) * 10.0)
            words.append({"text": tok, "x0": x, "y0": y0, "x1": x + w, "y1": y1, "conf": 92.0})
            x += w + 10.0
    return words


def _png_bytes(w: int = 400, h: int = 900) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (255, 255, 255)).save(buf, "PNG")
    return buf.getvalue()


def test_receipt_text_english_and_french_layouts():
    en_lines = [
        "FRESH MARKET",
        "42 Oak Street, Springfield",
        "Phone: +1 555 234 5678",
        "Date: 15/03/2025 14:22",
        "Receipt # R-90412",
        "2 x Whole Milk 7.00",
        "Sourdough Bread 4.50",
        "Subtotal 11.50",
        "Tax 1.15",
        "Total 12.65",
        "Paid by Visa",
    ]
    res_en = receipt_text.parse_receipt_lines(_words_from_lines(en_lines), width=400, height=900)
    f_en = res_en["fields"]
    assert f_en["store"]["value"] == "FRESH MARKET"
    assert "42 Oak Street" in f_en["address"]["value"]
    assert "555 234 5678" in f_en["phone"]["value"]
    assert f_en["date"]["value"] == "15/03/2025"
    assert f_en["time"]["value"] == "14:22"
    assert f_en["receipt_no"]["value"] == "R-90412"
    assert f_en["subtotal"]["value"] == "11.50"
    assert f_en["tax"]["value"] == "1.15"
    assert f_en["total"]["value"] == "12.65"
    assert f_en["payment_method"]["value"].lower() == "visa"
    assert len(res_en["items"]) == 2
    assert res_en["items"][0]["qty"] == "2" and res_en["items"][0]["amount"] == "7.00"

    fr_lines = [
        "BOULANGERIE ATLAS",
        "12 Rue Mohammed V",
        "Tel: 05 22 11 22 33",
        "18/04/2025 09h15",
        "Ticket N° T-4821",
        "2 x Croissant 12,00",
        "Cafe Creme 15,00",
        "Sous-total 27,00",
        "TVA 20% 5,40",
        "Total TTC 32,40",
        "Carte Bancaire",
    ]
    res_fr = receipt_text.parse_receipt_lines(_words_from_lines(fr_lines), width=400, height=900)
    f_fr = res_fr["fields"]
    assert f_fr["store"]["value"] == "BOULANGERIE ATLAS"
    assert "12 Rue Mohammed V" in f_fr["address"]["value"]
    assert f_fr["date"]["value"] == "18/04/2025"
    assert f_fr["time"]["value"] == "09h15"
    assert f_fr["receipt_no"]["value"] == "T-4821"
    assert f_fr["subtotal"]["value"] == "27,00"
    assert f_fr["tax"]["value"] == "5,40"
    assert f_fr["total"]["value"] == "32,40"
    assert "carte" in f_fr["payment_method"]["value"].lower()
    assert len(res_fr["items"]) == 2


def test_receipt_text_glued_total_ttc_is_read():
    """Tesseract glues the label ("TOTALTTC") on printed receipts: the grand total must still be found."""
    lines = [
        "BRAVICO SARL",
        "77 Avenue Hassan II",
        "Date: 05/02/2026",
        "1 Carte Graphique 2,00 15000,00",
        "Total HT 63 190,00 MAD",
        "TVA 11 433,00 MAD",
        "TOTALTTC 74 623,00 MAD",
    ]
    f = receipt_text.parse_receipt_lines(_words_from_lines(lines), width=1000, height=1400)["fields"]
    assert f["subtotal"]["value"] == "63190,00"
    assert f["tax"]["value"] == "11433,00"
    assert f["total"]["value"] == "74623,00"


def test_receipt_text_total_reconciled_from_subtotal_and_tax():
    """No grand-total line readable: subtotal + tax is still a total, not a missing field."""
    lines = [
        "FRESH MARKET",
        "42 Oak Street, Springfield",
        "Subtotal 11.50",
        "Tax 1.15",
    ]
    f = receipt_text.parse_receipt_lines(_words_from_lines(lines), width=400, height=900)["fields"]
    assert f["total"]["value"] == "12.65"
    assert "subtotal + tax" in f["total"]["raw_text"]


def test_extract_receipt_bytes_falls_back_when_model_missing(monkeypatch):
    def _no_model():
        raise SystemExit("missing receipts_yolo.pt")

    monkeypatch.setattr(receipts, "load_model", _no_model)
    monkeypatch.setattr(
        receipt_text,
        "read_receipt_text",
        lambda img, lang=None, native_words=None: {
            "fields": {
                "store": {"value": "PANDA MARKET", "raw_text": "PANDA MARKET", "box_confidence": 0.9, "bbox": [10.0, 10.0, 180.0, 35.0], "source": "text"},
                "total": {"value": "45.00", "raw_text": "Total 45.00", "box_confidence": 0.91, "bbox": [10.0, 400.0, 180.0, 425.0], "source": "text"},
            },
            "items": [{"raw_text": "Coffee 45.00", "description": "Coffee", "qty": "1", "amount": "45.00", "box_confidence": 0.88, "bbox": [10.0, 200.0, 180.0, 225.0]}],
        },
    )
    out = receipts.extract_receipt_bytes(_png_bytes(), "ticket.png")
    assert out["doc_type"] == "receipt"
    assert out["columns"] == receipts.RECEIPT_COLUMNS
    assert any(w["code"] == "detector_missing" for w in out["warnings"])
    labels = {f["label"]: f for f in out["fields"]}
    assert labels["STORE"]["text"] == "PANDA MARKET" and labels["STORE"]["source"] == "text"
    assert labels["TOTAL"]["text"] == "45.00"
    assert len(out["items"]) == 1 and out["row"]["N_ITEMS"] == "1"


def test_extract_receipt_bytes_merges_missed_fields_without_overwriting_yolo(monkeypatch):
    class _Box:
        def __init__(self, cls, xyxy, conf):
            self.cls, self.xyxy, self.conf = cls, np.array([xyxy], dtype=float), conf

    class _FakeModel:
        names = {0: "store_name"}
        overrides = {"imgsz": 960}

        def predict(self, img, imgsz=960, conf=0.25, verbose=False):
            class _R:
                boxes = [_Box(0, [10, 10, 180, 35], 0.95)]

            return [_R()]

    monkeypatch.setattr(receipts, "ocr_box", lambda img, xyxy, **kw: "YOLO STORE")
    monkeypatch.setattr(
        receipt_text,
        "read_receipt_text",
        lambda img, lang=None, native_words=None: {
            "fields": {
                "store": {"value": "TEXT STORE", "raw_text": "TEXT STORE", "box_confidence": 0.8, "bbox": [10.0, 10.0, 180.0, 35.0], "source": "text"},
                "total": {"value": "19.99", "raw_text": "Total 19.99", "box_confidence": 0.85, "bbox": [10.0, 300.0, 180.0, 325.0], "source": "text"},
            },
            "items": [],
        },
    )
    out = receipts.extract_receipt_bytes(_png_bytes(), "ticket.png", model=_FakeModel())
    by_label = {f["label"]: f for f in out["fields"]}
    assert by_label["STORE"]["text"] == "YOLO STORE" and by_label["STORE"]["source"] == "detector"
    assert by_label["TOTAL"]["text"] == "19.99" and by_label["TOTAL"]["source"] == "text"


def test_service_routes_receipt_cheque_contract_without_pt_files(monkeypatch):
    monkeypatch.setattr(invoice_yolo, "model_available", lambda path=None: False)
    monkeypatch.setattr(receipts, "model_available", lambda path=receipts.MODEL_PATH: False)
    monkeypatch.setattr(cheques, "model_available", lambda path=cheques.MODEL_PATH: False)
    monkeypatch.setattr(contracts, "model_available", lambda path=contracts.MODEL_PATH: False)

    svc = service.DocumentService()
    av = svc.available()
    assert av["receipt"] is True and av["cheque"] is True and av["contract"] is True

    monkeypatch.setattr(receipts, "extract_receipt_bytes", lambda data, fn="r": {"file": fn, "fields": [], "items": [], "row": {"file": fn}, "columns": receipts.RECEIPT_COLUMNS})
    monkeypatch.setattr(cheques, "extract_cheque_bytes", lambda data, fn="c": {"file": fn, "fields": [], "items": [], "row": {"file": fn}, "columns": cheques.CHEQUE_COLUMNS})
    monkeypatch.setattr(contracts, "extract_contract_bytes", lambda data, fn="k": {"file": fn, "fields": [], "items": [], "row": {"file": fn}, "columns": contracts.CONTRACT_COLUMNS})

    monkeypatch.setattr(router, "quick_text", lambda img, max_side=1400: "receipt cashier merci visa")
    assert svc.extract(_png_bytes(400, 900), "r.png", doc_type="auto")["doc_type"] == "receipt"

    monkeypatch.setattr(router, "quick_text", lambda img, max_side=1400: "payez contre ce cheque non endossable")
    assert svc.extract(_png_bytes(1000, 450), "c.png", doc_type="auto")["doc_type"] == "cheque"

    monkeypatch.setattr(router, "quick_text", lambda img, max_side=1400: "loan agreement between the undersigned lender borrower interest rate")
    assert svc.extract(_png_bytes(800, 1130), "k.png", doc_type="auto")["doc_type"] == "contract"


def test_extract_pdf_native_words_digital_and_blank():
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz

    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((72, 72), "INVOICE #INV-2025-001\nTotal Amount: 1450.00 EUR\nDate: 2025-05-01")
    p2 = doc.new_page(width=595, height=842)  # blank page -> simulates scanned page with no embedded text
    _ = p2
    pdf_bytes = doc.tobytes()
    doc.close()

    pages = extract_pdf_native_words(pdf_bytes, dpi=144)
    assert len(pages) == 2
    assert pages[0] is not None and any("INV-2025-001" in w["text"] for w in pages[0])
    assert all(w["conf"] == 99.0 for w in pages[0])
    assert pages[1] is None
