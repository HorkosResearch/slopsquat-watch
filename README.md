# slopsquat-watch

A Horkos Research longitudinal study. Every week it checks whether package names that AI models hallucinate have been registered on **PyPI** and **npm**, and whether newly registered ones show risk signals in their registry metadata.

*Slopsquatting* means registering a package name an LLM invented, so that AI-suggested installs pull the attacker's code.

- **Metadata only.** We never install, download-and-run or import any package, and we never register any of these names.
- **Names stay private.** The seed list comes from researchers who withheld it to avoid handing attackers a target list. It is stored encrypted, and public data uses keyed hashes (`name_id`). See [docs/ethics.md](docs/ethics.md).
- **Append-only.** Weekly records go in `data/runs/`. Schema: [docs/schema.md](docs/schema.md).

Run the tests:
```
PYTHONPATH=src python -m unittest discover -s tests -t .
```

Contact: researchhorkos@gmail.com
