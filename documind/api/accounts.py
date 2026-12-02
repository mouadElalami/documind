"""Accounts, sessions, extraction history and dataset report.

Storage: PostgreSQL (default) or SQLite, chosen explicitly with DOCUMIND_DB=postgres|sqlite. There is no silent fallback: when
Postgres is selected and cannot be reached, the request fails with a clear error instead of quietly writing to another database.
Postgres settings: PGDSN, or PGHOST / PGPORT / PGDATABASE / PGUSER / PGPASSWORD (libpq also honours PGOPTIONS etc.).
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import secrets
import shutil
import sqlite3
import threading
import time
import zipfile
from pathlib import Path

import psycopg2
import psycopg2.extras
import psycopg2.pool
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from ..config import DATA_DIR, REPORTS_DIR, SESSION_TTL_DAYS
from . import ratelimit

SCANS = DATA_DIR / "scans"          # one folder per account: the original images/PDFs of every scan
DB = DATA_DIR / "documind.db"       # SQLite file, used when DOCUMIND_DB=sqlite (tests point it at a temporary folder)
router = APIRouter()

_TABLES = """
CREATE TABLE IF NOT EXISTS users(id {pk}, email TEXT UNIQUE, name TEXT, salt TEXT, pw TEXT, created {real});
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER, created {real});
CREATE TABLE IF NOT EXISTS history(id {pk}, user_id INTEGER, file TEXT, created {real}, n_fields INTEGER, conf {real},
  n_items INTEGER, total TEXT, ms INTEGER, result TEXT, img TEXT DEFAULT '', doc_type TEXT DEFAULT 'invoice');
