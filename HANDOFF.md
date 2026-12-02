# DocuMind — Handoff / Where to resume

Last session: **2026-11-29** · Branch: **switch-to-postgres** · Working tree **dirty** (see §5).

This file is the "pick up here" note. Read §1 and §6 first, then §5 before you commit anything.

---

## 1. What the last session was about

**Complaint:** "not all the fields are recognized and extracted — many important fields in bills, receipts,
cheques and contracts are ignored by the system."

**Answer:** it was not (only) an OCR problem. It was a **schema** problem plus an **untrained detector** problem.

### Root causes found (ranked by impact)

1. **The invoice schema was taken from the detector's class list.**
   `FieldExtractor.columns` did `csv_columns(self.classes)` and the label rules were called with `self.classes`.
   `models/invoices_yolo.pt` was trained with only 5 classes
   (`BUYER, DATE, INVOICE_NUMBER, TOTAL, VENDOR`), so **every other field was structurally impossible**:
   seller, seller e-mail/site, due date, amount due, tax breakdown, amount in words, IBAN / payment details,
   conditions, GSTIN, PO number… The rules already existed for these — they were just never allowed to run on
   those labels. Tests hid this because they call `fill_missing(..., classes=None)`, which means "all labels".
2. **The invoice detector is effectively untrained.** `reports/invoices_report.json`: mAP50 ≈ **2.8e-5**,
   recall ≈ **0.02**, 52 training images, 5 classes. On real documents it returns ~0 usable boxes, so the whole
   pipeline was actually running on the rules — which were capped by cause #1. Fixing #1 is what recovered fields.
3. **No validation of detector readings.** A garbage `DATE` ("02/") or `NUMBER` ("02/") from the OCR used to
   be kept *and* blocked the rules from finding the real value (rules only fill labels the detector did not produce).
4. **Label name mismatch.** Detector says `VENDOR` / `INVOICE_NUMBER`, checks and CSV expect `SELLER_NAME` / `NUMBER`.
5. **Glued totals labels.** OCR returns `TOTALTTC`; `_key_of()` / `_TRIGGER` did not match it, so on the
   BRAVICO invoice the **grand total was not extracted at all** even though the text was read correctly.
6. **Only one model exists** (`models/invoices_yolo.pt`). `receipts_yolo.pt`, `cheques_yolo.pt`,
   `contracts_yolo.pt` are absent → receipts/cheques/contracts had no field pipeline of their own.
7. **PDFs were always rasterized**, throwing away the embedded text layer (fast, exact, free).

---

## 2. What was changed (uncommitted work, all verified)

