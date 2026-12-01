"""Append-only JSONL storage.

Layout: data/runs/<run_id>/part-0001.jsonl, part-0002.jsonl, ... plus run.json.
A run directory is created exactly once; files are opened in exclusive-create
mode, so existing data can never be overwritten by this code.
"""

from __future__ import annotations

import json
from pathlib import Path

# GitHub warns at 50 MB and rejects at 100 MB; we stay under 40 MB with margin.
MAX_PART_BYTES = 39 * 1024 * 1024


def dumps(record: dict) -> str:
    return json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class PartWriter:
    def __init__(self, run_dir: Path, max_bytes: int = MAX_PART_BYTES):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=False)  # FileExistsError = refuse to append to an old run
        self.max_bytes = max_bytes
        self.part = 0
        self.size = 0
        self.records = 0
        self._fh = None

    def _rotate(self) -> None:
        if self._fh:
            self._fh.close()
        self.part += 1
        self.size = 0
        self._fh = open(self.run_dir / f"part-{self.part:04d}.jsonl", "xb")

    def write(self, record: dict) -> None:
        line = (dumps(record) + "\n").encode("utf-8")
        if len(line) > self.max_bytes:
            raise ValueError("single record larger than the part size limit")
        if self._fh is None or self.size + len(line) > self.max_bytes:
            self._rotate()
        self._fh.write(line)
        self.size += len(line)
        self.records += 1

    def write_run_summary(self, summary: dict) -> None:
        with open(self.run_dir / "run.json", "x", encoding="utf-8") as fh:
            fh.write(json.dumps(summary, sort_keys=True, indent=2, ensure_ascii=False) + "\n")

    def close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None


def iter_records(data_dir: Path):
    """Yield every name record ever written, oldest run first."""
    runs = Path(data_dir) / "runs"
    if not runs.is_dir():
        return
    for run_dir in sorted(p for p in runs.iterdir() if p.is_dir()):
        for part in sorted(run_dir.glob("part-*.jsonl")):
            with open(part, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        yield json.loads(line)


def load_history(data_dir: Path) -> dict:
    """name_id -> {"first_seen_registered", "last_exists", "last_checked_at"}."""
    history: dict = {}
    for rec in iter_records(data_dir):
        key = (rec.get("ecosystem"), rec.get("name_id"))
        entry = history.setdefault(key, {"first_seen_registered": None, "last_exists": None, "last_checked_at": None})
        if rec.get("exists") is None:  # failed check: tells us nothing about the name
            continue
        if rec["exists"] and entry["first_seen_registered"] is None:
            entry["first_seen_registered"] = rec["checked_at"]
        entry["last_exists"] = rec["exists"]
        entry["last_checked_at"] = rec["checked_at"]
    return history
