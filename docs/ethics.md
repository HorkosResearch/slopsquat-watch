# Ethics and disclosure policy

## What we never do
- **Never register** any monitored name on any registry, not even "defensively". We would distort the very measurement we are taking. Defensive holding is the registries' job.
- **Never install, download-and-run, import or execute** a monitored package. The tool reads registry metadata JSON only and never fetches package files.
- **Never publish seed names in plain text** while they are unregistered.
  - The lists come from researchers who withheld them (coordinated disclosure: tell the affected parties privately first, publish later).
  - Publishing them would hand attackers a target list.
  - Public data carries keyed hashes only.
- **Never reconstruct, guess or invent names**. Never use copies of lists their authors withdrew (forks, mirrors, web archives).
- **Never publish maintainer usernames or emails.** They are hashed, and emails are never stored (PyPI Acceptable Use Policy: personal data only for its authorised purpose).

## Respecting the registries
- Metadata endpoints only, one request at a time, at most one per second.
- Exponential backoff, and `Retry-After` is honoured.
- The run aborts after 10 consecutive errors.
- User-Agent: `slopsquat-watch/<version> (+https://github.com/horkosresearch/slopsquat-watch; researchhorkos@gmail.com)`.
- Basis:
  - [npm crawler policy](https://docs.npmjs.com/policies/crawlers): at most 1 req/s.
  - [PyPI API docs](https://docs.pypi.org/api/): serial requests, identify yourself.
  - [PyPI AUP](https://policies.python.org/pypi.org/Acceptable-Use-Policy/).
- We respond promptly to complaints and opt-out requests at researchhorkos@gmail.com.

## When a package looks malicious
1. **Triage (human).**
   - A flag is a reason to look, not a verdict.
   - Confirming maliciousness requires reading the package's code without running it. Whether and how we do that (e.g. viewing files in PyPI's web-based inspector, which runs nothing locally) is a lab-lead decision, recorded per case.
2. **Report first, through the official channel.**
   - **PyPI:** log in, open the project page, and use "Report project as malware" in the sidebar ([pypi.org/security](https://pypi.org/security/)).
   - **npm:** use "Report malware" on the package page ([npm docs](https://docs.npmjs.com/reporting-malware-in-an-npm-package)).
   - Record the report date and reference in a private case log.
3. **Then, and only then, publish anything** about that package, and only after the registry has acted or a reasonable period (default 30 days) has passed without a response.
4. **Notify the source researchers** if a name from their list is involved, as their access terms require.

## Seed-list access terms
Lists obtained by request are used only as the providers agree. Before freezing a seed version, the provider's terms (use, hashing, publication and reveal policy) are recorded in `seeds/` provenance notes. If terms forbid automated public monitoring even in hashed form, the names are not used.

## Revealing names later
The decision is the lab lead's and the source authors'. It is likely to happen after the registries have blocked the names or a study is published. Revealing means publishing the seed and `NAME_HASH_KEY`, which lets anyone verify every published `name_id` after the fact.
