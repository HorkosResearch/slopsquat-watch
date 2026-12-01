# LEARNING.md: concepts to study later

Each entry has a one-line definition and why it matters here. Ordered roughly by how central it is.

## The threat
- **Slopsquatting.** Registering a package name that LLMs hallucinate, so that AI-suggested `pip install x` or `npm install x` pulls the attacker's code. It is the core of this project.
- **Typosquatting.** Registering misspellings of popular packages (`reqeusts`). It is the older cousin of slopsquatting. Registries already block many typos, which is why PyPI rejected 68 of Churilov's names.
- **Dependency confusion.** Tricking a build into pulling a public package instead of a same-named internal one. It is a related supply-chain attack.
- **Software supply-chain attack.** Compromising software through the things it depends on rather than the software itself.
- **Package hallucination.** An LLM recommending a package that doesn't exist. Rates differ by model and language (Spracklen: 5.2% commercial vs 21.7% open-source).

## Registries and packages
- **Registry.** A server that hosts packages: PyPI for Python, npm for JavaScript.
- **Packument.** npm's JSON document describing every version of a package. It has an abbreviated form (smaller, with `hasInstallScript`) and a full form (with `scripts`).
- **npm lifecycle scripts.** Commands in `package.json` that npm runs automatically. `preinstall`, `install` and `postinstall` run when *someone installs your package*, which is the classic malware vector. `prepare` and `test` don't run on registry installs.
- **node-gyp / `gypfile`.** Native addon compilation that runs on install even without an explicit script.
- **sdist vs wheel.**
  - An sdist is a source archive. Installing it runs the package's build code (`setup.py`).
  - A wheel is prebuilt and runs no code at install time.
  - That's why "sdist only" is a weak risk signal.
- **PEP 503 normalisation.** PyPI treats `Foo_Bar`, `foo-bar` and `foo.bar` as the same name.
- **Security holding package.** npm replaces removed malware with a `0.0.1-security` placeholder owned by npm.
- **Quarantine / prohibited names (PyPI).** PyPI can block or hide projects, and its JSON API then answers 404, just like "free".

## Measurement method
- **Longitudinal study.** Measuring the same things repeatedly over time. The value is the time series, which can't be recreated afterwards.
- **Append-only data.** Never edit past records; corrections are new records. It protects the integrity and credibility of the series.
- **Freezing a seed list.** Fixing the watched set at the study start, so changes over time reflect the world, not our list.
- **Survivorship and observation bias.** `first_seen_registered` is when *we* first saw a registration, not when it happened. Use `registry_created_at` for the latter, and know that it can be missing or misleading.
- **False positives and must-not-flag tests.**
  - Flags that fire on benign packages destroy trust in the signal.
  - Tests that a flag *doesn't* fire matter as much as tests that it does.
- **Proxy measure.** Measuring something observable instead of what you want. Example: "maintainer has at most one package" stands in for "new account", because no API gives account age.

## Crypto and privacy
- **Hash vs HMAC.**
  - A plain hash of a short word can be reversed by hashing guesses (a dictionary attack).
  - HMAC mixes in a secret key, so guesses can't be checked without it.
- **Commitment.** Publishing a hash now proves later (once the key is revealed) what you knew and when.
- **Symmetric encryption (gpg, AES-256).** One passphrase encrypts and decrypts. That's how the seed sits safely in a public repo.

## Responsible research
- **Coordinated disclosure.** Telling affected parties (registries, maintainers) privately and giving them time before publishing.
- **Licences.**
  - MIT: permissive licence for code.
  - CC BY 4.0: reuse with attribution, common for data and papers.
  - "By request" data usually comes with terms that override any licence you'd assume.

## Infrastructure
- **GitHub Actions cron.** Scheduled workflows. GitHub disables them after 60 days without repo activity, so we commit every run.
- **GitHub secrets.** Encrypted variables available to workflows, never shown in logs.
- **Dead-man's switch monitoring (healthchecks.io).** The job pings after each run. If the pings stop, you get an alert, so you hear about *silence*, not just errors.
- **Rate limiting, exponential backoff, `Retry-After`.** How a client avoids overloading a server: wait longer after each failure, and obey the server's requested delay.
- **User-Agent.** A header identifying the client. Including contact info lets operators reach you instead of banning you.
- **JSONL.** One JSON object per line, easy to append and stream.
