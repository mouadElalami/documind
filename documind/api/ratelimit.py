"""In-memory limits against hammering: sign-in throttling, extraction requests per IP, and a cap on queued extractions.

    from documind.api import ratelimit
    ratelimit.limiter.check_login(email, ip)        # raises Limited(retry_after) during a lockout

All the state lives in ONE object, `ratelimit.limiter`; callers look it up at call time, so a test (or a restart) replaces
it with a fresh `Limiter(...)` - for example one with a fake clock. The state is per process: it is lost on restart and
NOT shared between several uvicorn workers (each worker counts on its own).
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque

from .. import config


class Limited(Exception):
    """Refused for now; try again in `retry_after` seconds."""

    def __init__(self, message: str, retry_after: float):
        super().__init__(message)
        self.retry_after = max(1, math.ceil(retry_after))


class _Window:
    """Timestamps of recent events per key, kept for `window` seconds."""

    def __init__(self, window: float):
        self.window = window
        self.events: dict[str, deque] = {}

    def recent(self, key: str, now: float) -> deque:
        q = self.events.get(key)
        if q is None:
            return deque()
        while q and q[0] <= now - self.window:
            q.popleft()
        if not q:
            del self.events[key]
        return q

    def add(self, key: str, now: float) -> None:
        self.recent(key, now)
        self.events.setdefault(key, deque()).append(now)
        if len(self.events) > 10_000:                            # many distinct keys: drop the ones with nothing recent
            for k in list(self.events):
                self.recent(k, now)

    def clear(self, key: str) -> None:
        self.events.pop(key, None)


class Limiter:
    def __init__(self, *, clock=time.monotonic,
                 login_max_failures: int = config.LOGIN_MAX_FAILURES,
                 login_max_failures_per_ip: int = config.LOGIN_MAX_FAILURES_PER_IP,
                 login_window: float = config.LOGIN_WINDOW_SECONDS,
                 extract_per_minute: int = config.EXTRACT_REQUESTS_PER_MINUTE,
                 max_queued: int = config.MAX_QUEUED_EXTRACTIONS,
                 max_running: int = config.MAX_CONCURRENT_EXTRACTIONS):
        self.clock = clock
        self.login_max_failures, self.login_max_failures_per_ip = login_max_failures, login_max_failures_per_ip
        self.extract_per_minute, self.max_queued, self.max_running = extract_per_minute, max_queued, max_running
        self._failures = _Window(login_window)
        self._extracts = _Window(60.0)
        self._in_flight = 0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ sign-in
    def _locked_for(self, key: str, limit: int, now: float) -> float | None:
        q = self._failures.recent(key, now)
        if limit > 0 and len(q) >= limit:
            return q[-limit] + self._failures.window - now       # until the oldest of the last `limit` failures leaves the window
        return None

    def check_login(self, email: str, ip: str | None) -> None:
        """Refuse every attempt (even with the right password) while the account or the address is locked out."""
        with self._lock:
            now = self.clock()
            waits = [w for w in (self._locked_for("user:" + email, self.login_max_failures, now),
                                 self._locked_for("ip:" + ip, self.login_max_failures_per_ip, now) if ip else None) if w]
        if waits:
            wait = max(waits)
            raise Limited(f"Too many failed sign-in attempts. Try again in {math.ceil(wait / 60)} minute(s).", wait)

    def login_failed(self, email: str, ip: str | None) -> None:
        with self._lock:
            now = self.clock()
            self._failures.add("user:" + email, now)
            if ip:
                self._failures.add("ip:" + ip, now)

    def login_succeeded(self, email: str) -> None:
        with self._lock:
            self._failures.clear("user:" + email)                  # the address count stays: it guards against many usernames

    # ------------------------------------------------------------------ extraction
    def admit_extraction(self, ip: str) -> None:
        """Called before the upload is read. Raises Limited for too many requests from this address (429) and
        QueueFull when the running + waiting extractions are at the cap (503). On success, call `extraction_done()` later."""
        with self._lock:
            now = self.clock()
            q = self._extracts.recent("ip:" + ip, now)
            if self.extract_per_minute > 0 and len(q) >= self.extract_per_minute:
                wait = q[0] + 60.0 - now
                raise Limited(f"Too many extraction requests from your address ({self.extract_per_minute} per minute). "
                              f"Try again in {math.ceil(wait)} s.", wait)
            if self._in_flight >= self.max_running + self.max_queued:
                raise QueueFull(f"The server is busy: {self._in_flight} extractions are running or waiting. Try again in a minute.", 60)
            self._extracts.add("ip:" + ip, now)
            self._in_flight += 1

    def extraction_done(self) -> None:
        with self._lock:
            self._in_flight = max(0, self._in_flight - 1)


class QueueFull(Limited):
    """Too many extractions running or waiting (HTTP 503)."""


def client_ip(scope_or_request) -> str:
    """The address of the connection. X-Forwarded-For is only used when TRUST_PROXY_HEADERS says a proxy is in front; then
    the LAST address is taken: the one our proxy appended (earlier ones are whatever the client claimed)."""
    scope = getattr(scope_or_request, "scope", scope_or_request)
    if config.TRUST_PROXY_HEADERS:
        for k, v in scope.get("headers") or []:
            if k == b"x-forwarded-for":
                last = v.decode("latin1").split(",")[-1].strip()
                if last:
                    return last
    client = scope.get("client")
    return client[0] if client else "unknown"


limiter = Limiter()
