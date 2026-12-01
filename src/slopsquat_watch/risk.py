"""Metadata-only risk signals for registered names.

A flag is a reason for a human to look, not a verdict. Evidence fields must
never contain the monitored name, a username or free text from the package:
they are published.
"""

from __future__ import annotations

import re
import urllib.parse
from datetime import datetime, timedelta

from .names import normalize
from .registries import HELD, REGISTERED, Facts

HIGH, MEDIUM, INFO = "high", "medium", "info"

NEW_PACKAGE_DAYS = 30
MIN_CLONE_DESCRIPTION_CHARS = 20  # generic one-liners ("A package") are not clones

FLAG_SEVERITY = {
    "NPM_INSTALL_SCRIPT": HIGH,
    "DESCRIPTION_CLONE": HIGH,
    "NPM_NATIVE_BUILD": MEDIUM,
    "PYPI_SDIST_ONLY": MEDIUM,
    "NEW_PACKAGE": MEDIUM,
    "NEW_PUBLISHER": MEDIUM,
    "REPO_MISMATCH": INFO,
    "EMPTY_METADATA": INFO,
    "REGISTRY_HELD": INFO,
}

CODE_HOSTS = ("github.com", "gitlab.com", "bitbucket.org", "codeberg.org")
_AFFIXES = ("python", "py", "node", "js")


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _flag(code: str, **evidence) -> dict:
    return {"code": code, "severity": FLAG_SEVERITY[code], "evidence": evidence}


def normalize_description(text) -> str:
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.lower())).strip()


def parse_repo_url(url: str):
    """Return (host, owner, repo) for URLs on known code hosts, else None.

    Handles https://, git+https://, git://, git@host:owner/repo.git and the npm
    shorthands 'github:owner/repo' and bare 'owner/repo'.
    """
    if not isinstance(url, str) or not url.strip():
        return None
    url = url.strip()
    shorthand = re.fullmatch(r"(?:(github|gitlab|bitbucket):)?([\w-]+)/([\w.-]+)", url)
    if shorthand:
        host = {"github": "github.com", "gitlab": "gitlab.com", "bitbucket": "bitbucket.org"}[
            shorthand.group(1) or "github"
        ]
        return host, shorthand.group(2).lower(), _strip_git(shorthand.group(3)).lower()
    ssh = re.fullmatch(r"(?:ssh://)?git@([\w.-]+)[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?", url)
    if ssh:
        host, owner, repo = ssh.groups()
    else:
        parsed = urllib.parse.urlparse(re.sub(r"^git\+", "", url))
        host = (parsed.hostname or "").lower()
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            return None
        owner, repo = parts[0], parts[1]
    host = host.lower().removeprefix("www.")
    if host not in CODE_HOSTS:
        return None
    return host, owner.lower(), _strip_git(repo).lower()


def _strip_git(repo: str) -> str:
    return repo[:-4] if repo.lower().endswith(".git") else repo


def _canon(text: str) -> str:
    text = re.sub(r"[^a-z0-9]", "", text.lower())
    for affix in _AFFIXES:
        if text.startswith(affix) and len(text) > len(affix) + 2:
            text = text[len(affix):]
        if text.endswith(affix) and len(text) > len(affix) + 2:
            text = text[: -len(affix)]
    return text


def repo_matches_name(package_name: str, owner: str, repo: str) -> bool:
    """Lenient: a mismatch should mean the link plainly points at another project."""
    scope, _, base = package_name.rpartition("/")
    candidates = {_canon(base)}
    if scope:
        candidates.add(_canon(scope.lstrip("@")))
    repo_c, owner_c = _canon(repo), _canon(owner)
    for c in candidates:
        if not c:
            continue
        if c == repo_c or c == owner_c or c in repo_c or (repo_c and repo_c in c):
            return True
    return False


def assess(
    ecosystem: str,
    package_name: str,
    facts: Facts,
    checked_at: str,
    reference_descriptions: dict | None = None,
    maintainer_package_counts: dict | None = None,
) -> list:
    """Return risk flags for one name. Absent/unpublished names get none."""
    if facts.state == HELD:
        return [_flag("REGISTRY_HELD")]
    if facts.state != REGISTERED:
        return []

    flags = []

    if ecosystem == "npm" and facts.install_hooks:
        flags.append(_flag(
            "NPM_INSTALL_SCRIPT",
            hooks=sorted(facts.install_hooks),
            versions_with_hooks=len({v for vs in facts.install_hooks.values() for v in vs}),
            script_sha256=list(facts.install_script_sha256),
        ))
    if ecosystem == "npm" and facts.native_build and not facts.install_hooks:
        flags.append(_flag("NPM_NATIVE_BUILD"))

    if ecosystem == "pypi" and facts.dist_types_latest and "bdist_wheel" not in facts.dist_types_latest:
        flags.append(_flag("PYPI_SDIST_ONLY", dist_types=list(facts.dist_types_latest)))

    if facts.created_at:
        age = _parse_time(checked_at) - _parse_time(facts.created_at)
        if age < timedelta(days=NEW_PACKAGE_DAYS):
            flags.append(_flag("NEW_PACKAGE", age_days=max(age.days, 0)))

    if ecosystem == "npm" and maintainer_package_counts and facts.maintainers:
        counts = [maintainer_package_counts.get(m) for m in facts.maintainers]
        if all(c is not None and c <= 1 for c in counts):
            flags.append(_flag("NEW_PUBLISHER", max_packages_per_maintainer=max(counts)))

    if reference_descriptions:
        desc = normalize_description(facts.description)
        if len(desc) >= MIN_CLONE_DESCRIPTION_CHARS:
            own = normalize(ecosystem, package_name)
            sources = sorted(n for n in reference_descriptions.get(desc, ()) if n != own)
            if sources:
                # Reference packages are popular public projects, safe to name.
                flags.append(_flag("DESCRIPTION_CLONE", matches_reference=sources[:5]))

    parsed = [p for p in (parse_repo_url(u) for u in facts.repo_urls) if p]
    if parsed and not any(repo_matches_name(package_name, owner, repo) for _, owner, repo in parsed):
        flags.append(_flag("REPO_MISMATCH", code_hosts=sorted({h for h, _, _ in parsed})))

    if not normalize_description(facts.description) and not facts.repo_urls:
        flags.append(_flag("EMPTY_METADATA"))

    return flags


def needs_review(flags: list) -> bool:
    severities = [f["severity"] for f in flags]
    return HIGH in severities or severities.count(MEDIUM) >= 2
