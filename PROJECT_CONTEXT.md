# DocuMind AI — Complete Technical Project Context & Architecture Guide

> **Purpose**: This document provides an exhaustive, self-contained overview of the **DocuMind** codebase. It is designed to give an AI assistant (such as Gemini) complete technical context regarding the architecture, workflows, data models, APIs, search engine, user interface, testing suite, and configuration so it can diagnose issues and implement features accurately.

---

## 1. Executive Summary & Vision

**DocuMind** is an end-to-end intelligent document processing (IDP) and extraction platform written in Python. It converts images and scanned PDFs of financial and legal documents into clean, structured data and per-document-type CSV exports without mixing formats.

### Core Capabilities
- **Multi-Document Support**: Supports 4 distinct document classes:
  1. `invoice` (Commercial Invoices: buyer, vendor, invoice number, date, amounts, VAT, line items table).
  2. `receipt` (Retail / Point of Sale Receipts: store name, date, total, tax, payment method).
  3. `cheque` (Bank Cheques: payee, amount in figures, amount in words, bank, date, account number).
  4. `contract` (Loan Agreements & Contracts: borrower, lender, principal amount, interest rate, dates, signatures).
- **YOLO Box Detection + Targeted OCR**: Rather than relying purely on noisy full-page OCR, YOLOv11 detectors identify the exact bounding boxes of key field values, and specialized OCR engines read each detected box.
- **Ensemble OCR**: Combines **Tesseract OCR** (with bilingual `eng+fra` and optional Arabic support) with **TrOCR** (`microsoft/trocr-base-handwritten`) for handwriting recognition on cheques and signed forms.
- **Automated Validation & Math Checks**: Automated integrity rules verify that subtotals + tax equal the grand total, line items reconcile, and dates are coherent.
- **Full-Text BM25 Search Engine**: In-memory Okapi BM25 retrieval across extracted fields, line items, OCR text, and file names with term scoring and contextual snippet highlights.
- **Dual Runtime Interfaces**:
  1. **Streamlit UI** (`streamlit_app.py`): Interactive front-end for uploading, reviewing bounding box overlays, live reading animations, analytics charts, history searching, and CSV/ZIP downloads.
  2. **FastAPI Backend** (`documind/api/`): Headless REST API supporting user authentication, processing pipelines, document history, and exports.

---

## 2. System Architecture & Data Flow

```mermaid
flowchart TD
    User([User / Client]) -->|Upload Scan / PDF| UI[Streamlit UI / FastAPI]
    UI --> Service[DocumentService Router]
    
    subgraph Preprocessing [documind.preprocessing]
        Service --> Prep[Deskew, Normalize, Canonical Color, PDF-to-Image]
    end

    subgraph Detection [documind.inference]
        Prep --> Router{Document Classifier / Router}
        Router -->|Invoice| YOLO_Inv[YOLOv11 Invoice Detector]
        Router -->|Receipt| YOLO_Rec[YOLOv11 Receipt Detector]
        Router -->|Cheque| YOLO_Chq[YOLOv11 Cheque Detector]
        Router -->|Contract| YOLO_Ctr[YOLOv11 Contract Detector]
    end

    subgraph OCR_Ensemble [documind.ocr]
        YOLO_Inv & YOLO_Rec & YOLO_Ctr --> Tess[Tesseract Engine]
        YOLO_Chq --> Ensemble[Tesseract + TrOCR Handwriting Ensemble]
        Tess & Ensemble --> Reconstruct[Reading Order & Spatial Reconstructor]
    end

    subgraph PostProcessing [documind.inference.postprocess]
        Reconstruct --> FieldRules[Field Normalization & Date Parser]
        FieldRules --> LineItems[Table & Line Items Extractor]
        LineItems --> Checks[Validation & Math Integrity Checks]
    end

    subgraph Storage_Search [Storage & BM25 Search]
        Checks --> DB[(SQLite: documind.db)]
        Checks --> BM25[BM25 Okapi Index]
    end

    Checks --> Export[Per-Type CSV / JSON / ZIP]
```

---

## 3. Directory & File Structure

