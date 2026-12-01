# Seed-list access requests (drafts: the lab lead sends these, not Claude)

Status on 2026-12-01: neither list is public.
- **Spracklen et al.:** the README says the hallucinated-name master list is shared "by request to verified researchers". The contact route is in the [repo README](https://github.com/Spracks/PackageHallucination).
- **Churilov:** the list was public from 30 Apr to 7 Nov 2026, then withdrawn. Access is by request via the email on the [Zenodo record](https://zenodo.org/doi/10.5281/zenodo.19859120). Note that paper v4 (9 Nov 2026) revised the 127-name intersection to 104.

Questions each request must get answered, since they decide how we may use the list:
1. May we use the list for automated weekly registry monitoring?
2. May we publish keyed hashes (HMAC) of the names plus per-name registry status, with names revealed only later?
3. Under what conditions, if any, may names be revealed (after registry action, after your publication, never)?
4. What licence or terms apply, and how should we cite you?
5. (Churilov) Which version do you consider canonical: the original 127, the 53 still registrable in spring 2026, or the v4 104?

---

### Draft 1: Spracklen et al.

Subject: Research access request: hallucinated package name list (USENIX Security 2025)

Dear Dr. Spracklen and co-authors,

I run Horkos Research, a small lab that studies the security of AI agents. We are building slopsquat-watch, a weekly, metadata-only monitor of whether LLM-hallucinated package names get registered on PyPI and npm, and whether the new packages show risk signals such as install scripts. The monitor never installs or runs packages, and we never register names ourselves.

We would like to request access to your master list of hallucinated package names for this purpose. We would keep the names private: the list would be stored encrypted, and our public data would carry only keyed hashes until you and we agree that names can be revealed. Any package we believe is malicious is reported to PyPI or npm security before we publish anything.

Could you tell us whether this use is acceptable, which terms or licence apply, how you would like to be cited, and whether you have a preferred policy on eventually revealing names?

Thank you for the paper and for handling the disclosure so carefully.

Best regards,
[Name], Horkos Research
researchhorkos@gmail.com, https://github.com/horkosresearch

---

### Draft 2: Aleksandr Churilov

Subject: Research access request: shared hallucinated package names (arXiv 2605.17062)

Dear Mr. Churilov,

I run Horkos Research, a small AI-agent security lab. We are building slopsquat-watch, a weekly, metadata-only monitor of whether LLM-hallucinated package names become registered on PyPI or npm and whether those packages show risk signals. It never installs or runs packages, and we never register names ourselves.

We would like to request access to your list of names shared across the five models. We would store the list encrypted and publish only keyed hashes with per-name registry status until you agree names can be revealed. Any package we consider malicious goes to PyPI or npm security first.

Could you tell us:
- whether this use is acceptable, and under which terms;
- which version of the list you consider canonical (127, 53, or the v4 revalidation of 104);
- how you would like to be cited?

Thank you for the replication and the disclosure work.

Best regards,
[Name], Horkos Research
researchhorkos@gmail.com, https://github.com/horkosresearch
