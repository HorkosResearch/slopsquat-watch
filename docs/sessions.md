# Session log

## 2026-12-01: Session 1: research, plan, initial build

**Research findings (seed sources):**
- **Spracklen et al., USENIX Security 2025.**
  - The hallucinated-name list is **not public** ("shared responsibly by request to verified researchers").
  - What is public: prompts, code and valid-name lists ([GitHub](https://github.com/Spracks/PackageHallucination), README says MIT; [Zenodo 14676377](https://zenodo.org/records/14676377), CC BY 4.0).
  - Not verified: the GitHub LICENSE file (wouldn't load) and the contents of the 9.9 GB Zenodo zip.
- **Churilov, arXiv 2605.17062** (CC BY 4.0, not peer-reviewed).
  - The list was public 30 Apr to 7 Nov 2026, then **withdrawn** from git history and restricted on Zenodo. It is now available by request.
  - Splits: 127 shared names = 109 PyPI / 18 npm; 53 registrable = 41 / 12.
  - Paper v4 (9 Nov 2026) revises 127 to 104 after revalidation.
  - Repo code is MIT and data CC BY 4.0, but the list itself is not included.
- No names were reconstructed or copied from forks or archives.

**Decisions:**
- *Lab lead:* request access to both lists, keep names private, publish keyed hashes only.
- *Claude, technical:*
  - HMAC-SHA256 ids rather than plain SHA-256, because short plausible names are dictionary-guessable.
  - Maintainer usernames are hashed too, since they could lead back to the package.
  - Seed encrypted with gpg AES-256 in the repo.
  - Two separate secrets (`NAME_HASH_KEY`, `SEED_PASSPHRASE`), so the hash key can be revealed later without exposing other material.
  - Stdlib-only Python 3.12.
  - 1 req/s pacing for both registries.
  - Run aborts after 10 consecutive errors, and every name still gets a record.
  - Empty runs are recorded while no seed is frozen.

**Built:**
- Package `src/slopsquat_watch` (client, parsers, 9 risk flags, append-only storage, seed freeze/verify/reveal, reference builder).
- 63 unit tests, including must-not-flag cases, a plaintext-leak test and a gpg round trip.
- Weekly workflow with healthchecks pings.
- CLAUDE.md, LEARNING.md, docs (schema, ethics, access-request drafts).

**Verified:**
- All 63 tests pass locally (Python 3.12.10, gpg 2.4.9).
- An empty-seed dry run writes `run.json`.
- A live smoke test parsed real metadata for `requests` (PyPI), `left-pad` and `esbuild` (npm) and a random absent name, in 6 requests:
  - `esbuild` correctly triggers `NPM_INSTALL_SCRIPT` (a legitimate postinstall, which shows flags are prompts for review, not verdicts);
  - the others are clean.

**Published:** the lab lead approved, and the public repo https://github.com/HorkosResearch/slopsquat-watch was created and `main` pushed. The `weekly-check` workflow is registered.

**Not done:**
- Repository secrets not yet added.
- Workflow not yet run on GitHub.
- No seed list.
- No reference set for `DESCRIPTION_CLONE`.