```
documind/
├── .env / .env.example             # Environment variables (Tesseract path, OCR languages)
├── .streamlit/
│   └── config.toml                 # Streamlit server config & dark/amber UI theme definition
├── data/
│   ├── documind.db                 # SQLite database (users, sessions, history)
│   ├── raw/                        # Original raw datasets (FATURA, etc.)
│   ├── interim/                    # OCR cache and intermediate artifacts
│   ├── processed/                  # YOLO datasets and corpus.jsonl
│   ├── scans/                      # Persisted user uploads: data/scans/<user_id>/<file>
│   └── toy/                        # Fake synthetic dataset for headless pipeline tests
├── documind/
│   ├── __init__.py
│   ├── config.py                   # Central paths, environment loader, Tesseract configuration
│   ├── api/                        # FastAPI REST API
│   │   ├── main.py                 # FastAPI app, CORS, error handlers, static mounts
│   │   └── accounts.py             # User auth, JWT sessions, history CRUD, BM25 search endpoint
│   ├── data/                       # Dataset ingest, annotation parsers, YOLO label conversion
│   │   ├── audit.py, corpus.py, inspect_dataset.py, labeling.py, labels.py, loader.py
│   │   └── prepare_invoices.py, prepare_receipts.py, prepare_cheques.py, prepare_contracts.py
│   ├── features/                   # Feature extraction, layout analysis, patterns, search
│   │   ├── bm25.py                 # Okapi BM25 document indexing and retrieval engine
│   │   ├── builder.py, layout.py   # Row layout grouping, spatial feature representations
│   │   └── patterns.py             # Regex patterns for amounts, dates, tax IDs, IBANs
│   ├── inference/                  # Prediction services, extraction pipelines, integrity checks
│   │   ├── service.py              # DocumentService entry point (extract, routing, caching)
│   │   ├── extractor.py            # Generic extractor, box cropper, OCR coordinator
│   │   ├── invoice_yolo.py         # Invoice YOLO detector and field binder
│   │   ├── receipts.py, cheques.py, contracts.py # Specialized document extractors
│   │   ├── invoice_checks.py       # Math validation (totals, subtotal + tax = total)
│   │   ├── postprocess.py          # Line item table reconstruction from bounding boxes
│   │   ├── date_reader.py, dates.py # Multilingual date parser (French, English, ISO)
│   │   ├── confidence.py           # Field-level and document-level confidence scorer
│   │   ├── router.py               # Document type classification router
│   │   └── export.py, cli.py       # CSV/JSON exporters and command-line runner
│   ├── ocr/                        # OCR engines and image transcription
│   │   ├── engine.py               # Tesseract wrapper with language fallback and preprocessing
│   │   ├── handwriting.py, trocr.py # Microsoft TrOCR transformer for handwritten text
│   │   ├── ensemble.py             # Voting/weighted ensemble between Tesseract and TrOCR
│   │   ├── crops.py, lines.py      # Bounding box sub-image cropping and line slicing
│   │   └── reconstruct.py, refine.py # Text spatial reconstruction & character refinement
│   ├── preprocessing/              # Image & PDF preparation
│   │   ├── image.py                # Deskew, shadow removal, contrast auto-leveling
│   │   ├── canonical.py            # Coordinate normalization and canonical rotation
│   │   ├── pdf.py                  # PyMuPDF/pdf2image multi-page PDF rasterizer
│   │   └── augment.py              # Training image distortions (blur, lighting, noise)
│   ├── training/                   # Model training and evaluation scripts
│   │   ├── train_invoices.py, train_receipts.py, train_cheques.py, train_contracts.py
│   │   ├── evaluate.py, evaluate_ocr.py, receipts_eval.py, splits.py
│   └── ui/                         # Streamlit front-end implementation
│       ├── views.py                # Page views: auth_view, dashboard_view, read_view, history_view, profile_view
│       ├── backend.py              # Parity layer: LocalBackend (in-process) vs ApiBackend (HTTP client)
│       ├── theme.py                # CSS styles, animations, SVGs, widgets, badges, cards
│       ├── charts.py               # Pure SVG/HTML visual charts (KPI cards, sparklines, donuts, heatmaps)
│       └── helpers.py              # Formatting utilities, type filters, CSV export builders
├── models/                         # YOLO model weights (.pt files)
├── notebooks/                      # Jupyter training notebooks for each document type
├── reports/                        # Model evaluation summaries, preview images, metrics
├── scripts/                        # Synthetic data generators and preparation CLI scripts
├── tests/                          # Automated Pytest suite (30+ test suites)
├── streamlit_app.py                # Streamlit application entrypoint
└── requirements.txt                # Python project dependencies
```

---

## 4. Database Schema & Data Models

DocuMind uses standard SQLite (`data/documind.db`) with zero external DB dependencies.

### Tables

