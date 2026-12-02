"""FastAPI backend.   Run:  uvicorn documind.api.main:app --reload --port 8000   (docs: http://localhost:8000/docs)"""
from __future__ import annotations

import asyncio
import io
import time
import weakref
import zipfile
from contextlib import asynccontextmanager

import anyio
import anyio.to_thread
from starlette.concurrency import run_in_threadpool

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from ..config import MAX_BATCH_FILES, MAX_CONCURRENT_EXTRACTIONS, MAX_UPLOAD_MB
from ..inference.extractor import ModelNotFound
from ..inference.service import CSV_NAMES, DocumentService
from ..preprocessing import DocumentTooLarge
from . import accounts, ratelimit


class _NoCacheStatic(StaticFiles):
    """Static files that the browser must revalidate on every load, so frontend updates show up without a hard refresh."""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache"
        return resp

@asynccontextmanager
async def _lifespan(_app):
    yield
    accounts.close_pool()                                               # shutdown: close the pooled Postgres connections


MB = 1024 * 1024
_MULTIPART_SLACK = 1 * MB                 # form boundaries, headers and the other fields around the file(s)


def _body_limit(path: str) -> int | None:
    """Largest request body accepted on an upload endpoint (None = not an upload endpoint)."""
    if path == "/extract":
        return MAX_UPLOAD_MB * MB + _MULTIPART_SLACK
    if path == "/extract/batch":
        return MAX_BATCH_FILES * MAX_UPLOAD_MB * MB + _MULTIPART_SLACK
    return None


