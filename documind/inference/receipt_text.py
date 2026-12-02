"""Read a retail receipt from its OCR text and line layout (English and French) — the safety net behind `receipts.py`.

When `models/receipts_yolo.pt` is missing or misses fields on an unseen receipt layout, this module reads the page
with Tesseract (or uses embedded PDF words) and extracts:
  store, address, phone, date, time, receipt_no, subtotal, tax, total, payment_method, and items.

The returned dict uses the same internal keys and value structure as `receipts.fields_from_boxes`:
  {"fields": {key: {"value", "raw_text", "box_confidence", "bbox", "source": "text"}}, "items": [...]}
"""
from __future__ import annotations

import re
import unicodedata

import cv2
import numpy as np
from PIL import Image

from ..config import OCR_LANG
from ..ocr import run_ocr
from .dates import find_dates
from .postprocess import _lines

AMOUNT_RE = re.compile(r"\d[\d\s\u00a0]*[.,]\d{2}\b")
DATE_RE = re.compile(r"\b\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{2,4}\b|\b\d{4}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{1,2}\b")
TIME_RE = re.compile(r"\b\d{1,2}\s?[:hH]\s?\d{2}(?:\s?:\s?\d{2})?\b")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s.\-()]{6,}\d)")

_SUBTOTAL_RE = re.compile(r"\b(?:sous[- ]?total|sub[- ]?total|total\s+ht|net\s+ht|montant\s+ht)\b")
_TAX_RE = re.compile(r"\b(?:tva|vat|taxe?s?|tps|tvq|gst)\b")
_TOTAL_RE = re.compile(r"\b(?:total\s+ttc|net\s+[aà]\s+payer|total\s+[aà]\s+payer|montant\s+total|amount\s+due|grand\s+total|total)\b")
_NOT_GRAND_TOTAL_RE = re.compile(r"\b(?:sous[- ]?total|sub[- ]?total|total\s+ht|total\s+(?:items?|articles?|qty|quantit[ey]))\b")
_RECEIPT_NO_RE = re.compile(r"(?:ticket|receipt|re[çc]u|caisse|facture|order|commande|n[°o]|#)\s*(?:n[°o]?|no\.?|num|#|:)?\s*[:#]?\s*([A-Z0-9][A-Z0-9\-/]{2,})", re.I)
_PAYMENT_RE = re.compile(r"\b(visa|mastercard|amex|carte(?:\s+bancaire)?|cb|credit\s*card|debit\s*card|card|esp[èe]ces|cash|tpe|sans\s+contact|contactless|ch[èe]que|cheque)\b", re.I)
_ADDR_RE = re.compile(r"\b(?:rue|avenue|av\.?|bd|boulevard|place|impasse|all[ée]e|street|st\.?|road|rd\.?|ave\.?|blvd|lot|bp|cedex|\d{5})\b|^\d{1,4}\s+[a-z]", re.I)
_SKIP_ITEM_RE = re.compile(r"\b(?:total|sous[- ]?total|sub[- ]?total|tva|vat|taxe?|change|rendu|monnaie|esp[èe]ces|cash|carte|visa|mastercard|cb|tpe|merci|thank|remise|discount|solde|net\s+[aà]\s+payer)\b")
_HEADER_STOP_RE = re.compile(r"\b(?:ticket|receipt|re[çc]u|caisse|date|total|sous[- ]?total|sub[- ]?total|tva|vat|qty|qt[ée]|article|item|prix|price)\b")
# Tesseract glues these words together on printed receipts: TOTALTTC, SOUS-TOTAL...
_GLUE_RE = re.compile(r"\b(total|montant|net|sous|sub|grand)(?=(?:ttc|ht|tva|tax|total)\b)")


def _fold(text: str) -> str:
    folded = "".join(c for c in unicodedata.normalize("NFKD", (text or "").lower()) if not unicodedata.combining(c))
    return _GLUE_RE.sub(r"\1 ", folded)


def _bbox(words: list[dict]) -> list[float]:
    return [
        round(min(float(w["x0"]) for w in words), 1),
        round(min(float(w["y0"]) for w in words), 1),
        round(max(float(w["x1"]) for w in words), 1),
        round(max(float(w["y1"]) for w in words), 1),
    ]


