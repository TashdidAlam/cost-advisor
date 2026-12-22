"""Decide whether the model's text may go into a report.

This can't prove that a text is true. It stops invented amounts, numbers, resource IDs and
links, which are the mistakes that would do harm.
"""

import re

from advisor.rules import Finding
from advisor.sentences import SENTENCES

MAX_LENGTH = 500
FIELDS = ("explanation", "next_step", "check_first")

MONEY = re.compile(r"[$€£¥]|\b(?:usd|eur|dollars?|euros?|cents?)\b", re.IGNORECASE)
LINK = re.compile(r"https?:|www\.", re.IGNORECASE)
# Digits inside a word, such as gp3 or us-east-1, are not numbers.
NUMBER = re.compile(r"(?<![\w.,-])\d+(?:[.,]\d+)*")
# ARNs, IDs such as vol-0123456789abcdef0, and log group paths.
RESOURCE = re.compile(r"\barn:\S+|\b[a-z]{1,12}-[0-9a-f]{8,}\b|(?<![\w/])/[\w.#/-]*\w")


def problems(content: dict, findings: list[Finding]) -> list[str]:
    """Return what is wrong with the answer. An empty list means that it can be used."""
    numbers = [entry["id"] for entry in content["findings"]]
    if sorted(numbers) != list(range(1, len(findings) + 1)):
        return ["not every finding is explained exactly once"]

    found = []
    for entry in content["findings"]:
        finding = findings[entry["id"] - 1]
        for field in FIELDS:
            where = f"{field} of finding {entry['id']}"
            found += [f"{where} {p}" for p in _text_problems(entry[field], [finding])]
    found += [f"start_with {p}" for p in _text_problems(content["start_with"], findings)]
    return found


def _text_problems(text: str, findings: list[Finding]) -> list[str]:
    if not text.strip():
        return ["is empty"]

    known_numbers: set[str] = set()
    rest = text
    for finding in findings:
        rest = _without_name(rest, finding.resource)
        sentences = SENTENCES[finding.kind]
        known = f"{finding.fact} {sentences.action} {sentences.check_first}"
        known_numbers.update(NUMBER.findall(known))

    checks = {
        "is too long": len(text) > MAX_LENGTH,
        "mentions money": MONEY.search(rest),
        "contains a link": LINK.search(rest),
        "names an unknown resource": RESOURCE.search(rest),
        "uses a number that is not in the finding": set(NUMBER.findall(rest)) - known_numbers,
    }
    return [problem for problem, failed in checks.items() if failed]


def _without_name(text: str, name: str) -> str:
    """Remove a name, but not where it is only the start or end of a longer one."""
    return re.sub(rf"(?<![\w/-]){re.escape(name)}(?![\w/-])", " ", text)
