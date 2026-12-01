"""Polite JSON-over-HTTPS client: paced, identified, with exponential backoff."""

from __future__ import annotations

import gzip
import json
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from . import USER_AGENT

RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
MAX_BODY_BYTES = 50 * 1024 * 1024  # refuse absurdly large metadata documents
MAX_BACKOFF_SECONDS = 300.0


class FetchError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


@dataclass
class Response:
    status: int
    data: object | None
    headers: dict = field(default_factory=dict)


class Client:
    """One request at a time, at most one per `min_interval` seconds.

    npm's crawler policy asks for <= 1 request/second; PyPI asks for serial
    requests spread over time. We use the same pace for both.
    """

    def __init__(
        self,
        min_interval: float = 1.0,
        max_attempts: int = 5,
        timeout: float = 30.0,
        opener=None,
        sleep=time.sleep,
        clock=time.monotonic,
    ):
        self.min_interval = min_interval
        self.max_attempts = max_attempts
        self.timeout = timeout
        self._open = opener or urllib.request.urlopen
        self._sleep = sleep
        self._clock = clock
        self._last = None
        self.request_count = 0

    def _pace(self) -> None:
        if self._last is not None:
            wait = self.min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
        self._last = self._clock()

    @staticmethod
    def backoff_delay(attempt: int, retry_after: str | None = None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), MAX_BACKOFF_SECONDS)
            except ValueError:
                pass  # HTTP-date form: fall back to exponential backoff
        return min(2.0 ** attempt + random.uniform(0, 1), MAX_BACKOFF_SECONDS)

    def get_json(self, url: str, accept: str = "application/json") -> Response:
        """GET a JSON document. 404 is a normal answer (status 404, data None)."""
        headers = {"User-Agent": USER_AGENT, "Accept": accept, "Accept-Encoding": "gzip"}
        last_error = "no attempt made"
        for attempt in range(1, self.max_attempts + 1):
            self._pace()
            self.request_count += 1
            request = urllib.request.Request(url, headers=headers, method="GET")
            try:
                with self._open(request, timeout=self.timeout) as resp:
                    body = resp.read(MAX_BODY_BYTES + 1)
                    if len(body) > MAX_BODY_BYTES:
                        raise FetchError(f"response larger than {MAX_BODY_BYTES} bytes: {url}")
                    if (resp.headers.get("Content-Encoding") or "").lower() == "gzip":
                        body = gzip.decompress(body)
                    try:
                        data = json.loads(body)
                    except ValueError as exc:
                        raise FetchError(f"invalid JSON from {url}: {exc}") from exc
                    return Response(resp.status, data, dict(resp.headers.items()))
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    return Response(404, None, {})
                last_error = f"HTTP {exc.code} from {url}"
                if exc.code in RETRY_STATUSES and attempt < self.max_attempts:
                    self._sleep(self.backoff_delay(attempt, exc.headers.get("Retry-After") if exc.headers else None))
                    continue
                raise FetchError(last_error, status=exc.code) from exc
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                last_error = f"network error for {url}: {exc}"
                if attempt < self.max_attempts:
                    self._sleep(self.backoff_delay(attempt))
                    continue
                raise FetchError(last_error) from exc
        raise FetchError(last_error)
