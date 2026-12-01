"""Seed list: freeze once, encrypt, publish only a hashed manifest.

Private input (never committed): a CSV with columns
    ecosystem,name,source,source_license,date_obtained
Committed output:
    seeds/seed-<version>.json.gpg        plain-text seed, encrypted (AES-256, gpg symmetric)
    seeds/seed-<version>.manifest.json   counts, sources, licenses, sorted name_ids
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from .names import ECOSYSTEMS, name_id, normalize

REQUIRED_COLUMNS = ("ecosystem", "name", "source", "source_license", "date_obtained")
HASH_SCHEME = "HMAC-SHA256(NAME_HASH_KEY, '<ecosystem>:<normalized name>'), hex"


class SeedError(Exception):
    pass


def read_csv(path: Path) -> list:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise SeedError(f"CSV is missing columns: {missing}")
        return [dict(row) for row in reader]


def build_seed(rows: list, version: str, frozen_at: str) -> dict:
    """Validate rows and merge duplicates (same name from several sources)."""
    merged: dict = {}
    for i, row in enumerate(rows, start=2):  # row 1 is the header
        eco = (row.get("ecosystem") or "").strip().lower()
        if eco not in ECOSYSTEMS:
            raise SeedError(f"row {i}: ecosystem must be one of {ECOSYSTEMS}, got {eco!r}")
        try:
            norm = normalize(eco, row.get("name") or "")
        except ValueError as exc:
            raise SeedError(f"row {i}: {exc}") from exc
        for col in ("source", "source_license", "date_obtained"):
            if not (row.get(col) or "").strip():
                raise SeedError(f"row {i}: empty {col}")
        entry = merged.setdefault((eco, norm), {"ecosystem": eco, "name": norm, "sources": []})
        src = {k: row[k].strip() for k in ("source", "source_license", "date_obtained")}
        if src not in entry["sources"]:
            entry["sources"].append(src)
    entries = sorted(merged.values(), key=lambda e: (e["ecosystem"], e["name"]))
    return {"seed_version": version, "frozen_at": frozen_at, "entries": entries}


def seed_bytes(seed: dict) -> bytes:
    return (json.dumps(seed, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def build_manifest(seed: dict, key: bytes) -> dict:
    entries = seed["entries"]
    by_eco: dict = {}
    by_src: dict = {}
    licenses: dict = {}
    for e in entries:
        by_eco[e["ecosystem"]] = by_eco.get(e["ecosystem"], 0) + 1
        for s in e["sources"]:
            by_src[s["source"]] = by_src.get(s["source"], 0) + 1
            licenses.setdefault(s["source"], set()).add(s["source_license"])
    return {
        "seed_version": seed["seed_version"],
        "frozen_at": seed["frozen_at"],
        "entry_count": len(entries),
        "counts_by_ecosystem": dict(sorted(by_eco.items())),
        "counts_by_source": dict(sorted(by_src.items())),
        "source_licenses": {k: sorted(v) for k, v in sorted(licenses.items())},
        "hash_scheme": HASH_SCHEME,
        "plaintext_sha256": hashlib.sha256(seed_bytes(seed)).hexdigest(),
        "name_ids": sorted(f"{e['ecosystem']}:{name_id(key, e['ecosystem'], e['name'])}" for e in entries),
    }


def gpg_encrypt(plaintext: bytes, out_path: Path, passphrase: str, gpg: str = "gpg") -> None:
    if not passphrase:
        raise SeedError("SEED_PASSPHRASE is empty")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "seed.json"
        src.write_bytes(plaintext)
        subprocess.run(
            [gpg, "--batch", "--yes", "--pinentry-mode", "loopback", "--passphrase-fd", "0",
             "--symmetric", "--cipher-algo", "AES256", "--output", str(out_path), str(src)],
            input=passphrase.encode("utf-8"), check=True, capture_output=True,
        )


def gpg_decrypt(in_path: Path, passphrase: str, gpg: str = "gpg") -> bytes:
    result = subprocess.run(
        [gpg, "--batch", "--quiet", "--pinentry-mode", "loopback", "--passphrase-fd", "0",
         "--decrypt", str(in_path)],
        input=passphrase.encode("utf-8"), check=True, capture_output=True,
    )
    return result.stdout


def freeze(csv_path: Path, seeds_dir: Path, version: str, frozen_at: str, key: bytes, passphrase: str) -> dict:
    seeds_dir = Path(seeds_dir)
    enc = seeds_dir / f"seed-{version}.json.gpg"
    man = seeds_dir / f"seed-{version}.manifest.json"
    if enc.exists() or man.exists():
        raise SeedError(f"seed {version} already frozen; versions are immutable, pick a new version")
    seed = build_seed(read_csv(csv_path), version, frozen_at)
    if not seed["entries"]:
        raise SeedError("seed has no entries")
    manifest = build_manifest(seed, key)
    seeds_dir.mkdir(parents=True, exist_ok=True)
    gpg_encrypt(seed_bytes(seed), enc, passphrase)
    # Round-trip check before we commit to this file.
    if gpg_decrypt(enc, passphrase) != seed_bytes(seed):
        enc.unlink()
        raise SeedError("encrypted seed did not decrypt to the same bytes")
    with open(man, "x", encoding="utf-8") as fh:
        fh.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def load_seed(path: Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def verify(seed: dict, manifest: dict, key: bytes) -> None:
    """The decrypted seed and the key must reproduce the published manifest exactly."""
    if seed.get("seed_version") != manifest.get("seed_version"):
        raise SeedError("seed and manifest versions differ")
    expected = build_manifest(seed, key)
    if expected["name_ids"] != manifest.get("name_ids"):
        raise SeedError("seed + NAME_HASH_KEY do not reproduce the manifest name_ids (wrong key or altered seed)")
    if expected["plaintext_sha256"] != manifest.get("plaintext_sha256"):
        raise SeedError("decrypted seed differs from the frozen seed")


def key_from_env() -> bytes:
    key = os.environ.get("NAME_HASH_KEY", "")
    if not key:
        raise SeedError("NAME_HASH_KEY is not set")
    return key.encode("utf-8")
