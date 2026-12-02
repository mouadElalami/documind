"""One request cannot exhaust the server: batch size, PDF pages, pixels per picture / page, upload size.
    pytest -q tests/test_size_limits.py
"""
import io

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from documind.api import main
from documind.preprocessing import DocumentTooLarge, decode_image, extract_pdf_native_words, limits, pdf_to_images
from documind.ui.backend import BackendError, LocalBackend

try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz


def make_pdf(n_pages: int, size_pt: float = 72.0) -> bytes:
    doc = fitz.open()
    for k in range(n_pages):
        page = doc.new_page(width=size_pt, height=size_pt)
        page.insert_text((5, 30), f"Page {k + 1}", fontsize=8)
    return doc.tobytes()


def png(w: int, h: int) -> bytes:
    ok, enc = cv2.imencode(".png", np.full((h, w, 3), 255, np.uint8))
    return enc.tobytes()


def ok_result(filename="x.png"):
    return {"file": filename, "fields": [], "items": [], "row": {"file": filename}, "columns": ["file"], "doc_type": "invoice", "warnings": []}


@pytest.fixture
def renders(monkeypatch):
    """Counts every page PyMuPDF renders or reads text from."""
    calls = {"n": 0}
    real_pixmap, real_text = fitz.Page.get_pixmap, fitz.Page.get_text

    def pixmap(self, *a, **k):
        calls["n"] += 1
        return real_pixmap(self, *a, **k)

    def text(self, *a, **k):
        calls["n"] += 1
        return real_text(self, *a, **k)

    monkeypatch.setattr(fitz.Page, "get_pixmap", pixmap)
    monkeypatch.setattr(fitz.Page, "get_text", text)
    return calls


@pytest.fixture
def stub_extract(monkeypatch):
    calls = []

    def extract(data, filename, doc_type="auto"):
        calls.append(filename)
        return ok_result(filename)

    monkeypatch.setattr(main._service, "extract", extract)
    return calls


# ------------------------------------------------------------------------------------------------ batch size
def test_too_many_files_in_a_batch_is_413_before_any_extraction(monkeypatch, stub_extract):
    monkeypatch.setattr(main, "MAX_BATCH_FILES", 3)
    monkeypatch.setitem(main.app.dependency_overrides, main.accounts.current_user, lambda: {"id": 1, "name": "T", "email": "t@example.com"})
    h = {"Authorization": "Bearer test"}                       # batch needs a signed-in user
    files = [("files", (f"f{k}.png", png(20, 20), "image/png")) for k in range(4)]
    r = TestClient(main.app).post("/extract/batch", files=files, params={"format": "json"}, headers=h)
    assert r.status_code == 413 and "MAX_BATCH_FILES" in r.json()["detail"]
    assert stub_extract == []
    ok = TestClient(main.app).post("/extract/batch", files=files[:3], params={"format": "json"}, headers=h)
    assert ok.status_code == 200 and len(stub_extract) == 3


# ------------------------------------------------------------------------------------------------ PDF pages
def test_pdf_over_the_page_limit_is_refused_before_any_page_is_rendered(monkeypatch, renders):
    monkeypatch.setattr(limits, "MAX_PDF_PAGES", 3)
    data = make_pdf(4)
    with pytest.raises(DocumentTooLarge, match="4 pages; the limit is 3"):
        pdf_to_images(data, 300)
    with pytest.raises(DocumentTooLarge):
        extract_pdf_native_words(data, 300)
    r = TestClient(main.app).post("/extract", files={"file": ("big.pdf", data, "application/pdf")}, params={"doc_type": "receipt"})
    assert r.status_code == 413 and r.json()["detail"].startswith("big.pdf: The PDF has 4 pages") and "MAX_PDF_PAGES" in r.json()["detail"]
    r = TestClient(main.app).post("/extract", files={"file": ("big.pdf", data, "application/pdf")})          # auto: the router renders first
    assert r.status_code == 413
    assert renders["n"] == 0


def test_pdf_exactly_at_the_page_limit_still_works(monkeypatch):
    monkeypatch.setattr(limits, "MAX_PDF_PAGES", 3)
    data = make_pdf(3)
    assert len(pdf_to_images(data, 100)) == 3 and len(extract_pdf_native_words(data, 100)) == 3
    r = TestClient(main.app).post("/extract", files={"file": ("ok.pdf", data, "application/pdf")}, params={"doc_type": "receipt"})
    assert r.status_code == 200, r.text
    assert r.json()["doc_type"] == "receipt"


