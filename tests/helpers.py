"""Offline test helpers. All package names in tests are synthetic ("fixture-*")
and are NOT hallucinated names from any study."""

import email.message
import io
import json
import urllib.error

from slopsquat_watch.http import Client


class FakeResponse:
    def __init__(self, body: bytes, status=200, headers=None):
        self._body = body
        self.status = status
        self.headers = email.message.Message()
        for k, v in (headers or {}).items():
            self.headers[k] = v

    def read(self, n=-1):
        return self._body if n < 0 else self._body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(url, code, headers=None):
    msg = email.message.Message()
    for k, v in (headers or {}).items():
        msg[k] = v
    return urllib.error.HTTPError(url, code, f"HTTP {code}", msg, io.BytesIO(b""))


class FakeOpener:
    """routes: url -> list of outcomes (dict = JSON 200, int = HTTP error code, Exception = raised).
    The last outcome repeats. Unknown URLs answer 404."""

    def __init__(self, routes):
        self.routes = routes
        self.requests = []

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.requests.append(request)
        if url not in self.routes:
            raise http_error(url, 404)
        outcomes = self.routes[url]
        outcome = outcomes.pop(0) if len(outcomes) > 1 else outcomes[0]
        if isinstance(outcome, int):
            raise http_error(url, outcome)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(json.dumps(outcome).encode())


class Seq(list):
    """Explicit sequence of outcomes for one URL."""


def fake_client(routes):
    """routes: url -> single outcome, or Seq([...]) of outcomes."""
    opener = FakeOpener({url: list(v) if isinstance(v, Seq) else [v] for url, v in routes.items()})
    client = Client(min_interval=0, max_attempts=3, opener=opener, sleep=lambda s: None)
    return client, opener


def pypi_doc(version="1.0.0", summary="Fixture summary text for testing purposes", releases=None,
             roles=(("Owner", "fixture-user"),), dist_types=("bdist_wheel", "sdist"), home_page=None,
             project_urls=None):
    releases = releases if releases is not None else {
        version: [{"upload_time_iso_8601": "2020-01-01T00:00:00.000000Z", "packagetype": t, "yanked": False}
                  for t in dist_types]
    }
    return {
        "info": {"version": version, "summary": summary, "home_page": home_page,
                 "project_urls": project_urls or {}},
        "releases": releases,
        "urls": [{"packagetype": t} for t in dist_types],
        "ownership": {"roles": [{"role": r, "user": u} for r, u in roles], "organization": None},
    }


def npm_doc(name="fixture-pkg", versions=None, created="2020-01-01T00:00:00.000Z", description="Fixture description for testing",
            maintainers=("fixture-user",), repository=None, latest=None):
    versions = versions if versions is not None else {"1.0.0": {"scripts": {"test": "node test.js"}}}
    times = {"created": created, "modified": created}
    for v in versions:
        times[v] = created
    doc = {
        "name": name,
        "dist-tags": {"latest": latest or (list(versions)[-1] if versions else None)},
        "versions": {v: {"name": name, "version": v, **meta} for v, meta in versions.items()},
        "time": times,
        "maintainers": [{"name": m, "email": f"{m}@example.invalid"} for m in maintainers],
        "description": description,
    }
    if repository:
        doc["repository"] = repository
    return doc
