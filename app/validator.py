"""Check that each translated line preserves the source's literal fact values."""

import re

TOKEN_RE = re.compile(
    r"""
    \b(?i:https?://|www\.)[^\s<>]+(?<![.,;:!?])                # URLs
    | \b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?
      (?:Z|[+-]\d{2}:?\d{2})?\b                              # ISO timestamps
    | \b(?:[A-Z]{1,4}|\d[A-Z])\d{1,4}[A-Z]?\b                # flight, gate and regulation IDs
    | \b[A-Z]{2,4}\b                                         # airport, status and currency codes
    | [+−-]?\d+(?:[:.,/\-–−]\d+)*                            # numbers, times, dates and ranges
    | [€$£]
    """,
    re.VERBOSE,
)


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


def same_facts(original: str, generated: str) -> bool:
    return bool(generated.strip()) and tokens(generated) == tokens(original)


def check_lines(originals: list[str], generated: list[str]) -> bool:
    return len(originals) == len(generated) and all(
        same_facts(o, g) for o, g in zip(originals, generated)
    )