def test_huge_pdf_page_is_refused_before_rendering(renders):
    data = make_pdf(1, size_pt=72 * 100)                      # a 100 x 100 inch page: 900 megapixels at 300 dpi
    with pytest.raises(DocumentTooLarge, match="100 x 100 inches: at 300 dpi that is 900 megapixels"):
        pdf_to_images(data, 300)
    assert renders["n"] == 0


def test_local_backend_raises_the_same_page_limit_error(monkeypatch):
    monkeypatch.setattr(limits, "MAX_PDF_PAGES", 2)
    with pytest.raises(BackendError) as e:
        LocalBackend(main._service).extract(None, make_pdf(3), "scan.pdf", "receipt")
    assert e.value.status == 413 and e.value.detail.startswith("scan.pdf: The PDF has 3 pages") and "MAX_PDF_PAGES" in e.value.detail
    with pytest.raises(BackendError) as e:                    # auto-detect goes through the router first
        LocalBackend(main._service).extract(None, make_pdf(3), "scan.pdf", "auto")
    assert e.value.status == 413


# ------------------------------------------------------------------------------------------------ pixels per picture
def test_image_over_the_pixel_limit_is_rejected_with_a_clear_error(monkeypatch):
    monkeypatch.setattr(limits, "MAX_IMAGE_PIXELS", 1_000_000)
    big = png(2000, 1000)
    with pytest.raises(DocumentTooLarge, match=r"2000 x 1000 px \(2 megapixels\); the limit is 1 megapixels"):
        decode_image(big)
    for doc_type in ("auto", "receipt", "cheque", "contract"):                 # OpenCV and Pillow readers alike
        r = TestClient(main.app).post("/extract", files={"file": ("huge.png", big, "image/png")}, params={"doc_type": doc_type})
        assert r.status_code == 413 and "MAX_IMAGE_PIXELS" in r.json()["detail"], (doc_type, r.text)
    decode_image(png(1000, 1000))                             # exactly at the limit: fine


def test_pillow_decompression_bomb_becomes_the_same_error(monkeypatch):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100_000)                  # Pillow refuses above twice its limit
    with pytest.raises(DocumentTooLarge, match="1 megapixels"):
        limits.check_image_bytes(png(1000, 1000))


# ------------------------------------------------------------------------------------------------ upload size
def test_upload_just_over_the_limit_is_413_and_just_under_works(monkeypatch, stub_extract):
    monkeypatch.setattr(main, "MAX_UPLOAD_MB", 1)
    over = b"x" * (1024 * 1024 + 1)
    r = TestClient(main.app).post("/extract", files={"file": ("over.png", over, "image/png")})
    assert r.status_code == 413 and "larger than 1 MB" in r.json()["detail"]
    under = b"x" * (1024 * 1024 - 1)
    r = TestClient(main.app).post("/extract", files={"file": ("under.png", under, "image/png")})
    assert r.status_code == 200 and stub_extract == ["under.png"]


def test_clearly_oversized_request_is_refused_from_its_content_length(monkeypatch, stub_extract):
    monkeypatch.setattr(main, "MAX_UPLOAD_MB", 1)
    r = TestClient(main.app).post("/extract", files={"file": ("big.png", b"x" * (3 * 1024 * 1024), "image/png")})
    assert r.status_code == 413 and r.json()["detail"].startswith("Request too large")
    assert stub_extract == []


def test_oversized_chunked_upload_is_cut_off_while_it_arrives(monkeypatch, stub_extract):
    monkeypatch.setattr(main, "MAX_UPLOAD_MB", 1)
    boundary = "xyzBOUNDARY"
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"big.png\"\r\n"
            "Content-Type: image/png\r\n\r\n").encode()
    sent = {"chunks": 0}

    def body():                                                # no Content-Length: sent with chunked transfer encoding
        yield head
        for _ in range(8):                                     # 8 MB in 256 KB chunks
            for _ in range(4):
                sent["chunks"] += 1
                yield b"x" * (256 * 1024)
        yield f"\r\n--{boundary}--\r\n".encode()

    r = TestClient(main.app).post("/extract", content=body(), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    assert r.status_code == 413 and r.json()["detail"].startswith("Request too large")
    assert stub_extract == []


def test_streamlit_page_applies_the_same_upload_limit(monkeypatch):
    from documind import config
    from documind.ui import views
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 1)
    assert views.too_big(1024 * 1024 + 1, "a.png") == "a.png: larger than 1 MB (MAX_UPLOAD_MB)"
    assert views.too_big(1024 * 1024, "a.png") is None
    e = views.read_entry(None, None, "a.png", b"x" * (1024 * 1024 + 1), "auto")
    assert e["result"] is None and "MAX_UPLOAD_MB" in e["error"]
