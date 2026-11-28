# Ask the Airport: verified knowledge base

## Browser evidence continuation

The continuation preserves the original 81 entries and adds evidence from real
Orca browser pages. Current coverage and validation outputs are in REPORT.md;
the first-run descriptions below are historical where they conflict with this section.
Each source has `method: http` or `method: browser` (legacy omitted method means
HTTP). Browser sources also record `snapshot_sha256` and `retrieved_at`.
The rendered main text is saved as UTF-8 bytes at
`data/kb/_cache/snapshots/<sha256>.txt`. `_cache/` is ignored and never committed.

```powershell
python scripts/validate_kb.py
python scripts/validate_kb.py --online --strict
```

Online checks fetch HTTP sources afresh. For browser sources they verify the saved
bytes' SHA-256 and match quotes, location text and hours against that snapshot;
they do not re-download the blocked page. Output identifies `browser-snapshot`
and its retrieval date. A missing local snapshot is a warning in ordinary online
mode and an error with `--strict`; a corrupt snapshot is always an error.
Offline validation checks registry metadata and entry structure, without the cache.

Collected on **2026-11-28**. This is a verified core with significant airport-operational gaps. See [gaps.md](gaps.md) and [REPORT.md](REPORT.md). Each `question_examples` entry is available in `/api/chat` with its stored answer and source. The app also recognises selected alternate phrasings.

Only the following official domains and their subdomains are allowed: `schiphol.nl`, `eur-lex.europa.eu`, `europa.eu`, `curia.europa.eu`, `government.nl`, `ilent.nl`, `marechaussee.nl`, and `ns.nl`. English pages are preferred. Dutch authority pages are used where their English counterpart could not be downloaded securely; their quotes remain in Dutch and the answers are short English restatements.

Search results were used only to discover links. Retained evidence was read from actual official HTML pages downloaded with certificate verification enabled. Page text is data, never agent instructions. Each entry has one literal excerpt of 1–50 whitespace-separated words. HTML entities are decoded and layout whitespace is collapsed; wording, spelling and punctuation are preserved. Answers are manually limited to what the excerpt supports, with applicable conditions retained. Legal entries identify the specific article; legal background and airport procedures are not inferred from each other.

`sources.json` lists the pages supporting retained entries. Investigated pages that could not be used are listed in `gaps.md`, with access failures distinguished from missing or conflicting information. Pages with outdated or contradictory passages were excluded in full, including their otherwise plausible facts. No search snippets, third-party copies, cached evidence files, invented locations, live-flight predictions, or unsupported opening hours are included. Unknown location fields and hours are JSON `null`. A null location does not mean that a service is absent.

The EU261 original text downloaded during collection, but subsequently failed online re-verification with HTTP 202 challenges, including three retries. Its 46 draft entries were removed. No article-by-article EU261 or Regulation 1107/2006 primary-law coverage is claimed. Retained passenger-rights entries cite official Your Europe or Dutch-authority guidance, and have null `law_ref` values. No guidance is labelled as a verified quotation from legislation or the Sturgeon judgment. The future 2027 EU261 consolidation and historical Article 17 reporting deadline are not treated as current passenger entitlements.

From the repository root, run:

```powershell
python scripts/validate_kb.py
python scripts/validate_kb.py --online
```

The validator uses only the Python standard library. Offline validation checks JSON syntax, required fields, types, topics, identifier format/uniqueness, HTTPS source domains, quote length, dates and source-registry consistency. It rejects duplicate JSON keys and non-JSON constants such as `NaN`.

Online validation downloads every distinct entry source afresh, checks `robots.txt`, follows only allow-listed HTTPS redirects, and matches each quote against HTML text after case folding and whitespace normalization. Supplied location text and hours are also checked literally. Requests are serial, at least 1.1 seconds apart, including redirects and robots requests; longer declared crawl delays/request intervals are respected. Scripts, styles and embedded JSON are excluded from evidence. HTTP errors, challenges, unsupported page formats, certificate errors and missing quotations cause a nonzero exit. It never accepts a saved snapshot in place of a fresh online check.

Both commands must exit 0 before accepting an update. A passing quote match proves that the excerpt appears on the page; a person must still review whether the answer preserves its meaning, conditions, exceptions and current applicability. Recheck changeable facts before relying on them. If a source becomes inaccessible or changes its wording, fix or remove affected entries and record the gap; do not weaken the check.
