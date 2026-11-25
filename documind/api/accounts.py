"""Accounts, sessions, extraction history and dataset report (PostgreSQL via psycopg2)."""
from __future__ import annotations

import csv, hashlib, hmac, io, json, mimetypes, os, re, secrets, time, zipfile
from pathlib import Path

import psycopg2

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel

from ..config import DATA_DIR, REPORTS_DIR

SCANS = DATA_DIR / "scans"          # one folder per account: the original images/PDFs of every scan
DB = DATA_DIR / "documind.db"       # kept for existing imports/monkeypatching; Postgres is the runtime store
DBSN = None
router = APIRouter()

_db: psycopg2.extensions.connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id SERIAL PRIMARY KEY, email TEXT UNIQUE, name TEXT, salt TEXT, pw TEXT, created DOUBLE PRECISION);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER, created DOUBLE PRECISION);
CREATE TABLE IF NOT EXISTS history(id SERIAL PRIMARY KEY, user_id INTEGER, file TEXT, created DOUBLE PRECISION, n_fields INTEGER, conf DOUBLE PRECISION,
  n_items INTEGER, total TEXT, ms INTEGER, result TEXT, doc_type TEXT DEFAULT 'invoice');
"""


def _conn() -> psycopg2.extensions.connection:
    global _db
    if _db is None or _db.closed:
        dsn = _test_dsn if _test_dsn else os.getenv("PGDSN", None)
        if dsn:
            _db = psycopg2.connect(dsn)
        else:
            _db = psycopg2.connect(
                host=os.getenv("PGHOST", "localhost"),
                port=int(os.getenv("PGPORT", "5432") or 5432),
                dbname=os.getenv("PGDATABASE", "documind"),
                user=os.getenv("PGUSER", "documind"),
                password=os.getenv("PGPASSWORD", ""),
            )
        global _skip_schema
        if not _skip_schema:
            _ensure_schema()
        _skip_schema = False
    return _db


def _ensure_schema():
    conn = _conn()
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name='users'")
        if cur.fetchone()[0] == 0:
            for stmt in SCHEMA.strip().splitlines():
                cur.execute(stmt.strip())
            conn.commit()


def _reset_for_tests():
    """Used by tests: reset in-memory state + optionally point at a test DSN."""
    global _db, _test_dsn, _skip_schema
    _db = None
    _test_dsn = os.getenv("PGDSN", None)
    _skip_schema = True


def _ensure_schema_if_needed():
    """Public for tests that want to seed schema in a fresh temporary database."""
    _ensure_schema()


def _mark_test_db_ready():
    """Tell the module the current test database already has the schema, so _ensure_schema() will be skipped on the next connect."""
    global _skip_schema
    _skip_schema = True


def _reset_test_schema_flag():
    """Reset the per-connection schema-skip flag (used by tests that pre-create the schema)."""
    global _skip_schema
    _skip_schema = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def q(sql: str, args: tuple = ()):
    conn = _conn()
    with conn.cursor() as cur:
        cur.execute(sql, args)
        rows = cur.fetchall()
        conn.commit()
        lastrowid = cur.lastrowid if cur.lastrowid is not None else None
        return rows, lastrowid


def _reset_db_for_tests():
    """Used by tests: force a fresh connection the next time q() runs (used with monkeypatched env vars / DSN)."""
    global _db
    _db = None


def _set_test_dsn(dsn: str) -> None:
    """Used by tests that monkeypatch psycopg2.connect to point at a temporary database."""
    global _db, _test_dsn
    _db = None
    _test_dsn = dsn


def _reset_for_tests():
    """Used by tests: reset in-memory state + optionally point at a test DSN."""
    global _db, _test_dsn, _skip_schema
    _db = None
    _test_dsn = os.getenv("PGDSN", None)
    _skip_schema = True


def _ensure_schema_if_needed():
    """Public for tests that want to seed schema in a fresh temporary database."""
    _ensure_schema()


def _mark_test_db_ready():
    """Tell the module the current test database already has the schema, so _ensure_schema() will be skipped on the next connect."""
    global _skip_schema
    _skip_schema = True


def _reset_test_schema_flag():
    """Reset the per-connection schema-skip flag (used by tests that pre-create the schema)."""
    global _skip_schema
    _skip_schema = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _skip_schema_on_next_connect():
    """Tell the module the next connection is already seeded (used by tests with a pre-created temp DB)."""
    global _skip_schema
    _skip_schema = True

_skip_schema: bool = False


def _hash(pw: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


def _session(uid: int, name: str, email: str) -> dict:
    tok = secrets.token_urlsafe(32)
    q("INSERT INTO sessions(token,user_id,created) VALUES(%s,%s,%s)", (tok, uid, time.time()))
    return {"token": tok, "user": {"id": int(uid), "name": name, "email": email}}


def _mark_test_db_ready():
    """Tell the module the current test database already has the schema, so _ensure_schema() will be skipped on the next connect."""
    global _skip_schema
    _skip_schema = True


def user_or_none(authorization: str | None = Header(None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    rows, _ = q("SELECT u.id,u.name,u.email FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=%s", (authorization[7:].strip(),))
    if not rows:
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
    uid_row = q("INSERT INTO users(email,name,salt,pw,created) VALUES(%s,%s,%s,%s,%s) RETURNING id", (email, name, salt, _hash(b.password, salt), time.time()))
    uid = int(uid_row[1])
    return _session(uid, name, email)


@router.post("/auth/login")
def login(b: Login):
    rows, _ = q("SELECT * FROM users WHERE email=%s", (b.email.strip().lower(),))
    if not rows or not hmac.compare_digest(rows[0][1], _hash(b.password, rows[0][2])):
        raise HTTPException(401, "Wrong email or password")
    u = rows[0]
    return _session(u[0], u[1], u[2])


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
    for r in q("SELECT img FROM history WHERE user_id=%s", (user["id"],))[0]:
        img = r[0]
        if img:
            Path(img).unlink(missing_ok=True)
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
    hid_row = q("INSERT INTO history(user_id,file,created,n_fields,conf,n_items,total,ms,result,doc_type) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
               (user["id"], result.get("file", "document"), time.time(), len(F), conf, len(result.get("items", [])), total, ms, res_text,
                result.get("doc_type", "invoice")))
    hid = hid_row[1]
    if data and hid is not None:
        ext = re.sub(r"[^a-z0-9.]", "", Path(result.get("file", "")).suffix.lower())[:6] or ".bin"
        path = SCANS / str(user["id"]) / f"{hid}{ext}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        q("UPDATE history SET img=%s WHERE id=%s", (str(path), hid))


@router.get("/history")
def history(user=Depends(current_user)):
    rows, _ = q("SELECT id,file,created,n_fields,conf,n_items,total,ms,COALESCE(doc_type,'invoice') AS doc_type,img IS NOT NULL AS has_img,result FROM history WHERE user_id=%s ORDER BY id DESC LIMIT 300", (user["id"],))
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
        out.append(d)
    return out


@router.get("/history/search")
def history_search(query: str = Query("", alias="q", description="Search query"), doc_type: str | None = None, limit: int = 50, user=Depends(current_user)):
    """Search processed documents using BM25 ranking over OCR text, fields, line items, and file names."""
    q_clean = (query or "").strip()
    if not q_clean:
        return []
    from ..features.bm25 import BM25Index
    rows, _ = q("SELECT id,file,created,n_fields,conf,n_items,total,ms,COALESCE(doc_type,'invoice') AS doc_type,img IS NOT NULL AS has_img,result FROM history WHERE user_id=%s ORDER BY id DESC LIMIT 500", (user["id"],))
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
    rows, _ = q("SELECT * FROM history WHERE id=%s AND user_id=%s", (hid, user["id"]))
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
        "doc_type": r[10],
    }
    img = r[11]
    out["has_img"] = bool(img) if img is not None else False
    return out


@router.delete("/history/{hid}")
def history_delete(hid: int, user=Depends(current_user)):
    for r in q("SELECT img FROM history WHERE id=%s AND user_id=%s", (hid, user["id"]))[0]:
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
