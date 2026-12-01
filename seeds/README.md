# Seeds

No seed version is frozen yet; the weekly workflow records empty runs until `seed-v1` exists.

## Files
- `seed-vN.json.gpg`: the frozen list, encrypted (gpg symmetric, AES-256). Passphrase in the `SEED_PASSPHRASE` secret.
- `seed-vN.manifest.json`: public. Contains:
  - counts per ecosystem and source;
  - source licences;
  - the SHA-256 of the plain text;
  - every `"<ecosystem>:<name_id>"`.
  
  This is our public commitment to exactly which names we watch, without revealing them.

Versions are immutable. `freeze` refuses to overwrite.

## Freezing v1 (lab lead, locally)
1. Put the provided names in `private/seed.csv` (gitignored) with columns `ecosystem,name,source,source_license,date_obtained`. Use `ecosystem` = `pypi` or `npm`, and copy names exactly as provided. Never guess or fill in names.
2. Set the two secrets in your shell (the same values as the GitHub secrets):
   ```powershell
   $env:NAME_HASH_KEY = "<value>"; $env:SEED_PASSPHRASE = "<value>"
   ```
3. Run:
   ```powershell
   $env:PYTHONPATH = "src"; python -m slopsquat_watch freeze --csv private/seed.csv --version v1
   ```
4. Commit `seeds/seed-v1.json.gpg` and `seeds/seed-v1.manifest.json`. The manifest's `frozen_at` becomes the study start.

## Provenance (fill in per source once access is granted)
| source | obtained | from | terms / licence | may publish hashes? | reveal policy |
|---|---|---|---|---|---|
| Spracklen et al. 2025 | — | — | — | — | — |
| Churilov 2026 | — | — | — | — | — |
