"""Command line: python -m slopsquat_watch <check|freeze|reveal|build-reference>"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import reference, seeds
from .http import Client
from .names import name_id
from .run import run_check, utc_now


def cmd_check(args) -> int:
    key = seeds.key_from_env()
    if args.no_seed:
        entries, seed_version, study_start = [], None, None
    else:
        if not (args.seed and args.manifest):
            print("check needs --seed and --manifest (or --no-seed)", file=sys.stderr)
            return 2
        seed = seeds.load_seed(Path(args.seed))
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        seeds.verify(seed, manifest, key)
        entries, seed_version, study_start = seed["entries"], seed["seed_version"], manifest["frozen_at"]
    ref = reference.load(Path(args.reference)) if args.reference else None
    client = Client(min_interval=args.interval)
    summary = run_check(entries=entries, key=key, client=client, data_dir=Path(args.data_dir),
                        seed_version=seed_version, study_start=study_start, reference_index=ref)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 1 if summary["aborted"] else 0


def cmd_freeze(args) -> int:
    key = seeds.key_from_env()
    passphrase = os.environ.get("SEED_PASSPHRASE", "")
    manifest = seeds.freeze(Path(args.csv), Path(args.seeds_dir), args.version, args.frozen_at or utc_now(),
                            key, passphrase)
    summary = {k: v for k, v in manifest.items() if k != "name_ids"}
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def cmd_reveal(args) -> int:
    """Local only: map public name_ids back to names. Never run this in CI."""
    key = seeds.key_from_env()
    seed = seeds.load_seed(Path(args.seed))
    wanted = set(args.name_id or [])
    for e in seed["entries"]:
        nid = name_id(key, e["ecosystem"], e["name"])
        if not wanted or nid in wanted:
            print(f"{e['ecosystem']}\t{nid}\t{e['name']}")
    return 0


def cmd_build_reference(args) -> int:
    names = []
    with open(args.names, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#"):
                eco, _, name = line.partition(",")
                names.append((eco.strip(), name.strip()))
    out = Path(args.out)
    if out.exists():
        print(f"{out} exists; reference versions are immutable", file=sys.stderr)
        return 2
    doc = reference.build(Client(min_interval=args.interval), names, args.version, utc_now(), args.source)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "x", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, ensure_ascii=False)
    print(f"wrote {len(doc['entries'])} reference descriptions to {out}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="slopsquat_watch")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="run the weekly check")
    c.add_argument("--seed", help="decrypted seed JSON (keep outside the repo)")
    c.add_argument("--manifest", help="seeds/seed-<version>.manifest.json")
    c.add_argument("--no-seed", action="store_true", help="record an empty run (no seed frozen yet)")
    c.add_argument("--reference", help="reference descriptions JSON for DESCRIPTION_CLONE")
    c.add_argument("--data-dir", default="data")
    c.add_argument("--interval", type=float, default=1.0, help="seconds between requests (>= 1.0)")
    c.set_defaults(func=cmd_check)

    f = sub.add_parser("freeze", help="freeze a seed version from a private CSV")
    f.add_argument("--csv", required=True)
    f.add_argument("--version", required=True, help="e.g. v1")
    f.add_argument("--seeds-dir", default="seeds")
    f.add_argument("--frozen-at", help="UTC ISO timestamp; defaults to now")
    f.set_defaults(func=cmd_freeze)

    r = sub.add_parser("reveal", help="LOCAL ONLY: print name_id -> name")
    r.add_argument("--seed", required=True)
    r.add_argument("--name-id", action="append")
    r.set_defaults(func=cmd_reveal)

    b = sub.add_parser("build-reference", help="fetch popular-package descriptions")
    b.add_argument("--names", required=True, help="text file, one 'ecosystem,name' per line")
    b.add_argument("--out", required=True)
    b.add_argument("--version", required=True)
    b.add_argument("--source", required=True, help="where the popular-package list came from")
    b.add_argument("--interval", type=float, default=1.0)
    b.set_defaults(func=cmd_build_reference)

    args = p.parse_args(argv)
    if getattr(args, "interval", 1.0) < 1.0:
        p.error("--interval below 1.0 s would exceed npm's crawler guidance")
    try:
        return args.func(args)
    except seeds.SeedError as exc:
        print(f"seed error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
