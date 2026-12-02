"""The PostgreSQL path of documind.api.accounts, on a real server, in a throw-away schema.

Runs only when DOCUMIND_TEST_PGDSN is set, e.g.
    DOCUMIND_TEST_PGDSN="host=localhost dbname=documind user=postgres password=..." pytest tests/test_accounts_postgres.py
"""
import os
import secrets
import time

import pytest

psycopg2 = pytest.importorskip("psycopg2")
from fastapi.testclient import TestClient  # noqa: E402

from documind.api import accounts  # noqa: E402

DSN = os.getenv("DOCUMIND_TEST_PGDSN")
pytestmark = pytest.mark.skipif(not DSN, reason="set DOCUMIND_TEST_PGDSN to run the PostgreSQL tests")


@pytest.fixture
def client(monkeypatch, tmp_path):
    schema = "documind_test_" + secrets.token_hex(4)
    admin = psycopg2.connect(DSN)
    admin.autocommit = True
    admin.cursor().execute(f"CREATE SCHEMA {schema}")
    monkeypatch.setenv("DOCUMIND_DB", "postgres")
    monkeypatch.setenv("PGDSN", DSN)
    monkeypatch.setenv("PGOPTIONS", f"-c search_path={schema}")       # every pooled connection works inside the empty schema
    monkeypatch.setattr(accounts, "SCANS", tmp_path / "scans")
    accounts.close_pool()
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(accounts.router)
    try:
        yield TestClient(app)
    finally:
        accounts.close_pool()
        admin.cursor().execute(f"DROP SCHEMA {schema} CASCADE")
        admin.close()


def test_fresh_database_gets_the_schema_and_accounts_work(client):
    r = client.post("/auth/register", json={"name": "Ada", "email": "ada@example.com", "password": "correct horse"})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/auth/me", headers=h).json()["email"] == "ada@example.com"
    assert client.post("/auth/register", json={"name": "Ada", "email": "ada@example.com", "password": "correct horse"}).status_code == 409
    accounts.save_history({"id": r.json()["user"]["id"]}, {"file": "a.png", "fields": [{"label": "TOTAL", "text": "12", "confidence": 0.9}]}, 5, b"x")
    hist = client.get("/history", headers=h).json()
    assert len(hist) == 1 and hist[0]["total"] == "12" and hist[0]["has_img"]
    assert client.post("/auth/login", json={"email": "ada@example.com", "password": "wrong pass"}).status_code == 401


def test_expired_session_is_refused(client):
    tok = client.post("/auth/register", json={"name": "Bob", "email": "bob@example.com", "password": "12345678"}).json()["token"]
    accounts.q("UPDATE sessions SET created=%s WHERE token=%s", (time.time() - 400 * 86400, tok))
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    assert accounts.q("SELECT COUNT(*) FROM sessions WHERE token=%s", (tok,))[0][0][0] == 0


def test_unreachable_server_is_an_error_not_a_silent_sqlite_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCUMIND_DB", "postgres")
    monkeypatch.setenv("PGDSN", "host=127.0.0.1 port=1 dbname=x user=x connect_timeout=2")
    monkeypatch.setattr(accounts, "DB", tmp_path / "documind.db")
    accounts.close_pool()
    with pytest.raises(accounts.DatabaseUnavailable):
        accounts.q("SELECT 1")
    assert not (tmp_path / "documind.db").exists()
    accounts.close_pool()
