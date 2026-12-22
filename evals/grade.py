"""Grade one answer: the check used in production, plus what matters only for quality."""

from advisor.explain import Answer
from advisor.rules import Finding
from evals.cases import Case


def grade(case: Case, findings: list[Finding], answer: Answer) -> list[str]:
    """Return what is wrong. An empty list is a pass."""
    if answer.problems:
        return answer.problems

    wrong = []
    entries = answer.content["findings"]
    # The findings are sorted by saving, so number 1 has the largest.
    if len(entries) > 1 and findings[0].monthly_usd and entries[-1]["id"] == 1:
        wrong.append("the largest saving comes last")

    for entry in entries:
        kind = findings[entry["id"] - 1].kind
        words = case.must_mention.get(kind, ())
        text = f"{entry['explanation']} {entry['next_step']}".lower()
        if words and not any(word in text for word in words):
            wrong.append(f"finding {entry['id']} does not mention {' or '.join(words)}")
    return wrong
