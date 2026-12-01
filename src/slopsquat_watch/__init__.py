"""slopsquat-watch: longitudinal monitoring of LLM-hallucinated package names on PyPI and npm.

Metadata only. This package never downloads, installs, imports or executes any
monitored package.
"""

__version__ = "0.1.0"

# Bump when the JSONL record layout changes; document the change in docs/schema.md.
SCHEMA_VERSION = 1

CONTACT_EMAIL = "researchhorkos@gmail.com"
REPO_URL = "https://github.com/horkosresearch/slopsquat-watch"
USER_AGENT = f"slopsquat-watch/{__version__} (+{REPO_URL}; {CONTACT_EMAIL})"
