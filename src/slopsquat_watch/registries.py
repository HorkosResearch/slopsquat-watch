"""Fetch and parse registry metadata (PyPI JSON API, npm packument).

Parsers are pure functions over already-fetched JSON so they can be tested
offline. Nothing here downloads a package file.
"""

from __future__ import annotations

import hashlib
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .http import Client, Response
from .names import normalize

PYPI_PROJECT_URL = "https://pypi.org/pypi/{name}/json"
NPM_PACKUMENT_URL = "https://registry.npmjs.org/{name}"
NPM_SEARCH_URL = "https://registry.npmjs.org/-/v1/search?text={query}&size=1"

# npm lifecycle hooks that run automatically during `npm install <pkg>`.
NPM_INSTALL_HOOKS = ("preinstall", "install", "postinstall")

# States of a name on a registry.
ABSENT = "absent"            # registry answers 404: name is free (or blocked/quarantined on PyPI)
REGISTERED = "registered"    # a real package exists
HELD = "held"                # registry-owned placeholder (npm "security holding package")
UNPUBLISHED = "unpublished"  # npm: package existed and was unpublished


@dataclass
class Facts:
    """Everything we learned about one name in one check. May contain plain-text
    names, usernames and descriptions: it is never written out directly."""

    state: str
    http_status: int
    latest_version: str | None = None
    version_count: int = 0
    release_times: list = field(default_factory=list)  # [{"version", "at"}], sorted by time
    created_at: str | None = None
    maintainers: list = field(default_factory=list)    # usernames
    description: str | None = None
    repo_urls: list = field(default_factory=list)
    install_hooks: dict = field(default_factory=dict)  # npm: hook -> [versions]
    install_script_sha256: list = field(default_factory=list)
    native_build: bool = False                         # npm: gypfile -> node-gyp runs on install
    dist_types_latest: list = field(default_factory=list)  # pypi: e.g. ["bdist_wheel", "sdist"]
    yanked_count: int = 0

    @property
    def exists(self) -> bool:
        return self.state in (REGISTERED, HELD)


