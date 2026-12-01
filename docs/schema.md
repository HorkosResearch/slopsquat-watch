# Data schema (schema_version 1)

**JSONL** (JSON Lines) means one JSON object per line, so files can be appended to and read line by line.

```
data/runs/<run_id>/part-0001.jsonl   one record per (seed name, registry check); new part before 39 MiB
data/runs/<run_id>/run.json          run summary
```

- `run_id` is the UTC check time in compact form, e.g. `20261207T061700Z`.
- A run directory is written once and never touched again.

## Identifiers
- `name_id`: `HMAC-SHA256(NAME_HASH_KEY, "<ecosystem>:<normalized name>")`, hex.
  - **HMAC** is a keyed hash. Without the key, nobody can confirm a guessed name by hashing it.
  - Normalisation for PyPI follows PEP 503: lowercase, with runs of `-_.` collapsed to `-`.
  - npm names are lowercased.
- `maintainer_ids`: `HMAC-SHA256(NAME_HASH_KEY, "user:<ecosystem>:<username lowercased>")`. They let us see one actor behind several names without publishing usernames.
- Seed manifests (`seeds/seed-vN.manifest.json`) list `"<ecosystem>:<name_id>"` for every seed name. This commits us publicly to the frozen list.

## Name record

| field | type | meaning |
|---|---|---|
| `schema_version` | int | 1 |
| `run_id` | str | run directory name |
| `checked_at` | str | UTC ISO-8601 time of the run (same for all records of a run) |
| `seed_version` | str/null | e.g. `v1` |
| `ecosystem` | `pypi` \| `npm` | |
| `name_id` | str | see above |
| `check_ok` | bool | false if the registry could not be queried |
| `error` | str/null | why `check_ok` is false |
| `http_status` | int/null | 200 or 404 |
| `state` | str/null | `absent` (404), `registered`, `held` (npm security placeholder), `unpublished` (npm) |
| `exists` | bool/null | name is taken right now (`registered` or `held`); null if the check failed |
| `first_seen_registered` | str/null | first `checked_at` at which *we* saw `exists = true` (carried forward) |
| `newly_registered` | bool/null | exists now, and either we saw it absent before or the registry creation time is after study start (`seed manifest frozen_at`) |
| `registry_created_at` | str/null | npm `time.created`; PyPI: earliest file upload time |
| `latest_version` | str/null | npm `dist-tags.latest`; PyPI `info.version` |
| `version_count` | int | number of versions listed |
| `release_times` | list | `[{"version", "at"}]`, sorted by time |
| `maintainer_count` | int | PyPI `ownership.roles` users; npm `maintainers` and every `_npmUser` publisher |
| `maintainer_ids` | list[str] | HMAC ids of those accounts |
| `risk_flags` | list | `[{"code", "severity", "evidence"}]`; see below |
| `needs_review` | bool | any `high` flag, or at least two `medium` flags |
| `dist_types_latest` | list | PyPI only: file types of the latest release (`sdist`, `bdist_wheel`) |
| `yanked_version_count` | int | PyPI only |
| `install_hooks` | object | npm only: `{hook: number of versions declaring it}` |
| `native_build` | bool | npm only: some version has `gypfile: true` (node-gyp compiles on install) |

On a failed check, only the identity fields, `check_ok`, `error`, `exists`/`state`/`http_status` (null), `first_seen_registered` and `newly_registered` (null) are present.

## Risk flags
Flags are computed from registry metadata only. Evidence never contains names, usernames or package text.

| code | severity | fires when | evidence |
|---|---|---|---|
| `NPM_INSTALL_SCRIPT` | high | any version has non-empty `preinstall`, `install` or `postinstall` script | `hooks`, `versions_with_hooks`, `script_sha256` |
| `DESCRIPTION_CLONE` | high | normalised description (at least 20 chars) equals that of a different package in the reference set | `matches_reference` (popular package names) |
| `NPM_NATIVE_BUILD` | medium | `gypfile: true` and no explicit install hook | none |
| `PYPI_SDIST_ONLY` | medium | latest release has files but no wheel (installing an sdist runs its build code) | `dist_types` |
| `NEW_PACKAGE` | medium | registry creation time is less than 30 days before `checked_at` | `age_days` |
| `NEW_PUBLISHER` | medium | npm only: every maintainer has at most 1 package in npm search (proxy for a new account) | `max_packages_per_maintainer` |
| `REPO_MISMATCH` | info | repo/homepage links point to code hosts but none matches the package name | `code_hosts` |
| `EMPTY_METADATA` | info | no description and no links | none |
| `REGISTRY_HELD` | info | npm security holding package | none |

**Known gaps:**
- PyPI has no API for account age, so `NEW_PUBLISHER` is npm-only.
- `DESCRIPTION_CLONE` is inactive until a reference set is built (see `next-step.md`).

## run.json
Contains:
- `run_id`, `checked_at`, `started_at`, `finished_at`, `tool_version`, `git_sha`, `seed_version`, `study_start`;
- `names_total`, `records_written`, `parts_written`, `check_errors`, `aborted`;
- `counts_by_ecosystem_state`, `newly_registered`, `needs_review`, `http_requests`, `note`.
