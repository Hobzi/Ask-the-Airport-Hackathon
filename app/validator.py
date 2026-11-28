"""Rejects LLM output that adds or changes facts. Every number/code in the output must exist in the source line."""
import re

TOKEN_RE = re.compile(r"\d+(?:[:.,]\d+)*|\b[A-Z]{2,3}\d{0,4}\b|\b[A-Z]\d{1,3}\b")


def tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(text))


def same_facts(original: str, generated: str) -> bool:
    return tokens(generated) <= tokens(original) and bool(generated.strip())


def check_lines(originals: list[str], generated: list[str]) -> bool:
    return len(originals) == len(generated) and all(same_facts(o, g) for o, g in zip(originals, generated))