1. **`users`**:
   - `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   - `email`: TEXT UNIQUE (lowercased, validated)
   - `name`: TEXT
   - `salt`: TEXT (hex random salt for PBKDF2/HMAC hashing)
   - `pw`: TEXT (hash of password + salt using SHA-256)
   - `created`: REAL (Unix timestamp)

2. **`sessions`**:
   - `token`: TEXT PRIMARY KEY (cryptographically secure hex token)
   - `user_id`: INTEGER (foreign key to `users.id`)
   - `created`: REAL (Unix timestamp)

3. **`history`**:
   - `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   - `user_id`: INTEGER (foreign key to `users.id`)
   - `file`: TEXT (original filename)
   - `created`: REAL (Unix timestamp)
   - `n_fields`: INTEGER (number of extracted fields)
   - `conf`: REAL (aggregate extraction confidence, 0.0 - 1.0)
   - `n_items`: INTEGER (number of line items detected)
   - `total`: TEXT (extracted total amount string)
   - `ms`: INTEGER (processing time in milliseconds)
   - `doc_type`: TEXT DEFAULT 'invoice' ('invoice', 'receipt', 'cheque', 'contract')
   - `img`: TEXT (relative path to scan in `data/scans/<user_id>/...` or NULL)
   - `result`: TEXT (JSON string holding the complete extraction dictionary)

### Extraction Result JSON Structure
```json
{
  "file": "invoice_001.pdf",
  "doc_type": "invoice",
  "doc_type_source": "auto",
  "n_pages": 1,
  "fields": [
    {
      "label": "TOTAL",
      "text": "1,450.00",
      "confidence": 0.94,
      "bbox": [120, 450, 210, 480],
      "page": 1
    }
  ],
  "items": [
    {
      "description": "Industrial drill bit 10mm",
      "qty": "5",
      "amount": "250.00",
      "bbox": [50, 200, 400, 230],
      "page": 1
    }
  ],
  "checks": {
    "amount_match": true,
    "has_required_fields": true
  },
  "warnings": [
    {
      "code": "amount_mismatch",
      "message": "Calculated subtotal + tax differs by 0.05 from total"
    }
  ],
  "row": {
    "file": "invoice_001.pdf",
    "TOTAL": "1,450.00",
    "DATE": "2026-01-15"
  },
  "columns": ["file", "TOTAL", "DATE"],
  "pages": [
    {
      "page": 1,
      "size": [800, 1100],
      "text": "Raw OCR full text..."
    }
  ]
}
```

---

## 5. BM25 Search Engine (`documind/features/bm25.py`)

DocuMind features an in-memory **Okapi BM25** ranking and retrieval engine for fast search over document history.

### How It Works:
- **Index Construction** (`BM25Index.from_records`):
  - Extracts searchable text from every record: file name, document type, all field labels & values, line item descriptions, table rows, and page OCR text (`document_to_searchable_text`).
  - Normalizes text (case-folding, accent removal via Unicode NFKD: `é` $\rightarrow$ `e`).
  - Tokenizes on alphanumeric boundaries (`re.findall(r"[a-z0-9]+", clean)`).
  - Precomputes document lengths, average document length ($avgdl$), term frequencies ($TF$), and document frequencies ($DF$).
- **Scoring Formula**:
  $$\text{Score}(D, Q) = \sum_{t \in Q} \text{IDF}(t) \cdot \frac{TF(t, D) \cdot (k_1 + 1)}{TF(t, D) + k_1 \cdot \left(1 - b + b \cdot \frac{|D|}{avgdl}\right)}$$
  - Default parameters: $k_1 = 1.5$, $b = 0.75$.
  - Smoothed positive IDF: $\text{IDF}(t) = \ln\left(\frac{N - DF(t) + 0.5}{DF(t) + 0.5} + 1\right)$.
- **Snippet Extractor** (`extract_snippet`):
  - Identifies the highest-density matching line in the document.
  - Centers a 140-character window around the matched query term.
- **Backend & API Integration**:
  - API endpoint: `GET /history/search?q={query}&doc_type={type}`.
  - Returns records ranked by `bm25_score` descending, with `matched_terms` and `snippet`.
  - Streamlit UI displays the score and matched snippet in the history dataframe.

---

## 6. Front-End Architecture & Backend Parity

The UI is built with **Streamlit** and designed with an abstraction layer guaranteeing parity between local mode and API client mode.

### The Backend Interface (`documind/ui/backend.py`)
Both `LocalBackend` and `ApiBackend` implement the exact same methods:
- `register(name, email, password)`
- `login(email, password)`
- `me(token)`
- `extract(token, file_bytes, filename, doc_type)`
- `history(token)`
- `search_history(token, query, doc_type)`
- `history_item(token, hid)`
- `history_image(token, hid)`
- `delete_history(token, hid)`
- `stats(token)`
- `dataset_zip(token)`
- `change_password(token, old_pw, new_pw)`
- `delete_account(token, pw)`

