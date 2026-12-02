"""Limits against hammering: sign-in throttling, extraction requests per address, the extraction queue, batch needs an account.
Time is a fake clock: nothing waits for real.
    pytest -q tests/test_rate_limits.py
"""
import threading
import time

import pytest
from fastapi.testclient import TestClient

from documind.api import accounts, main, ratelimit
from documind.ui.backend import ApiBackend, BackendError, LocalBackend

PNG = b"\x89PNG\r\n\x1a\nfake"                                   # never decoded: the service is stubbed


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


@pytest.fixture
def clock():
    return Clock()


def use(monkeypatch, clock, **limits):
    lim = ratelimit.Limiter(clock=clock, **{"login_max_failures": 1000, "login_max_failures_per_ip": 1000, "extract_per_minute": 0,
                                            "max_queued": 1000, **limits})
    monkeypatch.setattr(ratelimit, "limiter", lim)
    return lim


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, "DATA_DIR", tmp_path)
    monkeypatch.setattr(accounts, "DB", tmp_path / "documind.db")
    monkeypatch.setattr(accounts, "SCANS", tmp_path / "scans")
    return TestClient(main.app)


@pytest.fixture
def stub_extract(monkeypatch):
    calls = []

    def extract(data, filename, doc_type="auto"):
        calls.append(filename)
        return {"file": filename, "fields": [], "items": [], "row": {"file": filename}, "columns": ["file"], "doc_type": "invoice", "warnings": []}

    monkeypatch.setattr(main._service, "extract", extract)
    return calls


