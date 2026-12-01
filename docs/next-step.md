# Next steps (as of 2026-12-01)

## 1. Lab lead: send the access requests
Drafts are in `docs/access-requests.md`. Record the answers in the provenance table in `seeds/README.md`. If a provider forbids even hashed public monitoring, that list is not used.

## 2. Lab lead: finish setting up GitHub
1. Done 2026-12-01: public repo https://github.com/HorkosResearch/slopsquat-watch created and pushed.
2. Add the repository secrets (Settings → Secrets and variables → Actions):
   - `NAME_HASH_KEY` and `SEED_PASSPHRASE`. Generate each with:
     ```
     python -c "import secrets; print(secrets.token_urlsafe(32))"
     ```
     Store both in a password manager. Losing `NAME_HASH_KEY` breaks the link between past and future `name_id`s.
   - `HEALTHCHECKS_URL`: set the check's period to 7 days with a 1-day grace period.
3. Trigger the workflow once by hand (`workflow_dispatch`) to confirm tests, the empty run, the commit and the ping.

## 3. When a list arrives: freeze seed v1
Follow `seeds/README.md`. The freeze time becomes the study start.

## 4. Research decisions pending
- **Which Churilov version is canonical:** 127, 53 or 104. Ask the author.
- **`DESCRIPTION_CLONE` reference set.**
  - Proposed: top 5,000 packages per ecosystem.
  - Candidate sources: hugovk's *top-pypi-packages*, and an npm downloads/dependents ranking. Licences still need checking.
  - Cost: about 10,000 requests, roughly 3 hours at 1 req/s. Built once, frozen as `reference/descriptions-v1.json`.
- **Threshold of `NEW_PACKAGE`** (30 days): fine as a default, but it changes what counts as "new".
- **Manual triage of flagged packages:** whether viewing files in PyPI's web inspector counts as acceptable (no local execution).
- **Our own names from free-tier models:** a later, separate study arm (would become seed v2).
- **Licence for our published data** (e.g. CC BY 4.0).

## 5. Technical follow-ups (Claude)
- PyPI's `releases` key is deprecated. When it disappears, switch release history to the Index API (`/simple/<name>/` with `Accept: application/vnd.pypi.simple.v1+json`). The parser already tolerates a missing key, but `version_count` would then fall to 1.
- npm `maintainer:` search is fuzzy, and counts for common usernames can be inflated. That only ever suppresses `NEW_PUBLISHER`, never invents it. An exact owner-package count would need a different endpoint.
- Consider ETag reuse across runs (would need a small state file). Unnecessary at the current volume.
