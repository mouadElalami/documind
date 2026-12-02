"""Tests never download a pretrained OCR model (~1.3 GB) and never depend on one being installed."""
import pytest


@pytest.fixture(autouse=True)
def _no_pretrained_ocr_download(monkeypatch):
    monkeypatch.setenv("DOCUMIND_PRETRAINED_OCR", "off")


@pytest.fixture(autouse=True)
def _sqlite_accounts(monkeypatch):
    """Account tests run on a throw-away SQLite file (they point accounts.DB at tmp_path); the Postgres path has its own test."""
    monkeypatch.setenv("DOCUMIND_DB", "sqlite")


@pytest.fixture(autouse=True)
def _fresh_limiter(monkeypatch):
    """Every test starts with an empty, relaxed limiter, so the many requests the suite makes from one test client never
    hit the sign-in / extraction limits. The limit tests install their own Limiter (with a fake clock)."""
    from documind.api import ratelimit
    monkeypatch.setattr(ratelimit, "limiter", ratelimit.Limiter(login_max_failures=1000, login_max_failures_per_ip=1000,
                                                                  extract_per_minute=0, max_queued=1000))


@pytest.fixture
def auth_headers(client):
    """A signed-in user on the module's `client` (for /extract/batch, which needs an account)."""
    r = client.post("/auth/register", json={"name": "Batch User", "email": "batch@example.com", "password": "batch-pass-1"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}