### UI Pages (`documind/ui/views.py`)
1. **Auth View**: Sign In / Create Account with tabbed form, or "Continue as guest" (no documents saved).
2. **Dashboard View**: Metric counters, animated SVG KPI cards, extraction volume trends, doughnut chart of document types.
3. **Read View**: Drag-and-drop file uploader supporting PNG, JPG, WEBP, and PDF. Shows live CSS reading pipeline animations, bounding box visualization overlaid on original scans, field editor, line item table, and validation warnings.
4. **History View**: Table of processed documents with BM25 keyword search, document type filter, warnings toggle, document detail viewer, scan image preview, single document deletion, and per-type CSV export (`invoices.csv`, `cheques.csv`, etc.) or all-in-one ZIP.
5. **Profile View**: Account details, processing statistics, password update, and account deletion.

### Design System & Theme (`documind/ui/theme.py`)
- High-contrast dark theme: `#000000` pitch black background, `#141414` surface cards, `#ff9900` amber-orange accent, `#ffffff` typography.
- Interactive animations: `@keyframes` for card pop-ins, scanning laser on document previews, SVG checkmark drawing, progress counters.
- Zero external font / CDN dependencies: works completely offline.

---

## 7. REST API Endpoints (`documind/api/`)

FastAPI app served at `http://localhost:8000`:

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `POST` | `/auth/register` | Create user account | No |
| `POST` | `/auth/login` | Login and receive bearer token | No |
| `GET` | `/auth/me` | Fetch active user profile | Yes (`Authorization: Bearer <token>`) |
| `POST` | `/auth/change-password` | Update account password | Yes |
| `POST` | `/auth/delete` | Delete account and all user data | Yes |
| `POST` | `/extract` | Process an uploaded document | Optional (guest if omitted) |
| `GET` | `/history` | List all processed documents | Yes |
| `GET` | `/history/search` | Search history using BM25 (`?q=...&doc_type=...`) | Yes |
| `GET` | `/history/{hid}` | Get extraction details for document | Yes |
| `GET` | `/history/{hid}/image` | Get original uploaded scan | Yes |
| `DELETE` | `/history/{hid}` | Delete single history record & scan | Yes |
| `GET` | `/stats` | Aggregate usage statistics | Yes |
| `GET` | `/dataset/zip` | Download ZIP of per-type CSVs & JSONL | Yes |

---

## 8. Development, Testing & Running

### Environment & Virtualenv
- Python version: Python 3.11
- Virtualenv path: `.venv/`
- Windows execution: `.venv\Scripts\python.exe`
- Package management: `pip install -r requirements.txt`

### Running the Applications
- **Streamlit Web UI**:
  ```powershell
  .venv\Scripts\streamlit.exe run streamlit_app.py --server.port 8501
  ```
- **FastAPI Server**:
  ```powershell
  .venv\Scripts\uvicorn.exe documind.api.main:app --host 0.0.0.0 --port 8000 --reload
  ```

### Running Tests
All tests are located in `tests/` and use pytest:
```powershell
# Run BM25 search tests
.venv\Scripts\python.exe -m pytest tests/test_bm25.py

# Run UI backend parity tests
.venv\Scripts\python.exe -m pytest tests/test_ui_backend.py

# Run Streamlit headless AppTest suites
.venv\Scripts\python.exe -m pytest tests/test_streamlit_pages.py tests/test_streamlit_ui.py

# Run theme & CSS validator tests
.venv\Scripts\python.exe -m pytest tests/test_ui_theme.py

# Run full test suite
.venv\Scripts\python.exe -m pytest
```

---

## 9. Important Architectural Conventions & Gotchas

1. **SQLite Function Name Scoping**:
   - In `documind/api/accounts.py`, the database query helper is named `q(sql, args)`.
   - **Never** name endpoint parameters or local variables `q` in `accounts.py`, as doing so shadows the function and causes `'NoneType' object is not callable` errors.
2. **FastAPI Query Aliasing vs Python Calls**:
   - In `accounts.py`, `history_search(query: str = Query("", alias="q", ...))` uses `query` as the Python parameter name.
   - When calling this directly from `LocalBackend`, pass `query=...` (not `q=...`).
3. **HTML / CSS Validation Rigor**:
   - `tests/test_ui_theme.py` runs a strict `HTMLParser` that verifies every tag is closed or explicitly declared in `VOID = {"br", "hr", "img", "input", "meta", "link", "path", "circle", "rect", "stop"}`.
   - Every class used in HTML generators must be declared as a CSS class in `T.CSS`.
   - All `@keyframes` referenced in `animation:` properties must be defined.
4. **Per-Type Data Separation**:
   - DocuMind guarantees that document schemas are never merged. An invoice export will only contain invoice columns (`BUYER`, `SELLER`, `TOTAL`, `TAX`, etc.), receipts contain receipt columns, cheques contain cheque columns, and contracts contain contract columns.
