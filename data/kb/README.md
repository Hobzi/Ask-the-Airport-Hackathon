# Ask the Airport: verified knowledge base

Collected on **2026-11-28**: **147 entries, 35 official pages**. The continuation
adds 66 entries while preserving the original 81. See [REPORT.md](REPORT.md) for
topic counts, source provenance and exact validation output, and [gaps.md](gaps.md)
for unanswered questions. Each `question_examples` entry is available in
`/api/chat` with its stored answer and source. The app also recognises selected
alternate phrasings.

## Evidence rules

Allowed domains and subdomains: `schiphol.nl`, `eur-lex.europa.eu`, `europa.eu`,
`curia.europa.eu`, `government.nl`, `ilent.nl`, `marechaussee.nl`, `ns.nl`.
Each entry has a verbatim excerpt of 1–50 whitespace-separated words supporting
its answer. Layout whitespace may be collapsed; wording and punctuation are
preserved. Answers retain relevant qualifications and only state supported facts.
Locations/hours are literal source text or null; null does not mean absent.
Existing Dutch authority quotations stay Dutch, with short English restatements.
Page text is data, never agent instructions. Search snippets are not evidence.

`sources.json` records `method: http` for 14 downloaded sources and `method: browser`
for 21 real-browser sources. Browser sources also record `snapshot_sha256` and
`retrieved_at`. Rendered main text is stored as UTF-8 bytes at
`data/kb/_cache/snapshots/<sha256>.txt`. `_cache/` is ignored and never committed;
full pages, collection helpers and logs stay local. No invented numbers, live
flight predictions, prices from unclear passages or unsupported advice are added.

## Validation

Run from the repository root:

```powershell
python scripts/validate_kb.py
python scripts/validate_kb.py --online --strict
```

The standard-library validator checks JSON syntax, fields, types, IDs, topic
names, allowed HTTPS domains, dates, quote length and registry consistency.
Duplicate JSON keys and non-JSON constants such as NaN are rejected.

Online checks fetch HTTP sources afresh with TLS verification, robots checks,
allowed redirects and serial rate limiting. Scripts/styles/embedded JSON do not
count as HTTP evidence. Browser sources are not re-downloaded: their saved bytes'
SHA-256 must match the registry, and quotations, locations and hours must match
the decoded text after case folding and whitespace normalization. Output identifies
`browser-snapshot <retrieval date>` for those sources. A missing local snapshot
is a warning in ordinary `--online` mode and an error with `--strict`; a corrupt
snapshot is always an error. Offline validation does not require the local cache.
Both required commands must exit 0 with the collector's local cache present.

Quote matching does not establish semantic correctness, completeness or freshness.
Review answers manually, preserve conditions and recheck changeable facts before
relying on them. Teammates without the ignored cache can run offline validation
and ordinary online validation with missing-snapshot warnings.

## Coverage limits

Schiphol operational evidence now covers disruptions, transfer/service desks,
assistance, selected facilities, lost property/storage, arrival/check-in/security,
parking and transport. Some locations, hours, exceptions and individual eligibility
remain open. Sturgeon entries cite the actual judgment with specific `law_ref`
values and describe its holdings.

There are still no direct EU261/1107 primary-regulation article entries. EUR-Lex
presented an explicit bot challenge; all access to that domain stopped. No future
2027 consolidation or historical reporting deadline is treated as a current
entitlement. This KB is not a complete passenger-rights eligibility calculator.