CREATE INDEX IF NOT EXISTS sessions_user_id ON sessions(user_id);
CREATE INDEX IF NOT EXISTS history_user_id ON history(user_id);
"""
SCHEMA = _TABLES.format(pk="SERIAL PRIMARY KEY", real="DOUBLE PRECISION")
SQLITE_SCHEMA = _TABLES.format(pk="INTEGER PRIMARY KEY AUTOINCREMENT", real="REAL")

_lock = threading.Lock()
_pool: psycopg2.pool.ThreadedConnectionPool | None = None
_sqlite_ready: set[str] = set()


class DatabaseUnavailable(RuntimeError):
    pass


def backend() -> str:
    b = os.getenv("DOCUMIND_DB", "postgres").strip().lower()
    if b not in ("postgres", "sqlite"):
        raise DatabaseUnavailable(f"DOCUMIND_DB={b!r}: use 'postgres' or 'sqlite'")
    return b


def _statements(schema: str) -> list[str]:
    """One SQL statement per ';' (a statement may span several lines)."""
    return [s.strip() for s in schema.split(";") if s.strip()]


def _pg_pool() -> psycopg2.pool.ThreadedConnectionPool:
    """One pool per process; each request borrows its own connection (psycopg2 connections must not be shared between threads)."""
    global _pool
    with _lock:
        if _pool is None:
            dsn = os.getenv("PGDSN")
            params = {} if dsn else {"host": os.getenv("PGHOST", "localhost"), "port": int(os.getenv("PGPORT", "5432") or 5432),
                                     "dbname": os.getenv("PGDATABASE", "documind"), "user": os.getenv("PGUSER", "postgres"),
                                     "password": os.getenv("PGPASSWORD", "")}
            try:
                pool = psycopg2.pool.ThreadedConnectionPool(1, int(os.getenv("PG_POOL_MAX", "10")), dsn=dsn, **params)
            except psycopg2.Error as exc:
                where = "PGDSN" if dsn else f"{params['host']}:{params['port']}/{params['dbname']} as {params['user']}"
                raise DatabaseUnavailable(f"Cannot connect to PostgreSQL ({where}): {exc}. "
                                          "Check the PG* settings in .env, or set DOCUMIND_DB=sqlite.") from exc
            conn = pool.getconn()
            try:
                with conn.cursor() as cur:
                    for stmt in _statements(SCHEMA):
                        cur.execute(stmt)
                conn.commit()
            except Exception:
                conn.rollback()
                pool.putconn(conn)
                pool.closeall()
                raise
            pool.putconn(conn)
            _pool = pool
        return _pool


def close_pool() -> None:
    """Close every pooled Postgres connection (shutdown, or tests that switch databases)."""
    global _pool
    with _lock:
        if _pool is not None:
            _pool.closeall()
            _pool = None


def _q_sqlite(sql: str, args: tuple):
    path = str(DB)
    fresh = path not in _sqlite_ready or not Path(path).exists()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)                     # one short-lived connection per query: safe from any thread
    conn.row_factory = sqlite3.Row
    try:
        if fresh:
            conn.executescript(SQLITE_SCHEMA)
            _sqlite_ready.add(path)
        cur = conn.execute(sql.replace("%s", "?"), args)
        rows = cur.fetchall() if cur.description is not None else []
        conn.commit()
        lastrowid = rows[0][0] if (rows and "RETURNING" in sql.upper()) else (cur.lastrowid if "INSERT" in sql.upper() else None)
        return rows, lastrowid
    finally:
        conn.close()


def _getconn(pool: psycopg2.pool.ThreadedConnectionPool):
    """A pooled connection. ThreadedConnectionPool raises PoolError at once when all PG_POOL_MAX are in use: wait up to
    PG_POOL_WAIT seconds for one to come back, then report the database as busy (HTTP 503) instead of failing with a 500."""
    deadline = time.monotonic() + float(os.getenv("PG_POOL_WAIT", "5"))
    while True:
        try:
            return pool.getconn()
        except psycopg2.pool.PoolError as exc:
            if time.monotonic() >= deadline:
                raise DatabaseUnavailable(f"The database is busy (all {pool.maxconn} connections in use); try again shortly.") from exc
            time.sleep(0.05)


def _q_pg(sql: str, args: tuple):
    pool = _pg_pool()
    conn = _getconn(pool)
    broken = False
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
            cur.execute(sql, args)
            rows = cur.fetchall() if cur.description is not None else []
        conn.commit()
        lastrowid = rows[0][0] if (rows and "RETURNING" in sql.upper()) else None
        return rows, lastrowid
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        broken = True                                 # dropped connection: throw it away, the pool opens a fresh one next time
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn, close=broken or bool(conn.closed))


def q(sql: str, args: tuple = ()):
    """Run one statement (with %s placeholders) and commit. Returns (rows, id of the inserted row or None)."""
    return _q_sqlite(sql, args) if backend() == "sqlite" else _q_pg(sql, args)


def _hash(pw: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


def _session(uid: int, name: str, email: str) -> dict:
    tok = secrets.token_urlsafe(32)
    q("INSERT INTO sessions(token,user_id,created) VALUES(%s,%s,%s)", (tok, uid, time.time()))
    return {"token": tok, "user": {"id": int(uid), "name": name, "email": email}}


def user_or_none(authorization: str | None = Header(None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization[7:].strip()
    rows, _ = q("SELECT u.id,u.name,u.email,s.created FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=%s", (token,))
    if not rows:
        return None
    if SESSION_TTL_DAYS > 0 and (rows[0][3] or 0) < time.time() - SESSION_TTL_DAYS * 86400:
        q("DELETE FROM sessions WHERE token=%s", (token,))          # expired: sign in again
        return None
    r = rows[0]
    return {"id": int(r[0]), "name": r[1], "email": r[2]}


def current_user(user=Depends(user_or_none)):
    if not user:
        raise HTTPException(401, "Please sign in")
    return user


class Register(BaseModel):
    name: str
    email: str
    password: str


class Login(BaseModel):
    email: str
    password: str


@router.post("/auth/register")
def register(b: Register):
    email, name = b.email.strip().lower(), b.name.strip()
    if "@" not in email or len(name) < 2 or len(b.password) < 8:
        raise HTTPException(422, "Enter a name, a valid email and a password of at least 8 characters")
    salt = secrets.token_hex(16)
    try:
        uid_row = q("INSERT INTO users(email,name,salt,pw,created) VALUES(%s,%s,%s,%s,%s) RETURNING id", (email, name, salt, _hash(b.password, salt), time.time()))
    except Exception as exc:
        err_msg = str(exc).lower()
        if "unique" in err_msg or "duplicate" in err_msg or "integrity" in err_msg:
            raise HTTPException(409, "An account with this email already exists")
        raise
    uid = int(uid_row[0][0][0] if uid_row[0] else uid_row[1])
    return _session(uid, name, email)


_DUMMY_SALT = secrets.token_hex(16)
_DUMMY_HASH = _hash("not a password", _DUMMY_SALT)


def sign_in(email: str, password: str, ip: str | None) -> dict:
    """Sign-in for the API and the Streamlit page alike. Throttled (ratelimit.limiter): a locked-out email or address gets 429
    with Retry-After, even with the right password. An unknown email and a wrong password get the same answer, in the same
    time (a password hash is computed either way)."""
    email = email.strip().lower()
    try:
        ratelimit.limiter.check_login(email, ip)
    except ratelimit.Limited as exc:
        raise HTTPException(429, str(exc), headers={"Retry-After": str(exc.retry_after)})
    rows, _ = q("SELECT id,email,name,salt,pw FROM users WHERE email=%s", (email,))
    salt, stored = (rows[0][3], rows[0][4]) if rows else (_DUMMY_SALT, _DUMMY_HASH)
    if not hmac.compare_digest(stored, _hash(password, salt)) or not rows:
        ratelimit.limiter.login_failed(email, ip)
        raise HTTPException(401, "Wrong email or password")
    ratelimit.limiter.login_succeeded(email)
    u = rows[0]
    return _session(u[0], u[2], u[1])


@router.post("/auth/login")
def login(b: Login, request: Request):
    return sign_in(b.email, b.password, ratelimit.client_ip(request))


@router.get("/auth/me")
def me(user=Depends(current_user)):
    rows, _ = q("SELECT created FROM users WHERE id=%s", (user["id"],))
    created = rows[0][0] if rows else None
    return {**user, "created": float(created) if created is not None else None}


class Rename(BaseModel):
    name: str


class Password(BaseModel):
    current: str
    new: str


class Delete(BaseModel):
    password: str


def _check_password(uid: int, password: str) -> None:
    rows, _ = q("SELECT salt,pw FROM users WHERE id=%s", (uid,))
    if not rows or not hmac.compare_digest(rows[0][1], _hash(password, rows[0][0])):
        raise HTTPException(401, "Wrong password")


@router.patch("/auth/me")
def rename(b: Rename, user=Depends(current_user)):
    name = b.name.strip()
    if len(name) < 2:
        raise HTTPException(422, "Enter a name of at least 2 characters")
    q("UPDATE users SET name=%s WHERE id=%s", (name, user["id"]))
    return me({**user, "name": name})


@router.post("/auth/password")
def change_password(b: Password, authorization: str | None = Header(None), user=Depends(current_user)):
    """Needs the current password. Every OTHER session of the account is closed (a stolen token stops working); the one making the request stays open."""
    _check_password(user["id"], b.current)
    if len(b.new) < 8:
        raise HTTPException(422, "The new password must have at least 8 characters")
    salt = secrets.token_hex(16)
    q("UPDATE users SET salt=%s, pw=%s WHERE id=%s", (salt, _hash(b.new, salt), user["id"]))
    q("DELETE FROM sessions WHERE user_id=%s AND token<>%s", (user["id"], (authorization or "")[7:].strip()))
    return {"ok": True}


@router.post("/auth/delete")
def delete_account(b: Delete, user=Depends(current_user)):
    """Deletes the account, its sessions, its history and the stored scans. Needs the password."""
    _check_password(user["id"], b.password)
    rows, _ = q("SELECT img FROM history WHERE user_id=%s", (user["id"],))
    for r in rows:
        img = r[0]
        if img:
            Path(img).unlink(missing_ok=True)
    user_scan_dir = SCANS / str(user["id"])
    if user_scan_dir.exists():
        shutil.rmtree(user_scan_dir, ignore_errors=True)
    for t in ("history", "sessions"):
        q(f"DELETE FROM {t} WHERE user_id=%s", (user["id"],))
    q("DELETE FROM users WHERE id=%s", (user["id"],))
    return {"ok": True}


@router.post("/auth/logout")
def logout(authorization: str | None = Header(None), user=Depends(current_user)):
    q("DELETE FROM sessions WHERE token=%s", (authorization[7:].strip(),))
    return {"ok": True}


def save_history(user: dict | None, result: dict, ms: int, data: bytes | None = None) -> None:
    """Called by /extract: stores the result AND the original scan for the signed-in user (nothing for anonymous calls)."""
    if not user:
        return
    F = result.get("fields", [])
    total = next((f["text"] for f in F if f["label"] in ("TOTAL", "AMOUNT")), "")           # invoices / receipts: TOTAL, cheques: AMOUNT
    conf = sum(f.get("confidence", 0) for f in F) / len(F) if F else 0.0
    res_text = json.dumps(result)
    hid_row = q("INSERT INTO history(user_id,file,created,n_fields,conf,n_items,total,ms,result,img,doc_type) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
               (user["id"], result.get("file", "document"), time.time(), len(F), conf, len(result.get("items", [])), total, ms, res_text, "",
                result.get("doc_type", "invoice")))
    hid = hid_row[0][0][0] if hid_row[0] else hid_row[1]
    if data and hid is not None:
        ext = re.sub(r"[^a-z0-9.]", "", Path(result.get("file", "")).suffix.lower())[:6] or ".bin"
        path = SCANS / str(user["id"]) / f"{hid}{ext}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        q("UPDATE history SET img=%s WHERE id=%s", (str(path), hid))


@router.get("/history")
def history(user=Depends(current_user)):
    rows, _ = q("SELECT id,file,created,n_fields,conf,n_items,total,ms,COALESCE(doc_type,'invoice') AS doc_type,img IS NOT NULL AND img <> '' AS has_img,result FROM history WHERE user_id=%s ORDER BY id DESC LIMIT 300", (user["id"],))
    out = []
    for r in rows:
        d = {
            "id": int(r[0]),
            "file": r[1],
            "created": float(r[2]),
            "n_fields": int(r[3]),
            "conf": float(r[4]),
            "n_items": int(r[5]),
            "total": r[6],
            "ms": int(r[7]) if r[7] is not None else None,
            "doc_type": r[8],
            "has_img": bool(r[9]),
            "result": r[10],
        }
        try:
            d["n_warnings"] = len(json.loads(d["result"]).get("warnings", []))
        except (ValueError, TypeError):
            d["n_warnings"] = 0
        d.pop("result", None)
        out.append(d)
    return out


@router.get("/history/search")
def history_search(query: str = Query("", alias="q", description="Search query"), doc_type: str | None = None, limit: int = 50, user=Depends(current_user)):
    """Search processed documents using BM25 ranking over OCR text, fields, line items, and file names."""
    q_clean = (query or "").strip()
    if not q_clean:
        return []
    from ..features.bm25 import BM25Index
    rows, _ = q("SELECT id,file,created,n_fields,conf,n_items,total,ms,COALESCE(doc_type,'invoice') AS doc_type,img IS NOT NULL AND img <> '' AS has_img,result FROM history WHERE user_id=%s ORDER BY id DESC LIMIT 500", (user["id"],))
    raw_records = [
        {
            "id": int(r[0]),
            "file": r[1],
            "created": float(r[2]),
            "n_fields": int(r[3]),
            "conf": float(r[4]),
            "n_items": int(r[5]),
            "total": r[6],
            "ms": int(r[7]) if r[7] is not None else None,
            "doc_type": r[8],
            "has_img": bool(r[9]),
            "result": r[10],
        }
        for r in rows
    ]
    if doc_type:
        raw_records = [r for r in raw_records if r.get("doc_type") == doc_type]
    idx = BM25Index.from_records(raw_records)
    results = idx.search(q_clean, top_k=limit)
    out = []
    for r in results:
        d = dict(r)
        try:
            res_data = d.pop("result", "{}")
            if isinstance(res_data, str):
                res_data = json.loads(res_data)
            d["n_warnings"] = len(res_data.get("warnings", []))
        except (ValueError, TypeError):
            d["n_warnings"] = 0
        out.append(d)
    return out


@router.get("/history/{hid}")
def history_item(hid: int, user=Depends(current_user)):
    rows, _ = q("SELECT id,user_id,file,created,n_fields,conf,n_items,total,ms,result,doc_type,img FROM history WHERE id=%s AND user_id=%s", (hid, user["id"]))
    if not rows:
        raise HTTPException(404, "Not found")
    r = rows[0]
    out = {
        "id": int(r[0]),
        "user_id": int(r[1]),
        "file": r[2],
        "created": float(r[3]),
        "n_fields": int(r[4]),
        "conf": float(r[5]),
        "n_items": int(r[6]),
        "total": r[7],
        "ms": int(r[8]) if r[8] is not None else None,
        "result": json.loads(r[9]),
        "doc_type": r[10] or "invoice",
        "has_img": bool(r[11]),
    }
    return out


@router.delete("/history/{hid}")
def history_delete(hid: int, user=Depends(current_user)):
    rows, _ = q("SELECT img FROM history WHERE id=%s AND user_id=%s", (hid, user["id"]))
    for r in rows:
        img = r[0]
        if img:
            Path(img).unlink(missing_ok=True)
    q("DELETE FROM history WHERE id=%s AND user_id=%s", (hid, user["id"]))
    return {"ok": True}


@router.get("/stats")
def stats(user=Depends(current_user)):
    """Everything the profile and dashboard pages draw: totals, documents per day (30 days) and per day and type (90 days), confidence histogram, time and warnings by type,
    the checks that fail most, the fields read with the lowest confidence, a weekday x hour activity map and the latest documents."""
    rows, _ = q("SELECT id,file,created,conf,ms,COALESCE(doc_type,'invoice') AS doc_type,result FROM history WHERE user_id=%s ORDER BY id", (user["id"],))
    by_type: dict[str, int] = {}
    per_day: dict[str, int] = {}
    per_day_type: dict[str, dict[str, int]] = {}
    sec_sum: dict[str, float] = {}
    warn_by_type: dict[str, int] = {}
    codes: dict[str, int] = {}
    field_conf: dict[str, list[float]] = {}
    hist = [0] * 10
    heat = [[0] * 24 for _ in range(7)]
    warn = 0
    now = time.time()
    rows_as_dicts = []
    for r in rows:
        rec = {
            "id": int(r[0]),
            "file": r[1],
            "created": float(r[2]),
            "conf": float(r[3]),
            "ms": int(r[4]) if r[4] is not None else None,
            "doc_type": r[5],
            "result": r[6],
        }
        rows_as_dicts.append(rec)
        t = rec["doc_type"]
        by_type[t] = by_type.get(t, 0) + 1
        sec_sum[t] = sec_sum.get(t, 0.0) + (rec["ms"] or 0) / 1000
        hist[min(9, int((rec["conf"] or 0) * 10))] += 1
        lt = time.localtime(rec["created"])
        heat[lt.tm_wday][lt.tm_hour] += 1
        day = time.strftime("%Y-%m-%d", lt)
        if rec["created"] >= now - 30 * 86400:
            per_day[day] = per_day.get(day, 0) + 1
        if rec["created"] >= now - 90 * 86400:
            per_day_type.setdefault(day, {})[t] = per_day_type.get(day, {}).get(t, 0) + 1
        try:
            res = json.loads(rec["result"])
        except (ValueError, TypeError):
            continue
        if res.get("warnings"):
            warn += 1
            warn_by_type[t] = warn_by_type.get(t, 0) + 1
        for w in res.get("warnings", []):
            codes[w.get("code", "?")] = codes.get(w.get("code", "?"), 0) + 1
        for f in res.get("fields", []):
            if f.get("label") and f.get("confidence") is not None:
                field_conf.setdefault(f["label"], []).append(float(f["confidence"]))
    n = len(rows_as_dicts)
    weakest = sorted(({"label": k, "avg": round(sum(v) / len(v), 4), "n": len(v)} for k, v in field_conf.items() if len(v) >= 3), key=lambda d: d["avg"])[:8]
    recent = [{"id": r["id"], "file": r["file"], "doc_type": r["doc_type"], "created": r["created"], "conf": r["conf"] or 0.0} for r in reversed(rows_as_dicts[-6:])]
    return {"documents": n, "by_type": by_type, "avg_confidence": round(sum(r["conf"] or 0 for r in rows_as_dicts) / n, 4) if n else 0.0,
            "avg_seconds": round(sum(r["ms"] or 0 for r in rows_as_dicts) / n / 1000, 2) if n else 0.0, "with_warnings": warn, "per_day": per_day, "per_day_type": per_day_type,
            "confidence_hist": hist, "seconds_by_type": {t: round(sec_sum[t] / by_type[t], 2) for t in by_type}, "warnings_by_type": warn_by_type,
            "warning_codes": sorted(codes.items(), key=lambda kv: -kv[1])[:8], "weakest_fields": weakest, "heatmap": heat, "recent": recent,
            "first": rows_as_dicts[0]["created"] if n else None, "last": rows_as_dicts[-1]["created"] if n else None}


@router.get("/scans/{hid}/image")
def scan_image(hid: int, user=Depends(current_user)):
    rows, _ = q("SELECT img FROM history WHERE id=%s AND user_id=%s", (hid, user["id"]))
    if not rows or not rows[0][0] or not Path(rows[0][0]).exists():
        raise HTTPException(404, "No image stored for this scan")
    p = Path(rows[0][0])
    return Response(p.read_bytes(), media_type=mimetypes.guess_type(p.name)[0] or "application/octet-stream")


@router.get("/dataset/export")
def dataset_export(user=Depends(current_user)):
    """The signed-in user's scans as a dataset: images/ + dataset.jsonl (fields, items, doc_type) + ONE csv PER TYPE
    (dataset_invoices.csv, dataset_receipts.csv): the columns of different document types are never mixed in one file."""
    rows, _ = q("SELECT id,file,created,img,result,COALESCE(doc_type,'invoice') AS doc_type FROM history WHERE user_id=%s ORDER BY id", (user["id"],))
    buf, tables = io.BytesIO(), {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        lines = []
        for r in rows:
            res, name = json.loads(r[4]), None
            if r[3] and Path(r[3]).exists():
                name = f"images/{r[0]}_{re.sub(r'[^A-Za-z0-9._-]', '_', r[1])}"
                z.write(r[3], name)
            lines.append(json.dumps({"id": r[0], "doc_type": r[5], "file": r[1], "image": name, "created": float(r[2]),
                                     "fields": res.get("fields", []), "items": res.get("items", [])}, ensure_ascii=False))
            tables.setdefault(r[5], []).append({"id": r[0], "image": name or "", **res.get("row", {})})
        z.writestr("dataset.jsonl", "\n".join(lines))
        for doc_type, table in tables.items():
            keys = list(dict.fromkeys(k for t in table for k in t))
            out = io.StringIO()
            w = csv.DictWriter(out, keys, extrasaction="ignore")
            w.writeheader(); w.writerows(table)
            z.writestr(f"dataset_{doc_type}s.csv", "\ufeff" + out.getvalue())
    return Response(buf.getvalue(), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="documind_dataset.zip"'})


@router.get("/dataset")
def dataset():
    """Public: the invoice detector's training report (scores per field)."""
    p = REPORTS_DIR / "invoices_report.json"
    if not p.exists():
        raise HTTPException(404, "No training report yet: run python -m documind.training.train_invoices")
    r = json.loads(p.read_text(encoding="utf-8"))
    r.pop("details", None)
    return r