def _conf(words: list[dict]) -> float:
    cs = [float(w.get("conf", 60.0)) for w in words]
    return round(max(0.1, min(0.95, (sum(cs) / max(len(cs), 1)) / 100.0)), 2)


def _field(words: list[dict], value: str, raw_text: str | None = None) -> dict:
    return {
        "value": value,
        "raw_text": raw_text if raw_text is not None else value,
        "box_confidence": _conf(words),
        "bbox": _bbox(words),
        "source": "text",
    }


def _field_union(left: dict, right: dict, value: str, raw_text: str) -> dict:
    """A field backed by two already-read boxes (the reconciled total spans subtotal and tax)."""
    return {
        "value": value,
        "raw_text": raw_text,
        "box_confidence": round(min(left["box_confidence"], right["box_confidence"]), 2),
        "bbox": [min(left["bbox"][0], right["bbox"][0]), min(left["bbox"][1], right["bbox"][1]),
                 max(left["bbox"][2], right["bbox"][2]), max(left["bbox"][3], right["bbox"][3])],
        "source": "text",
    }


def _clean_amount(raw: str) -> str:
    return re.sub(r"[\s\u00a0]", "", raw or "")


def _to_number(raw: str) -> float | None:
    """'63 190,00' -> 63190.0 (null when the reading has no number)."""
    m = re.search(r"\d+(?:[.,]\d+)?", _clean_amount(raw).replace(",", "."))
    try:
        return float(m.group(0)) if m else None
    except ValueError:
        return None


def _fmt_like(value: float, sample: str) -> str:
    """Format a computed amount with the decimal mark the page uses ('74623,00' next to '63 190,00')."""
    return f"{value:.2f}".replace(".", ",") if "," in (sample or "") else f"{value:.2f}"


