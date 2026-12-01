"""Reference descriptions of popular packages, for the DESCRIPTION_CLONE flag.

File format (reference/descriptions-<version>.json):
    {"version": "...", "built_at": "...", "source": "...",
     "entries": [{"ecosystem": "pypi", "name": "...", "description": "..."}]}
"""

from __future__ import annotations

import json
from pathlib import Path

from .names import normalize
from .registries import CHECKERS, REGISTERED
from .risk import MIN_CLONE_DESCRIPTION_CHARS, normalize_description


def load(path: Path | None) -> dict:
    """-> {ecosystem: {normalized description: {normalized names}}}"""
    index: dict = {}
    if not path:
        return index
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    for e in doc.get("entries", []):
        desc = normalize_description(e.get("description"))
        if len(desc) < MIN_CLONE_DESCRIPTION_CHARS:
            continue
        index.setdefault(e["ecosystem"], {}).setdefault(desc, set()).add(normalize(e["ecosystem"], e["name"]))
    return index


def build(client, names: list, version: str, built_at: str, source: str) -> dict:
    """Fetch descriptions for (ecosystem, name) pairs. Slow by design (1 req/s)."""
    entries = []
    for ecosystem, name in names:
        facts = CHECKERS[ecosystem](client, name)
        if facts.state == REGISTERED and facts.description:
            entries.append({"ecosystem": ecosystem, "name": normalize(ecosystem, name),
                            "description": facts.description})
    return {"version": version, "built_at": built_at, "source": source, "entries": entries}