class _UploadSizeLimit:
    """Refuse an oversized upload BEFORE Starlette receives and parses it (it spools the whole multipart body to disk first):
    a Content-Length over the limit gets a 413 without reading the body; a body without Content-Length (chunked) is counted
    as it arrives and cut off with a 413 as soon as it passes the limit."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        limit = _body_limit(scope.get("path", "")) if scope["type"] == "http" and scope.get("method") == "POST" else None
        if limit is None:
            return await self.app(scope, receive, send)
        detail = f"Request too large: more than {limit // MB} MB for {scope['path']} (MAX_UPLOAD_MB = {MAX_UPLOAD_MB} per file" +                  (f", MAX_BATCH_FILES = {MAX_BATCH_FILES})." if scope["path"] == "/extract/batch" else ").")
        length = dict(scope.get("headers") or []).get(b"content-length", b"")
        if length.isdigit() and int(length) > limit:
            return await JSONResponse({"detail": detail}, status_code=413, headers={"Connection": "close"})(scope, receive, send)
        seen = 0

        async def counting_receive():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise HTTPException(413, detail)               # FastAPI re-raises an HTTPException met while reading the body
            return message

        await self.app(scope, counting_receive, send)


class _ExtractionAdmission:
    """Before an extraction request's upload is read: /extract/batch needs a bearer token (401), one address may send
    EXTRACT_REQUESTS_PER_MINUTE requests a minute (429 + Retry-After), and at most MAX_CONCURRENT_EXTRACTIONS running plus
    MAX_QUEUED_EXTRACTIONS waiting are admitted (503 + Retry-After). /health and every other path are never limited."""

    PATHS = ("/extract", "/extract/batch")

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST" or scope.get("path") not in self.PATHS:
            return await self.app(scope, receive, send)
        if scope["path"] == "/extract/batch":
            auth = dict(scope.get("headers") or []).get(b"authorization", b"").decode("latin1")
            if not auth.lower().startswith("bearer ") or not auth[7:].strip():
                return await JSONResponse({"detail": "Please sign in: batch extraction needs an account."}, status_code=401,
                                          headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
        limiter = ratelimit.limiter                                  # looked up per request: tests replace it
        try:
            limiter.admit_extraction(ratelimit.client_ip(scope))
        except ratelimit.Limited as exc:
            status = 503 if isinstance(exc, ratelimit.QueueFull) else 429
            return await JSONResponse({"detail": str(exc)}, status_code=status,
                                      headers={"Retry-After": str(exc.retry_after)})(scope, receive, send)
        try:
            await self.app(scope, receive, send)
        finally:
            limiter.extraction_done()


app = FastAPI(title="DocuMind AI - extraction API", version="1.0", lifespan=_lifespan)
app.add_middleware(_UploadSizeLimit)
app.add_middleware(_ExtractionAdmission)                  # outside the size check: a refused request is never read
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])   # added last = outermost: the 413s get CORS headers too

app.include_router(accounts.router)


@app.exception_handler(accounts.DatabaseUnavailable)
async def _db_unavailable(_request, exc: accounts.DatabaseUnavailable):
    return JSONResponse(status_code=503, content={"detail": str(exc)})

_service = DocumentService()
DOC_TYPE = Query("auto", pattern="^(auto|invoice|receipt|cheque|contract)$", description="auto = the router decides; or force invoice / receipt / cheque / contract")


async def read_upload(f: UploadFile) -> bytes:
    """The file's bytes, read 1 MB at a time and refused (413) as soon as it passes MAX_UPLOAD_MB, so an oversized file is
    never held in memory whole."""
    limit = MAX_UPLOAD_MB * MB
    too_large = HTTPException(413, f"{f.filename}: larger than {MAX_UPLOAD_MB} MB (MAX_UPLOAD_MB)")
    if f.size is not None and f.size > limit:
        raise too_large
    buf = bytearray()
    while chunk := await f.read(MB):
        buf += chunk
        if len(buf) > limit:
            raise too_large
    if not buf:
        raise HTTPException(400, f"{f.filename}: empty file")
    return bytes(buf)


def _run(data: bytes, filename: str, doc_type: str) -> dict:
    try:
        return _service.extract(data, filename, doc_type)
    except ModelNotFound as exc:
        raise HTTPException(status_code=503, detail=str(exc))


# Extraction is 6-32 s of CPU-bound OCR. It runs in a worker thread so the event loop keeps answering (/health, history, sign-in),
# and at most MAX_CONCURRENT_EXTRACTIONS run at once: the others wait their turn on the event loop, without holding a thread.
# One limiter per event loop (anyio primitives belong to the loop that created them; tests start several loops).
_limiters: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, anyio.CapacityLimiter]" = weakref.WeakKeyDictionary()


def _extraction_limiter() -> anyio.CapacityLimiter:
    loop = asyncio.get_running_loop()
    lim = _limiters.get(loop)
    if lim is None:
        lim = _limiters[loop] = anyio.CapacityLimiter(max(1, MAX_CONCURRENT_EXTRACTIONS))
    return lim


async def _run_off_loop(data: bytes, filename: str, doc_type: str) -> dict:
    return await anyio.to_thread.run_sync(_run, data, filename, doc_type, limiter=_extraction_limiter())


@app.get("/health")
def health():
    av = _service.available()
    return {"status": "ok", "model_present": any(av.values()), "models": av, "model_loaded": _service.invoice_loaded}


@app.get("/model")
def model_info():
    """Invoice model (classes, columns, meta) at the top level as before, and the CSV columns of every type under `types`."""
    av = _service.available()
    out: dict = {"models": av, "types": {}}
    if av["invoice"]:
        ex = _run_invoice_model()
        out.update({"classes": ex.classes, "columns": ex.columns, "meta": ex.meta})
        out["types"]["invoice"] = {"columns": ex.columns, "csv": CSV_NAMES["invoice"]}
    for t in ("receipt", "cheque", "contract"):
        if av[t]:
            out["types"][t] = {"columns": _service.columns(t), "csv": CSV_NAMES[t]}
    if not any(av.values()):
        raise HTTPException(503, "No model is installed yet.")
    return out


def _run_invoice_model():
    try:
        return _service.invoice()
    except ModelNotFound as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/extract")
async def extract(file: UploadFile = File(...), format: str = Query("json", pattern="^(json|csv)$"), doc_type: str = DOC_TYPE,
                  user=Depends(accounts.user_or_none)):
    """One image or PDF -> JSON (fields + row + doc_type) or a one-line CSV that only has the columns of its own type."""
    data = await read_upload(file)
    t0 = time.perf_counter()
    try:
        result = await _run_off_loop(data, file.filename or "document", doc_type)
    except DocumentTooLarge as exc:                                          # too many pages / pixels: refused before rendering
        raise HTTPException(413, f"{file.filename or 'document'}: {exc}")
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    await run_in_threadpool(accounts.save_history, user, result, int((time.perf_counter() - t0) * 1000), data)       # database write: off the loop too
    if format == "csv":
        return Response(_service.to_csv(result["doc_type"], [result]), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{CSV_NAMES[result["doc_type"]]}"'})
    return result


@app.post("/extract/batch")
async def extract_batch(files: list[UploadFile] = File(...), format: str = Query("csv", pattern="^(json|csv)$"), doc_type: str = DOC_TYPE,
                        user=Depends(accounts.current_user)):
    """Many files -> ONE CSV PER DOCUMENT TYPE (never mixed).
    format=csv : only one type in the batch -> invoices.csv or receipts.csv;  several types -> extractions.zip with one csv per type.
    format=json: {"results": [...], "errors": [...], "csv_files": {"invoices.csv": n_rows, ...}}.
    Needs a signed-in user (401). More than MAX_BATCH_FILES files -> 413 before anything is read. A file over a size limit
    is reported in `errors`."""
    if len(files) > MAX_BATCH_FILES:
        raise HTTPException(413, f"{len(files)} files in one batch; the limit is {MAX_BATCH_FILES} (MAX_BATCH_FILES). Send them in smaller batches.")
    results, errors = [], []
    for f in files:
        try:
            results.append(await _run_off_loop(await read_upload(f), f.filename or "document", doc_type))
        except (ValueError, HTTPException) as exc:
            errors.append({"file": f.filename, "error": getattr(exc, "detail", str(exc))})
    counts: dict[str, int] = {}
    for r in results:
        counts[CSV_NAMES[r["doc_type"]]] = counts.get(CSV_NAMES[r["doc_type"]], 0) + 1
    if format == "json":
        return {"results": results, "errors": errors, "csv_files": counts}
    csvs = _service.csv_files(results) if results else {}
    headers = {"X-Errors": str(len(errors)), "X-Doc-Types": ",".join(sorted({r["doc_type"] for r in results}))}
    if len(csvs) == 1:
        name, content = next(iter(csvs.items()))
        return Response(content, media_type="text/csv; charset=utf-8", headers={**headers, "Content-Disposition": f'attachment; filename="{name}"'})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in csvs.items():
            z.writestr(name, content)
    return Response(buf.getvalue(), media_type="application/zip", headers={**headers, "Content-Disposition": 'attachment; filename="extractions.zip"'})


# ---- web interface (folder `src/` at the project root): http://localhost:8000/app/ ----
_FRONTEND = Path(__file__).resolve().parents[2] / "src"
if _FRONTEND.is_dir():
    app.mount("/app", _NoCacheStatic(directory=_FRONTEND, html=True), name="frontend")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/app/")
else:                                                                   # no HTML page (the Streamlit front end is used): the root address shows the API documentation
    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/docs")
