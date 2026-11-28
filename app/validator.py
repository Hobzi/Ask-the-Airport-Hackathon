"""Checks that a translated line keeps the literal fact values of the original.

Numbers, times, dates, codes, URLs and currency signs must appear in the
translation exactly as in the original, in the same order. The check
covers literal values only, not the meaning of the words around them.
"""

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
    """Returns the literal values of a line, in order."""
    return TOKEN_RE.findall(text)


def same_facts(original: str, generated: str) -> bool:
    """Whether a non-empty translation keeps all literal values in order."""
    return bool(generated.strip()) and tokens(generated) == tokens(original)


def check_lines(originals: list[str], generated: list[str]) -> bool:
    """Whether every translated line keeps the values of its original."""
    return len(originals) == len(generated) and all(
        same_facts(original, line) for original, line in zip(originals, generated, strict=True)
    )
