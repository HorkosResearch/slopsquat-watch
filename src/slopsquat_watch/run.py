"""One weekly check: every seed name, both registries' answers, one JSONL record each."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from . import SCHEMA_VERSION, __version__
from .http import Client, FetchError
from .names import actor_id, name_id
from .registries import CHECKERS, REGISTERED, Facts, npm_maintainer_package_count
from .risk import assess, needs_review
from .storage import PartWriter, load_history

MAX_CONSECUTIVE_ERRORS = 10  # stop hammering a registry that is clearly unhappy


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_id_for(checked_at: str) -> str:
    return checked_at.replace("-", "").replace(":", "")  # 2026-12-07T06:17:00Z -> 20261207T061700Z


def public_record(
    *, key: bytes, ecosystem: str, name: str, facts: Facts | None, error: str | None,
    run_id: str, checked_at: str, seed_version: str | None, history: dict, study_start: str | None,
    flags: list,
) -> dict:
    nid = name_id(key, ecosystem, name)
    prior = history.get((ecosystem, nid), {})
    rec = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "checked_at": checked_at,
        "seed_version": seed_version,
        "ecosystem": ecosystem,
        "name_id": nid,
        "check_ok": facts is not None,
        "error": error,
    }
    if facts is None:
        rec.update({"exists": None, "state": None, "http_status": None,
                    "first_seen_registered": prior.get("first_seen_registered"), "newly_registered": None})
        return rec

    first_seen = prior.get("first_seen_registered") or (checked_at if facts.exists else None)
    newly = bool(
        facts.exists and (
            prior.get("last_exists") is False
            or (study_start and facts.created_at and facts.created_at >= study_start)
        )
    )
    rec.update({
        "http_status": facts.http_status,
        "state": facts.state,
        "exists": facts.exists,
        "first_seen_registered": first_seen,
        "newly_registered": newly,
        "registry_created_at": facts.created_at,
        "latest_version": facts.latest_version,
        "version_count": facts.version_count,
        "release_times": facts.release_times,
        "maintainer_count": len(facts.maintainers),
        "maintainer_ids": sorted(actor_id(key, ecosystem, m) for m in facts.maintainers),
        "risk_flags": flags,
        "needs_review": needs_review(flags),
    })
    if ecosystem == "pypi":
        rec["dist_types_latest"] = facts.dist_types_latest
        rec["yanked_version_count"] = facts.yanked_count
    else:
        rec["install_hooks"] = {h: len(v) for h, v in sorted(facts.install_hooks.items())}
        rec["native_build"] = facts.native_build
    return rec


def run_check(
    *, entries: list, key: bytes, client: Client, data_dir: Path, seed_version: str | None,
    study_start: str | None, reference_index: dict | None = None, checked_at: str | None = None,
    log=print,
) -> dict:
    started_at = utc_now()
    checked_at = checked_at or started_at
    run_id = run_id_for(checked_at)
    history = load_history(data_dir)
    writer = PartWriter(Path(data_dir) / "runs" / run_id)
    maintainer_cache: dict = {}
    consecutive_errors = 0
    aborted = False
    counts: dict = {}
    errors = review = newly = 0

    try:
        for entry in entries:
            eco, name = entry["ecosystem"], entry["name"]
            facts, error, flags = None, None, []
            if aborted:
                error = "not checked: run aborted after repeated registry errors"
            else:
                try:
                    facts = CHECKERS[eco](client, name)
                    consecutive_errors = 0
                except FetchError as exc:
                    error = str(exc)
                    consecutive_errors += 1
                    if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                        aborted = True
                        log(f"aborting: {consecutive_errors} consecutive registry errors")
            if facts is not None and facts.state == REGISTERED:
                mcounts = None
                if eco == "npm":
                    mcounts = {}
                    for m in facts.maintainers:
                        if m not in maintainer_cache:
                            try:
                                maintainer_cache[m] = npm_maintainer_package_count(client, m)
                            except FetchError:
                                maintainer_cache[m] = None
                        mcounts[m] = maintainer_cache[m]
                flags = assess(eco, name, facts, checked_at,
                               reference_descriptions=(reference_index or {}).get(eco),
                               maintainer_package_counts=mcounts)
            elif facts is not None:
                flags = assess(eco, name, facts, checked_at)
            rec = public_record(key=key, ecosystem=eco, name=name, facts=facts, error=error, run_id=run_id,
                                checked_at=checked_at, seed_version=seed_version, history=history,
                                study_start=study_start, flags=flags)
            writer.write(rec)
            state = rec["state"] or "error"
            counts.setdefault(eco, {}).setdefault(state, 0)
            counts[eco][state] += 1
            errors += 0 if rec["check_ok"] else 1
            review += 1 if rec.get("needs_review") else 0
            newly += 1 if rec.get("newly_registered") else 0
    finally:
        writer.close()

    summary = {
        "schema_version": SCHEMA_VERSION,
        "tool_version": __version__,
        "git_sha": os.environ.get("GITHUB_SHA"),
        "run_id": run_id,
        "checked_at": checked_at,
        "started_at": started_at,
        "finished_at": utc_now(),
        "seed_version": seed_version,
        "study_start": study_start,
        "names_total": len(entries),
        "records_written": writer.records,
        "parts_written": writer.part,
        "check_errors": errors,
        "aborted": aborted,
        "counts_by_ecosystem_state": counts,
        "newly_registered": newly,
        "needs_review": review,
        "http_requests": client.request_count,
        "note": None if entries else "no seed list frozen yet; run recorded to keep the time series continuous",
    }
    writer.write_run_summary(summary)
    return summary