| File | Change |
|---|---|
| `documind/inference/fieldrules.py` | Added `INVOICE_SCHEMA` (24 fixed fields), `LABEL_ALIASES` (`VENDOR→SELLER_NAME`, `INVOICE_NUMBER→NUMBER`, `SUBTOTAL→SUB_TOTAL`, `VAT→TAX`, `CUSTOMER→BUYER`, …), `canonical_label()`. Schema is now **independent of what the detector learned**. |
| `documind/inference/extractor.py` | `self.schema`; CSV `columns` from schema; `split_invalid_fields()` drops implausible detector values into a per-page `rejected` list and emits `field_rejected` warnings; detector labels canonicalized; rules now run **after** totals rules and are bound to the schema; PDF native words short-circuit OCR/canonicalization. |
| `documind/inference/postprocess.py` | De-glues `(total\|montant\|net)(ttc\|tva\|ht)` before matching; `_TRIGGER` accepts `totalttc/totaltva/totalht/montantttc…`. |
| `documind/preprocessing/pdf.py` + `__init__.py` | New `extract_pdf_native_words(data, dpi)` → per-page word boxes in the same pixel space as `pdf_to_images`, `None` for scanned pages (<30 chars). |
| `documind/inference/receipts.py` | Detector is now optional (`SystemExit` → `detector_missing` note); missing/empty fields are filled by the new text reader; `source` is `detector` or `text`; also uses the PDF native words. |
| `documind/inference/receipt_text.py` (**new**, 214 lines) | Rule-based receipt reader (English + French): store, address, phone, date, time, receipt_no, subtotal, tax, total, payment_method, items. Safety net behind `receipts.py`. |
| `documind/inference/service.py` | `available()` reports receipt/cheque/contract as available (their readers no longer require a `.pt`). |
| `documind/ocr/trocr.py` | `max_new_tokens` 72 → 128 (long values were being truncated). |
| `tests/test_receipt_text.py` (**new**) | Covers EN/FR layouts, missing-model fallback, merge-without-overwrite, routing, PDF native words, glued `TOTALTTC`, total reconciliation. |
| `documind/inference/receipt_text.py` (2026-11-29) | `_fold()` now de-glues `TOTALTTC` / `SOUSTOTAL` / `MONTANTTVA` (new `_GLUE_RE`), so the grand total is matched. When no total line was read, `total = subtotal + tax` (`_to_number`, `_fmt_like`, `_field_union`, marked in `raw_text` as `subtotal + tax = …`). |
| `documind/inference/contract_text.py` (2026-11-29) | New `_loan_amount(T)`: scores every amount by its preceding words so the **loan principal** wins over the bank's share capital on the letterhead (`au capital de 824 174 000 MAD` was being taken as the amount). Fixes `3/110.jpg`: AMOUNT 240800.00, amount-in-words match, `payment_match` now **True**. |
| `tests/test_contract_text.py` (2026-11-29) | New `test_loan_principal_is_not_the_banks_share_capital`. |
| `documind/config.py` + `tessdata/` (**new**, 2026-11-29) | Project-local Tesseract packs: `tessdata/fra.traineddata` (tessdata_fast, 1.1 MB) plus `eng` / `osd` copied from the system install. `config.TESSDATA_DIR` (env `DOCUMIND_TESSDATA_DIR`, default `./tessdata`) sets `TESSDATA_PREFIX` when `eng.traineddata` is there — system packs still used if the folder is absent. `.env` `OCR_LANG` was `eng`, now `eng+fra`. |
| `documind/inference/fieldrules.py` (2026-11-29) | Seller-name fallback no longer picks the logo line. New `_name_score` (confidence, alphabetic token ratio, legal form, junk/symbol and 1-char-token penalties) plus `_clean_name`; median now taken over word heights instead of line heights (merged logo lines inflated it). `SELLER_ADDRESS` gets a junk-line break + per-line cleaning. Result on the four docs: `3/111` "Norsys Tech Solutions" (was logo noise), `6/116` "Borcelle" (was "N VO * E"), `6/117` "BRAVICO SARLAU" unchanged, `6/115` "MoeEntreprise SARL" (was "SET TVA rérscons"). |
| `documind/inference/date_reader.py` (2026-11-29) | When the language list includes both `fra` and `eng`, an extra `tesseract_eng` reading of the date box is added and voted: numeric dates no longer lose their last digit to the French model. Fixes `test_cheque_layout.py::test_british_cheque_end_to_end_with_a_detector_that_misses_most` under `eng+fra`. |
| `tests/test_invoice_fields_checks.py`, `tests/test_date_reader.py` (2026-11-29) | +2 seller-name tests (clean line wins over logo; no invention from unreadable letterhead) and +1 date test (`tesseract_eng` voting). |

Deliberately **not** changed: `FieldExtractor.classes` still returns the detector class names
(`tests/test_invoice_yolo.py:55` asserts it); the rules read `self.schema` instead.

### Measured effect on the four real documents (`data/scans`)

Schema fix (2026-11-28, `classes` → `schema`):

| Doc | Fields before | Fields after | Notes |
|---|---|---|---|
| `3/111.png` (Norsys tax invoice) | 7 | **15** | |
| `6/117.jpeg` (BRAVICO, `TOTAL TTC`) | 4 | **12** | TOTAL 74 623,00 recovered; `required_fields` check passes |
| `6/116.jpeg` (Borcelle, US) | 6 | **8** | garbage `DATE` removed, `NUMBER 52131` kept |
| `6/115.jpeg` (MonEntreprise, 350 px source) | 3 | **6** | still weak: source resolution, `low_quality` warning |

French pack (2026-11-29, same code, `OCR_LANG=eng` → `eng+fra`, invoice pipeline):

| Doc | eng | eng+fra | Change |
|---|---|---|---|
| `3/111.png` | 15 | 15 | `PAYMENT_DETAILS` / `SELLER_NAME` slightly different, both still partly garbled |
| `6/117.jpeg` | 12 | **15** | **+BUYER, +GSTIN_BUYER, +GSTIN_SELLER**; `TOTAL_WORDS` clean (`Soixante-quatorze mille six cent vingt-trois dirhams`) |
| `6/116.jpeg` | 8 | 8 | identical (US, English) |
| `6/115.jpeg` | 6 | **7** | +DUE_DATE, but values still wrong (`16/20/2025`, TOTAL `15000`): 350 px source, `low_quality` |

So the French pack is worth **+3 fields on the Moroccan invoice** and nothing on English docs. It does **not** fix the
low-resolution `115.jpeg`; that one needs a sharper source or a super-resolution step, not a language model.

Invoice CSV is now 24 fields + `N_ITEMS, CHECKS, ITEMS`, starting `file,SELLER_NAME,…`.

Receipt reader, `117.jpeg` as a receipt (`lang=eng+fra`, no `.pt`): **8 fields** — STORE, ADDRESS, PHONE, RECEIPT_NO,
PAYMENT, SUBTOTAL 63190,00, TAX 11433,00, **TOTAL 74623,00** — + 7 items, `detector_missing` note. TOTAL bug fixed.

