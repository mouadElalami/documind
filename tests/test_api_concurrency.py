"""The API stays responsive while documents are being read, caps simultaneous extractions, and reports a busy database as 503.
    pytest -q tests/test_api_concurrency.py
"""
import threading
import time

import psycopg2.pool
import pytest
from fastapi.testclient import TestClient

from documind.api import accounts, main

PNG = b"\x89PNG\r\n\x1a\nfake"          # never decoded: the service is stubbed


def result(filename):
    return {"file": filename, "fields": [], "items": [], "row": {"file": filename}, "columns": ["file"], "doc_type": "invoice", "warnings": []}


def post_in_thread(client, name, out):
    def go():
        out[name] = client.post("/extract", files={"file": (name, PNG, "image/png")}, params={"doc_type": "invoice"})
    t = threading.Thread(target=go, daemon=True)
    t.start()
    return t


def test_health_answers_while_an_extraction_is_running(monkeypatch):
    started, release = threading.Event(), threading.Event()

    def slow_extract(data, filename, doc_type="auto"):
        started.set()
        release.wait(30)                                      # stands in for 6-32 s of OCR
        return result(filename)

    monkeypatch.setattr(main._service, "extract", slow_extract)
    with TestClient(main.app) as client:                      # one event loop shared by every request below
        out = {}
        t = post_in_thread(client, "slow.png", out)
        try:
            assert started.wait(10), "the extraction never started"
            health = {}
            h = threading.Thread(target=lambda: health.update(r=client.get("/health")), daemon=True)
            h.start()
            h.join(5)                                         # with a blocked event loop this would hang until release
            assert "r" in health, "/health did not answer while an extraction was running"
            assert health["r"].status_code == 200
            assert not release.is_set() and t.is_alive()     # ... and the extraction was indeed still in progress
        finally:
            release.set()
            t.join(10)                                        # also on failure: never close the client with requests in flight
    assert out["slow.png"].status_code == 200 and out["slow.png"].json()["file"] == "slow.png"


def test_at_most_max_concurrent_extractions_run_at_once(monkeypatch):
    monkeypatch.setattr(main, "MAX_CONCURRENT_EXTRACTIONS", 2)
    lock, release = threading.Lock(), threading.Event()
    state = {"active": 0, "peak": 0, "started": 0}

    def counting_extract(data, filename, doc_type="auto"):
        with lock:
            state["active"] += 1
            state["started"] += 1
            state["peak"] = max(state["peak"], state["active"])
        release.wait(30)
        with lock:
            state["active"] -= 1
        return result(filename)

    monkeypatch.setattr(main._service, "extract", counting_extract)
    with TestClient(main.app) as client:
        out = {}
        threads = [post_in_thread(client, f"doc{k}.png", out) for k in range(5)]
        try:
            deadline = time.monotonic() + 10
            while state["started"] < 2 and time.monotonic() < deadline:
                time.sleep(0.02)
            time.sleep(0.5)                                   # give the 3 others every chance to (wrongly) start
            assert state["started"] == 2 and state["active"] == 2
        finally:
            release.set()
            for t in threads:
                t.join(15)
    assert state["peak"] == 2 and state["started"] == 5        # the others waited their turn, then ran
    assert all(out[f"doc{k}.png"].status_code == 200 for k in range(5))


class _ExhaustedPool:
    maxconn = 10

    def getconn(self):
        raise psycopg2.pool.PoolError("connection pool exhausted")

    def putconn(self, conn, close=False):
        raise AssertionError("nothing was borrowed")


def test_exhausted_connection_pool_is_a_503_not_a_500(monkeypatch):
    monkeypatch.setenv("DOCUMIND_DB", "postgres")
    monkeypatch.setenv("PG_POOL_WAIT", "0.2")
    monkeypatch.setattr(accounts, "_pg_pool", lambda: _ExhaustedPool())
    with TestClient(main.app) as client:
        t0 = time.monotonic()
        r = client.post("/auth/login", json={"email": "a@example.com", "password": "whatever1"})
    assert r.status_code == 503 and "busy" in r.json()["detail"]
    assert time.monotonic() - t0 >= 0.2                        # it waited for a connection before giving up


class _FakeCursor:
    description = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, args):
        pass


class _FakeConn:
    closed = 0

    def cursor(self, **kw):
        return _FakeCursor()

    def commit(self):
        pass

    def rollback(self):
        pass


def test_a_connection_freed_while_waiting_is_used(monkeypatch):
    class BusyThenFree(_ExhaustedPool):
        tries = 0

        def getconn(self):
            self.tries += 1
            if self.tries < 3:
                raise psycopg2.pool.PoolError("connection pool exhausted")
            return _FakeConn()

        def putconn(self, conn, close=False):
            pass

    pool = BusyThenFree()
    monkeypatch.setenv("DOCUMIND_DB", "postgres")
    monkeypatch.setenv("PG_POOL_WAIT", "5")
    monkeypatch.setattr(accounts, "_pg_pool", lambda: pool)
    assert accounts.q("DELETE FROM sessions WHERE token=%s", ("x",)) == ([], None)
    assert pool.tries == 3
