"""Field-level accuracy on the labelled sample documents.

    python scripts/eval_fields.py                       # ground truth: scripts/eval_fields_truth.json
    python scripts/eval_fields.py --truth other.json --out reports/fields_eval.json

Runs DocumentService.extract on every document of the truth file (a missing file is skipped), compares each expected
field with the result row (the CSV columns), prints one line per field and the % correct per document and overall,
and writes everything to reports/fields_eval.json. Amounts, numbers and dates are compared by value
("1 250,00" = "1250.00" = "1,250.00"; "02/10/2025" = "2025-10-02"), ids ignoring spaces and case, texts after removing
accents, case and punctuation (the expected text must appear in the result).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")          # the OCR / torch stack crashes on Windows without it
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from documind.config import REPORTS_DIR  # noqa: E402

TRUTH = Path(__file__).with_name("eval_fields_truth.json")


# ------------------------------------------------------------------------------------------------ value parsing
def parse_number(text: str) -> float | None:
    """'74 623,00 MAD' -> 74623.0, '$1,250.00' -> 1250.0, '5,15 %' -> 5.15, '24 mois' -> 24.0; None if there is no number."""
    m = re.search(r"-?\d[\d\s  .,']*", text or "")
    if not m:
        return None
    s = re.sub(r"[\s  ']", "", m.group(0)).rstrip(".,")
    if "," in s and "." in s:                                   # the last separator is the decimal one
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in s:                                              # 1250,00 / 5,15 -> decimal comma; 1,250 / 1,250,000 -> thousands
        tail = s.rpartition(",")[2]
        s = s.replace(",", ".") if s.count(",") == 1 and len(tail) != 3 else s.replace(",", "")
    elif s.count(".") > 1 or (s.count(".") == 1 and len(s.rpartition(".")[2]) == 3 and len(s.rpartition(".")[0]) <= 3):
        s = s.replace(".", "")                                  # 1.250 or 1.250.000: thousands
    try:
        return float(s)
    except ValueError:
        return None


def parse_date(text: str) -> dt.date | None:
    """Day-first numeric dates (02/10/2025, 2.10.25) or ISO (2025-10-02)."""
    t = text or ""
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.search(r"(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{2,4})", t)
        if not m:
            return None
        d, mo, y = map(int, m.groups())
        y += 2000 if y < 100 else 0
    try:
        return dt.date(y, mo, d)
    except ValueError:
        return None


def fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def alnum(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", text or "").upper()


def same(kind: str, expected: str, got: str) -> bool:
    """One cell of the row may hold several readings joined with ' | ' (a label found more than once): all must match."""
    parts = [p.strip() for p in (got or "").split(" | ") if p.strip()]
    if not parts:
        return False
    if kind == "text":
        return all(fold(expected) in fold(p) for p in parts)
    if kind == "iban":
        return any(alnum(expected) in alnum(p) for p in parts)        # payment details hold more than the IBAN
    if kind == "id":
        return all(alnum(p) == alnum(expected) for p in parts)
    if kind == "date":
        want = parse_date(expected)
        return all(parse_date(p) == want for p in parts)
    if kind in ("amount", "number", "count"):
        want = parse_number(expected)
        return all((v := parse_number(p)) is not None and abs(v - want) < 0.005 for p in parts)
    raise ValueError(f"unknown kind {kind!r}")


# ------------------------------------------------------------------------------------------------ run
def evaluate(truth_path: Path) -> dict:
    from documind.inference.service import DocumentService
    svc = DocumentService()
    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    docs, n_ok, n_all = [], 0, 0
    for doc in truth["documents"]:
        path = ROOT / doc["file"]
        if not path.exists():
            print(f"\n{doc['file']}: missing, skipped")
            docs.append({"file": doc["file"], "skipped": "missing"})
            continue
        t0 = time.perf_counter()
        result = svc.extract(path.read_bytes(), path.name, doc.get("doc_type", "auto"))
        seconds = time.perf_counter() - t0
        row = result.get("row", {})
        print(f"\n{doc['file']} ({result['doc_type']}, {seconds:.1f} s)")
        fields = []
        for label, (kind, expected) in doc["fields"].items():
            got = str(row.get(label, "") or "")
            ok = same(kind, expected, got)
            fields.append({"field": label, "kind": kind, "expected": expected, "got": got, "ok": ok})
            print(f"  {'ok  ' if ok else 'FAIL'} {label:16s} expected {expected!r:38s} got {got!r}")
        k = sum(f["ok"] for f in fields)
        n_ok, n_all = n_ok + k, n_all + len(fields)
        pct = round(100 * k / len(fields), 1) if fields else 0.0
        print(f"  -> {k}/{len(fields)} correct ({pct} %)")
        docs.append({"file": doc["file"], "doc_type": result["doc_type"], "seconds": round(seconds, 1), "correct": k, "total": len(fields),
                     "percent": pct, "fields": fields, "warnings": [w.get("code") for w in result.get("warnings", [])]})
    overall = round(100 * n_ok / n_all, 1) if n_all else 0.0
    print(f"\nOverall: {n_ok}/{n_all} fields correct ({overall} %) on {sum(1 for d in docs if 'skipped' not in d)} document(s)")
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = ""
    return {"date": dt.datetime.now().isoformat(timespec="seconds"), "commit": commit, "truth": str(truth_path.name),
            "overall": {"correct": n_ok, "total": n_all, "percent": overall}, "documents": docs}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--truth", type=Path, default=TRUTH)
    ap.add_argument("--out", type=Path, default=REPORTS_DIR / "fields_eval.json")
    a = ap.parse_args()
    report = evaluate(a.truth)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {a.out}")


if __name__ == "__main__":
    main()