Contract reader, `3/110.jpg` (no `.pt`): CONTRACT_DATE, TITLE, **AMOUNT 240800.00**, AMOUNT_WORDS, DURATION 2 ans,
RATE 5.15, MONTHLY_PAYMENT 10580.41; `amount_match` and `payment_match` both **True**. Still missing: names, IBAN
(`not_applicable` for this doc), signatures.

### Test status

- `pytest -q` → **269 passed, 3 skipped** (pre-2026-11-29 baseline); +2 receipt and +1 contract tests added since.
- 2026-11-29 run: `test_contract_text.py test_contracts.py test_receipt_text.py` → **32 passed**.
  Earlier subset: `test_receipt_text.py test_invoice_fields_checks.py test_invoice_yolo.py test_cheques.py`
  → **41 passed, 2 skipped**; `test_accounts_profile.py` → **6 passed**.
- 2026-11-29 full suite: **280 passed, 3 skipped** (after date_reader fix; the one prior failure was
  `test_cheque_layout.py::test_british_cheque_end_to_end_with_a_detector_that_misses_most` under `eng+fra`).

---

## 3. Environment / how to run

```bash
# tests (full suite ~4 min)
.venv/Scripts/python.exe -m pytest -q

# single doc through the invoice pipeline
KMP_DUPLICATE_LIB_OK=TRUE .venv/Scripts/python.exe - <<'PY'
from documind.inference.extractor import FieldExtractor
ex = FieldExtractor()
r = ex.extract_bytes(open("data/scans/6/117.jpeg","rb").read(), "117.jpeg")
for f in r["fields"]: print(f["label"], "=", f["text"])
PY

# UI
streamlit run streamlit_app.py
```

**Gotchas**

- `KMP_DUPLICATE_LIB_OK=TRUE` is required or the OCR/torch stack crashes on Windows.
- **`fra` is installed, project-local** (2026-11-29): `./tessdata/{eng,fra,osd}.traineddata`, activated by
  `documind/config.py` via `TESSDATA_PREFIX` (Tesseract 5 wants the tessdata folder itself). `--list-langs` →
  `eng, fra, osd`. If a run still warns `language 'fra' is not installed`, `TESSDATA_PREFIX` was already set in the
  shell and wins over the project folder. To use the system packs instead: `set TESSDATA_PREFIX=` (empty) or point
  `DOCUMIND_TESSDATA_DIR` elsewhere. (`TESSERACT_CMD` in `.env`.)
- `transformers` is not installed → TrOCR / handwriting / `rebuild_words` are unavailable (warnings only).
  `pip install -r requirements.txt` then `python -m documind.ocr.handwriting` (downloads ~1.3 GB).
- Each document takes 6–32 s (multiple full-page OCR passes).
- `.env` holds `TESSERACT_CMD`, `OCR_LANG=eng+fra`, `OCR_PSM=6`, `DOCUMIND_HANDWRITING`, `DOCUMIND_RECONSTRUCT`,
  model paths. Postgres settings are read as `PGDSN` or `PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD`
  (defaults `localhost:5432/documind`, user `postgres`). **`.env.example` does not document these yet.**

---

## 4. Ground truth for the sample documents (for the eval set)

- `6/117.jpeg` — BRAVICO SARL, Moroccan invoice. Total HT **63 190,00**, TVA **11 433,00**,
  **TOTAL TTC 74 623,00 MAD**, 11 line items.
- `6/116.jpeg` — Borcelle (US). Invoice **52131**, subtotal/tax/total **$285 / $0 / $285**, 3 items.
  Printed date is malformed: `02/ 026/ 2026`.
- `6/115.jpeg` — MonEntreprise SARL. NUMBER **FR-2025-001**, DATE **02/10/2025**, DUE **16/10/2025**,
  SUBTOTAL **1 250,00 €**, TAX **250,00 €**, TOTAL **1 500,00 €**, IBAN **FR76 3000 3000 0000 0000 0000 000**.
- `3/111.png` — Norsys tax invoice. NUMBER **INV-2025-0876**, 30 000 / 6 000 / 36 000.
- `3/110.jpg` — French car-loan contract, 892×1245 (contract reader sample).

Still-wrong values worth fixing: `SELLER_NAME` garbled on low-res/logo pages ("set) YA harecom", "N VO * E");
115's DATE/TAX/TOTAL wrong from OCR; 117's `CONDITIONS` garbled ("Conatoricn Conatoricn").

---

## 5. Working tree state — read before committing