def parse_receipt_lines(words: list[dict], width: float = 1000.0, height: float = 1000.0) -> dict:
    """Extract receipt fields and line items from OCR word dicts."""
    if not words:
        return {"fields": {}, "items": []}
    lines = _lines(words)
    if not lines:
        return {"fields": {}, "items": []}

    parsed: list[dict] = []
    for ln in lines:
        ws = ln["words"]
        txt = " ".join(w["text"] for w in ws).strip()
        if not txt:
            continue
        parsed.append({"words": ws, "text": txt, "fold": _fold(txt), "y0": ln["y0"], "y1": ln["y1"], "x0": ln["x0"], "x1": ln["x1"]})

    fields: dict[str, dict] = {}
    used_lines: set[int] = set()

    # 1. Totals (bottom-up so the final total wins over intermediate totals)
    for idx in range(len(parsed) - 1, -1, -1):
        ln = parsed[idx]
        f = ln["fold"]
        amts = AMOUNT_RE.findall(ln["text"])
        if not amts:
            continue
        val = _clean_amount(amts[-1])
        if "subtotal" not in fields and _SUBTOTAL_RE.search(f):
            fields["subtotal"] = _field(ln["words"], val, ln["text"])
            used_lines.add(idx)
        elif "tax" not in fields and _TAX_RE.search(f):
            fields["tax"] = _field(ln["words"], val, ln["text"])
            used_lines.add(idx)
        elif "total" not in fields and _TOTAL_RE.search(f) and not _NOT_GRAND_TOTAL_RE.search(f):
            fields["total"] = _field(ln["words"], val, ln["text"])
            used_lines.add(idx)

    if "total" not in fields and "subtotal" in fields and "tax" in fields:          # the grand-total line was not read: add up what was
        sub, tax = _to_number(fields["subtotal"]["value"]), _to_number(fields["tax"]["value"])
        if sub is not None and tax is not None:
            value = _fmt_like(sub + tax, fields["subtotal"]["value"] or "")
            fields["total"] = _field_union(fields["subtotal"], fields["tax"], value, f"subtotal + tax = {value}")

    # 2. Date, time, receipt_no, payment_method, phone
    for idx, ln in enumerate(parsed):
        txt, f = ln["text"], ln["fold"]
        if "date" not in fields:
            m = DATE_RE.search(txt)
            if m:
                fields["date"] = _field(ln["words"], m.group(0).replace(" ", ""), txt)
            else:
                fd = next(iter(find_dates(txt)), None)
                if fd:
                    fields["date"] = _field(ln["words"], fd.text, txt)
        if "time" not in fields:
            m = TIME_RE.search(txt)
            if m:
                fields["time"] = _field(ln["words"], m.group(0).replace(" ", "").replace("H", "h"), txt)
        if "receipt_no" not in fields:
            m = _RECEIPT_NO_RE.search(txt)
            if m and re.search(r"\d", m.group(1)):
                fields["receipt_no"] = _field(ln["words"], m.group(1), txt)
        if "payment_method" not in fields:
            m = _PAYMENT_RE.search(txt)
            if m:
                fields["payment_method"] = _field(ln["words"], m.group(1), txt)
                used_lines.add(idx)
        if "phone" not in fields and not DATE_RE.search(txt):
            if re.search(r"\b(?:tel|t[ée]l|phone|fax)\b", f) or ln["y0"] < 0.4 * height:
                m = PHONE_RE.search(txt)
                if m and sum(c.isdigit() for c in m.group(0)) >= 8:
                    fields["phone"] = _field(ln["words"], " ".join(m.group(0).split()), txt)
                    used_lines.add(idx)

    # 3. Header: store name & address from top lines
    addr_lines: list[dict] = []
    for idx, ln in enumerate(parsed[:8]):
        if idx in used_lines or ln["y0"] > 0.38 * height:
            break
        txt, f = ln["text"], ln["fold"]
        if re.fullmatch(r"[\W_]+", txt):
            continue
        if _HEADER_STOP_RE.search(f) or AMOUNT_RE.search(txt) or DATE_RE.search(txt):
            if "store" in fields:
                break
            continue
        if "store" not in fields and len(re.findall(r"[A-Za-zÀ-ÿ]", txt)) >= 2 and not _ADDR_RE.search(f):
            fields["store"] = _field(ln["words"], txt, txt)
            used_lines.add(idx)
            continue
        if _ADDR_RE.search(f) and len(re.findall(r"[A-Za-zÀ-ÿ]", txt)) >= 3:
            addr_lines.append(ln)
            used_lines.add(idx)

    if addr_lines:
        addr_words = [w for l in addr_lines for w in l["words"]]
        addr_txt = ", ".join(l["text"] for l in addr_lines)
        fields["address"] = _field(addr_words, addr_txt, addr_txt)

    # 4. Line items: lines with a right-side amount that are not totals/payment/header
    items: list[dict] = []
    for idx, ln in enumerate(parsed):
        if idx in used_lines:
            continue
        txt, f = ln["text"], ln["fold"]
        if _SKIP_ITEM_RE.search(f):
            continue
        amts = list(AMOUNT_RE.finditer(txt))
        if not amts:
            continue
        last_amt = amts[-1]
        # Amount should be near the end of the line (allowing trailing currency/tax flag like "MAD" or "A")
        tail = txt[last_amt.end():].strip()
        if len(tail) > 8:
            continue
        left = txt[:last_amt.start()].strip(" -:*\t")
        if len(re.findall(r"[A-Za-zÀ-ÿ]", left)) < 2:
            continue
        qty = ""
        mq = re.match(r"^(\d{1,3})\s*[xX×]\s*(.+)$", left) or re.match(r"^(\d{1,2})\s+([A-Za-zÀ-ÿ].+)$", left)
        if mq:
            qty, left = mq.group(1), mq.group(2).strip()
        # Strip trailing "2 x 5.00" unit-price suffix if present
        left = re.sub(r"\s+\d+\s*[xX×]\s*\d[\d.,]*\s*$", "", left).strip()
        amt_str = _clean_amount(last_amt.group(0))
        items.append({
            "raw_text": txt,
            "description": left,
            "qty": qty,
            "amount": amt_str,
            "box_confidence": _conf(ln["words"]),
            "bbox": _bbox(ln["words"]),
        })

    return {"fields": fields, "items": items}


def read_receipt_text(img: Image.Image, lang: str | None = None, native_words: list[dict] | None = None) -> dict:
    """Run full-page OCR (or use native PDF words) and extract receipt fields + line items."""
    if native_words is not None:
        words = native_words
    else:
        rgb = np.asarray(img.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        use_lang = lang or OCR_LANG
        words = run_ocr(gray, scale=1.0, lang=use_lang, psm=4)
        if len(words) < 3:
            words = run_ocr(gray, scale=1.0, lang=use_lang, psm=11)
    return parse_receipt_lines(words, float(img.width), float(img.height))