def to_utc_iso(value) -> str | None:
    """Normalise registry timestamps to 'YYYY-MM-DDTHH:MM:SSZ' (UTC)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:  # PyPI's legacy upload_time is naive UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _repo_url_from_npm(repository) -> str | None:
    if isinstance(repository, str):
        return repository
    if isinstance(repository, dict) and isinstance(repository.get("url"), str):
        return repository["url"]
    return None


# --------------------------------------------------------------------- PyPI

def parse_pypi(doc: dict) -> Facts:
    info = doc.get("info") or {}
    releases = doc.get("releases") or {}
    release_times = []
    yanked = 0
    for version, files in releases.items():
        files = files or []
        stamps = [to_utc_iso(f.get("upload_time_iso_8601") or f.get("upload_time")) for f in files]
        stamps = [s for s in stamps if s]
        if stamps:
            release_times.append({"version": version, "at": min(stamps)})
        if files and all(f.get("yanked") for f in files):
            yanked += 1
    release_times.sort(key=lambda r: (r["at"], r["version"]))

    roles = (doc.get("ownership") or {}).get("roles") or []
    maintainers = sorted({r["user"] for r in roles if isinstance(r, dict) and r.get("user")})

    repo_urls = []
    for url in (info.get("project_urls") or {}).values():
        if isinstance(url, str) and url:
            repo_urls.append(url)
    if isinstance(info.get("home_page"), str) and info["home_page"]:
        repo_urls.append(info["home_page"])

    latest_files = doc.get("urls") or []
    dist_types = sorted({f.get("packagetype") for f in latest_files if f.get("packagetype")})

    version_count = len(releases) if releases else (1 if info.get("version") else 0)
    return Facts(
        state=REGISTERED,
        http_status=200,
        latest_version=info.get("version"),
        version_count=version_count,
        release_times=release_times,
        created_at=release_times[0]["at"] if release_times else None,
        maintainers=maintainers,
        description=(info.get("summary") or None),
        repo_urls=repo_urls,
        dist_types_latest=dist_types,
        yanked_count=yanked,
    )


def check_pypi(client: Client, name: str) -> Facts:
    url = PYPI_PROJECT_URL.format(name=urllib.parse.quote(normalize("pypi", name), safe=""))
    resp: Response = client.get_json(url)
    if resp.status == 404:
        return Facts(state=ABSENT, http_status=404)
    facts = parse_pypi(resp.data if isinstance(resp.data, dict) else {})
    facts.http_status = resp.status
    return facts


# ---------------------------------------------------------------------- npm

def is_npm_security_holding(latest_version, description) -> bool:
    return (
        isinstance(latest_version, str)
        and latest_version.endswith("-security")
        and isinstance(description, str)
        and "security holding package" in description.lower()
    )


def parse_npm(doc: dict) -> Facts:
    versions = doc.get("versions") or {}
    times = doc.get("time") or {}

    if not versions and isinstance(times.get("unpublished"), dict):
        return Facts(state=UNPUBLISHED, http_status=200, created_at=to_utc_iso(times.get("created")))

    latest = (doc.get("dist-tags") or {}).get("latest")
    latest_meta = versions.get(latest) or {}

    release_times = []
    for version in versions:
        at = to_utc_iso(times.get(version))
        if at:
            release_times.append({"version": version, "at": at})
    release_times.sort(key=lambda r: (r["at"], r["version"]))

    hooks: dict = {}
    script_hashes = set()
    native_build = False
    for version, meta in versions.items():
        if not isinstance(meta, dict):
            continue
        scripts = meta.get("scripts") or {}
        if isinstance(scripts, dict):
            for hook in NPM_INSTALL_HOOKS:
                body = scripts.get(hook)
                if isinstance(body, str) and body.strip():
                    hooks.setdefault(hook, []).append(version)
                    script_hashes.add(hashlib.sha256(body.encode("utf-8")).hexdigest())
        if meta.get("gypfile") is True:
            native_build = True
    for hook in hooks:
        hooks[hook].sort()

    maintainers = {
        m.get("name") for m in (doc.get("maintainers") or []) if isinstance(m, dict) and m.get("name")
    }
    for meta in versions.values():
        if isinstance(meta, dict):
            user = (meta.get("_npmUser") or {}).get("name") if isinstance(meta.get("_npmUser"), dict) else None
            if user:
                maintainers.add(user)

    description = doc.get("description") or latest_meta.get("description") or None
    repo_urls = []
    for candidate in (_repo_url_from_npm(doc.get("repository")), _repo_url_from_npm(latest_meta.get("repository")),
                      doc.get("homepage"), latest_meta.get("homepage")):
        if isinstance(candidate, str) and candidate and candidate not in repo_urls:
            repo_urls.append(candidate)

    state = HELD if is_npm_security_holding(latest, description) else REGISTERED
    return Facts(
        state=state,
        http_status=200,
        latest_version=latest,
        version_count=len(versions),
        release_times=release_times,
        created_at=to_utc_iso(times.get("created")) or (release_times[0]["at"] if release_times else None),
        maintainers=sorted(maintainers),
        description=description,
        repo_urls=repo_urls,
        install_hooks=hooks,
        install_script_sha256=sorted(script_hashes),
        native_build=native_build,
    )


def check_npm(client: Client, name: str) -> Facts:
    # Scoped names: "@scope/pkg" -> "@scope%2fpkg"
    url = NPM_PACKUMENT_URL.format(name=urllib.parse.quote(normalize("npm", name), safe="@"))
    resp = client.get_json(url, accept="application/json")
    if resp.status == 404:
        return Facts(state=ABSENT, http_status=404)
    facts = parse_npm(resp.data if isinstance(resp.data, dict) else {})
    facts.http_status = resp.status
    return facts


def npm_maintainer_package_count(client: Client, username: str) -> int | None:
    """How many packages the npm search index lists for this maintainer.

    Proxy for 'brand-new account': npm has no public API for account age.
    The search index lags, so a just-published package may count as 0.
    """
    query = urllib.parse.quote(f"maintainer:{username}")
    resp = client.get_json(NPM_SEARCH_URL.format(query=query))
    if resp.status != 200 or not isinstance(resp.data, dict):
        return None
    total = resp.data.get("total")
    return total if isinstance(total, int) else None


CHECKERS = {"pypi": check_pypi, "npm": check_npm}