def register(client, email="ada@example.com", pw="correct-horse-1"):
    r = client.post("/auth/register", json={"name": "Ada", "email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def login(client, email="ada@example.com", pw="correct-horse-1"):
    return client.post("/auth/login", json={"email": email, "password": pw})


def post(client, name="a.png", **kw):
    return client.post("/extract", files={"file": (name, PNG, "image/png")}, params={"doc_type": "invoice"}, **kw)


# ------------------------------------------------------------------------------------------------ sign-in
def test_failed_sign_ins_lock_the_account_until_the_window_passes(monkeypatch, clock, client):
    use(monkeypatch, clock, login_max_failures=3, login_window=900)
    register(client)
    for _ in range(3):
        assert login(client, pw="wrong-password").status_code == 401
    r = login(client)                                             # the RIGHT password is refused during the lockout
    assert r.status_code == 429 and r.headers["Retry-After"] == "900" and "Too many failed sign-in attempts" in r.json()["detail"]
    clock.advance(899)
    r = login(client)
    assert r.status_code == 429 and r.headers["Retry-After"] == "1"
    assert client.get("/health").status_code == 200              # never limited
    clock.advance(1)
    assert login(client).status_code == 200                       # the window has passed


def test_a_successful_sign_in_resets_the_count(monkeypatch, clock, client):
    use(monkeypatch, clock, login_max_failures=3)
    register(client)
    for _ in range(2):
        assert login(client, pw="wrong-password").status_code == 401
    assert login(client).status_code == 200
    for _ in range(2):                                            # 2 more: still 2 < 3 after the reset
        assert login(client, pw="wrong-password").status_code == 401
    assert login(client).status_code == 200


def test_many_usernames_from_one_address_lock_the_address(monkeypatch, clock, client):
    use(monkeypatch, clock, login_max_failures=1000, login_max_failures_per_ip=4)
    register(client)
    for k in range(4):
        assert login(client, email=f"guess{k}@example.com", pw="whatever-1").status_code == 401
    r = login(client)                                             # another username, right password: the address is locked
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0


def test_unknown_username_and_wrong_password_look_the_same(monkeypatch, clock, client):
    use(monkeypatch, clock)
    register(client)
    unknown, wrong = login(client, email="nobody@example.com", pw="wrong-password"), login(client, pw="wrong-password")
    assert (unknown.status_code, unknown.json()) == (wrong.status_code, wrong.json()) == (401, {"detail": "Wrong email or password"})


def test_streamlit_local_sign_in_is_throttled_the_same_way(monkeypatch, clock, client):
    use(monkeypatch, clock, login_max_failures=2)
    register(client)
    be = LocalBackend(main._service)
    for _ in range(2):
        with pytest.raises(BackendError) as e:
            be.login("ada@example.com", "wrong-password")
        assert e.value.status == 401
    with pytest.raises(BackendError) as e:
        be.login("ada@example.com", "correct-horse-1")
    assert e.value.status == 429 and "Too many failed sign-in attempts" in e.value.detail


# ------------------------------------------------------------------------------------------------ extraction
def test_extraction_requests_per_address_are_limited(monkeypatch, clock, client, stub_extract):
    use(monkeypatch, clock, extract_per_minute=2)
    assert post(client).status_code == 200 and post(client).status_code == 200
    r = post(client)
    assert r.status_code == 429 and r.headers["Retry-After"] == "60" and "per minute" in r.json()["detail"]
    assert len(stub_extract) == 2                                 # the refused request was never extracted
    assert client.get("/health").status_code == 200
    clock.advance(60)
    assert post(client).status_code == 200


def test_x_forwarded_for_is_ignored_unless_a_proxy_is_trusted(monkeypatch, clock, client, stub_extract):
    from documind import config
    use(monkeypatch, clock, extract_per_minute=1)
    assert post(client, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    assert post(client, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429     # same connection address
    monkeypatch.setattr(config, "TRUST_PROXY_HEADERS", True)
    assert post(client, headers={"X-Forwarded-For": "6.6.6.6, 3.3.3.3"}).status_code == 200   # the proxy's (last) entry counts
    assert post(client, headers={"X-Forwarded-For": "7.7.7.7, 3.3.3.3"}).status_code == 429


def test_a_full_extraction_queue_is_503_before_the_upload_is_read(monkeypatch, clock):
    lim = use(monkeypatch, clock, max_running=1, max_queued=1)
    started, release = threading.Event(), threading.Event()
    calls = []

    def slow(data, filename, doc_type="auto"):
        calls.append(filename)
        started.set()
        release.wait(30)
        return {"file": filename, "fields": [], "items": [], "row": {"file": filename}, "columns": ["file"], "doc_type": "invoice", "warnings": []}

    monkeypatch.setattr(main._service, "extract", slow)
    with TestClient(main.app) as c:
        out, threads = {}, []
        for k in range(2):                                        # 1 running + 1 waiting = the cap
            t = threading.Thread(target=lambda k=k: out.update({k: post(c, f"q{k}.png")}), daemon=True)
            t.start()
            threads.append(t)
        try:
            assert started.wait(10)
            deadline = time.monotonic() + 10
            while lim._in_flight < 2 and time.monotonic() < deadline:
                time.sleep(0.01)
            r = post(c, "third.png")
            assert r.status_code == 503 and r.headers["Retry-After"] == "60" and "busy" in r.json()["detail"]
            assert "third.png" not in calls
            assert c.get("/health").status_code == 200
        finally:
            release.set()
            for t in threads:
                t.join(10)
        assert all(out[k].status_code == 200 for k in range(2))
        assert lim._in_flight == 0                                # every admitted request released its place
        assert post(c, "after.png").status_code == 200


# ------------------------------------------------------------------------------------------------ batch needs an account
def test_batch_needs_a_signed_in_user(monkeypatch, clock, client, stub_extract):
    use(monkeypatch, clock)
    files = [("files", ("a.png", PNG, "image/png")), ("files", ("b.png", PNG, "image/png"))]
    r = client.post("/extract/batch", files=files, params={"format": "json"})
    assert r.status_code == 401 and "sign in" in r.json()["detail"] and stub_extract == []
    r = client.post("/extract/batch", files=files, params={"format": "json"}, headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401 and stub_extract == []
    r = client.post("/extract/batch", files=files, params={"format": "json"}, headers=register(client))
    assert r.status_code == 200 and r.json()["csv_files"] == {"invoices.csv": 2}
    assert post(client).status_code == 200                       # single /extract stays anonymous


def test_streamlit_in_api_mode_shows_the_limits_as_messages(monkeypatch, clock, client, stub_extract):
    use(monkeypatch, clock, extract_per_minute=1, login_max_failures=1)
    be = ApiBackend("", session=client)                           # signed out
    assert be.extract(None, PNG, "a.png", "invoice")["file"] == "a.png"
    with pytest.raises(BackendError) as e:
        be.extract(None, PNG, "b.png", "invoice")
    assert e.value.status == 429 and "Too many extraction requests" in e.value.detail
    register(client)
    with pytest.raises(BackendError):
        be.login("ada@example.com", "wrong-password")
    with pytest.raises(BackendError) as e:
        be.login("ada@example.com", "correct-horse-1")
    assert e.value.status == 429 and "Try again in" in e.value.detail
