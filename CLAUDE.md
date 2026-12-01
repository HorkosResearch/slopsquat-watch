# CLAUDE.md: slopsquat-watch (Horkos Research)

## Who and how
- **Horkos Research** is an AI-agent security research lab (GitHub org `horkosresearch`).
- **Method: longitudinal measurement.** Weekly automated snapshots and append-only data, so we hold a time series that nobody can recreate later. Missing a week is a permanent gap, so reliability beats features.
- **Roles.** Claude writes the code. The human (lab lead) makes the research decisions. Priority is shipping.
- **Stop and ask only for:**
  - research decisions (what to measure, which names, thresholds that change meaning, reveal policy);
  - anything going public (repo visibility, pushes, posts, reports to registries, emails).
  - Everything else: decide, document, move on.
- **Docs.** Define jargon the first time it is used. Put concepts worth studying in `LEARNING.md`.

## What this project does
Monitors whether package names that LLMs hallucinate get registered on PyPI and npm, and whether the new packages look malicious, using registry **metadata only**. *Slopsquatting* means registering a name an LLM invented, so that AI-suggested installs pull the attacker's code.

## Hard rules
1. **Never install, download-and-run, import or execute a monitored package.** Only registry metadata JSON is fetched.
2. **Never register any monitored name ourselves.**
3. **Seed names are confidential.**
   - Plain text lives only in `private/` (gitignored) or in the runner's temp dir.
   - The repo holds them only encrypted (`seeds/seed-vN.json.gpg`).
   - Public data uses HMAC ids (`name_id`, `maintainer_ids`).
   - No name, username, description or script body may appear in `data/`. A test (`test_no_plaintext_leaks`) enforces this.
4. **Append-only.**
   - Never edit or delete anything under `data/`.
   - Seed versions and reference versions are immutable; a new version means a new file.
   - The workflow fails if any existing data file changed.
5. **Free infrastructure only.** Public GitHub repo, GitHub Actions, healthchecks.io free tier.
6. **Polite client.**
   - At most 1 request/second, serial requests.
   - User-Agent includes `researchhorkos@gmail.com`.
   - Exponential backoff; honour `Retry-After`.
   - Abort a run after 10 consecutive errors.
7. **Disclosure.** A confirmed malicious package is reported to PyPI or npm through official channels *before* we publish anything about it (`docs/ethics.md`).
8. **Seed provenance.** Never reconstruct, guess or invent seed names. Never use copies of lists their authors withdrew (forks, archives).

## Layout
- `src/slopsquat_watch/`
  - `http.py`: paced client.
  - `registries.py`: fetch and parse.
  - `risk.py`: flags.
  - `run.py`: weekly check.
  - `seeds.py`: freeze, encrypt, verify.
  - `storage.py`: JSONL parts under 40 MB.
  - `reference.py`: descriptions for `DESCRIPTION_CLONE`.
- `tests/`: stdlib `unittest` and synthetic `fixture-*` names only.
- `seeds/`: encrypted seeds and public manifests.
- `data/runs/<run_id>/`: `part-NNNN.jsonl` and `run.json`.
- `docs/`: `schema.md`, `ethics.md`, `sessions.md` (session log), `next-step.md`, `access-requests.md`.

## Commands
```
PYTHONPATH=src python -m unittest discover -s tests -t .
PYTHONPATH=src python -m slopsquat_watch check --no-seed --data-dir data      # needs NAME_HASH_KEY
PYTHONPATH=src python -m slopsquat_watch freeze --csv private/seed.csv --version v1   # needs NAME_HASH_KEY, SEED_PASSPHRASE
PYTHONPATH=src python -m slopsquat_watch reveal --seed private/seed.json       # local only, never in CI
```

## Conventions
- Python 3.12, stdlib only (no dependencies to install or audit).
- Changing record fields means bumping `SCHEMA_VERSION` and updating `docs/schema.md`.
- Every new risk flag ships with tests where it fires and must-not-flag tests.
- Append a dated entry to `docs/sessions.md` at the end of each working session, and rewrite `docs/next-step.md`.
