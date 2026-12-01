"""Name normalisation and keyed hashing.

Names are never written to public data in plain text. Each one is replaced by
HMAC-SHA256(key, "<ecosystem>:<normalised name>"). A keyed hash (HMAC) is used
instead of a plain SHA-256 because hallucinated names are short, plausible
words: anyone could hash a dictionary of guesses and match plain hashes. Without
the key that guessing attack does not work. Publishing the key later turns every
hash into a verifiable commitment.
"""

from __future__ import annotations

import hashlib
import hmac
import re

ECOSYSTEMS = ("pypi", "npm")


def normalize(ecosystem: str, name: str) -> str:
    """Canonical form of a package name, as the registry itself compares names."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("empty package name")
    name = name.strip()
    if ecosystem == "pypi":
        # PEP 503: runs of -, _ and . are equivalent; comparison is case-insensitive.
        return re.sub(r"[-_.]+", "-", name).lower()
    if ecosystem == "npm":
        # New npm names must be lowercase; the registry treats names case-sensitively
        # for legacy packages, but every name in scope here is a modern name.
        return name.lower()
    raise ValueError(f"unknown ecosystem: {ecosystem!r}")


def _mac(key: bytes, message: str) -> str:
    if not key:
        raise ValueError("NAME_HASH_KEY is empty")
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()


def name_id(key: bytes, ecosystem: str, name: str) -> str:
    """Public identifier of a monitored name."""
    return _mac(key, f"{ecosystem}:{normalize(ecosystem, name)}")


def actor_id(key: bytes, ecosystem: str, username: str) -> str:
    """Public identifier of a registry account (lets us link names to one actor
    without publishing the username, which could lead straight to the package)."""
    return _mac(key, f"user:{ecosystem}:{username.strip().lower()}")