```
 M documind/inference/{extractor,fieldrules,postprocess,receipts,service}.py
 M documind/inference/contract_text.py   <-- loan principal vs share capital (2026-11-29)
 M documind/config.py                    <-- project tessdata (2026-11-29)
 M documind/inference/date_reader.py      <-- extra eng date reading (2026-11-29)
 M documind/inference/fieldrules.py       <-- seller-name logo filtering (2026-11-29)
 M .env.example                          <-- DOCUMIND_TESSDATA_DIR documented
 M tests/test_contract_text.py           <-- +1 test (2026-11-29)
 M tests/test_date_reader.py             <-- +1 test (2026-11-29)
 M tests/test_invoice_fields_checks.py   <-- +2 tests (2026-11-29)
 M documind/ocr/trocr.py
 M documind/preprocessing/{pdf.py,__init__.py}
 M documind/api/accounts.py          <-- 198 insertions / 3708 deletions
?? documind/inference/receipt_text.py
?? tests/test_receipt_text.py
?? tessdata/                        <-- eng/fra/osd packs, 16 MB (decide whether to commit)
?? HANDOFF.md                       <-- this file (untracked)
?? data/scans/6/                    <-- 115/116/117.jpeg, new sample docs
?? data/test_tmp.db                 <-- test artifact, do NOT commit
```

- **`documind/api/accounts.py` is a separate, unrelated change** (the SQLite→PostgreSQL migration on this branch:
  file went from ~4080 to 572 lines, now Postgres-only via `psycopg2`, schema in `SCHEMA`, `_test_dsn` helper).
  `tests/test_accounts_profile.py` passes. It is **not** part of the extraction work — commit it separately and
  check anything that still imports the SQLite helpers.
- `data/test_tmp.db` must be deleted or git-ignored.
- `data/scans/6/` are useful fixtures; decide whether to commit them (they are `jpeg`s, ~few hundred KB).
- Nothing has been committed. Suggested split: (a) extraction fix, (b) receipt text reader + tests,
  (c) Postgres accounts.

---

## 6. Next steps, in priority order

1. ~~Port the schema-driven fallback to cheques and contracts.~~ **Already in place** (verified 2026-11-29):
   `cheques.py` → `cheque_text.read_cheque_layout`, `contracts.py` → `read_contract_text`, both only on a
   missing/unreadable field and both survive `detector_missing`. No `.pt` is required. Remaining gap is
   quality, not wiring: contract names/IBAN/signatures are still missed on `3/110.jpg`, and there is **no
   cheque sample** in `data/scans` to exercise that path — add one.
2. ~~Fix TOTAL in `receipt_text.py`.~~ **Done 2026-11-29** (glued `TOTALTTC` + subtotal+tax reconciliation).
3. ~~Install `fra.traineddata` and re-measure.~~ **Done 2026-11-29** (project `tessdata/`, measurements above).
   Next quality steps that this exposed: `6/115.jpeg` needs a sharper source; `SELLER_NAME` is still garbage on
   `3/111.png` / `6/116.jpeg` (logo + letterhead lines bleed into the name box).
4. **Build a labelled eval set** from `data/scans` with per-field precision/recall (start with the ground truth
   in §4). Right now nothing measures field-level accuracy, so "did it get better?" is guesswork.
   Suggested: `scripts/eval_fields.py` emitting `reports/fields_eval.json`.
5. **Exercise the PDF text layer end-to-end.** `extract_pdf_native_words` is only unit-tested; there is no real
   digital PDF in `data/scans`. Drop one in and compare OCR vs native (expect a large speed win).
6. **Contract names / IBAN / signatures on `3/110.jpg`.** `read_contract_text` finds the terms but not the
   parties (the page uses "Banque Nationale du Sud" in the letterhead plus a signature block) and no
   signature boxes. Extend the person/name patterns in `contract_text.py` before reaching for a model.
7. **Detector is the long-term fix.** Options ranked in the previous analysis: (a) retrain YOLO on a real
   labelled set (≥500 invoices/doc type) — the current one is noise; (b) use a layout model
   (LayoutLMv3 / Donut / DiT) for key-value extraction; (c) an external IDP API. **Ask the user for constraints
   (GPU, budget, data residency, offline requirement) before choosing.** Until then, rules + schema are what work.

---

## 7. Open questions for the user

- Is offline-only a hard requirement? (Decides whether any cloud IDP/LLM extraction is on the table.)
- ~~Can French Tesseract data be added?~~ Yes — `./tessdata/fra.traineddata`. Arabic would be one more
  `ara.traineddata` dropped into the same folder (`OCR_LANG=eng+fra+ara`).
- Is the 16 MB `tessdata/` committed, or installed by a setup script? (Only `fra` is actually new; `eng`/`osd`
  are copies of the system files.) `transformers` is still not installed, so handwriting stays on Tesseract.
- Is the Postgres migration its own PR, or should it merge first?
- Are the fields in `INVOICE_SCHEMA` the right target list, or should it be trimmed per document type?
