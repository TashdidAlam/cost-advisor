"""Write the plain text report. Findings and amounts always come from the rules."""

from decimal import Decimal

from advisor.costs import Change, Spending
from advisor.explain import Explanation
from advisor.prices import Prices, cents
from advisor.rules import Finding, Result
from advisor.sentences import SENTENCES

TOP = 5


def write(
    spending: Spending,
    result: Result,
    prices: Prices,
    explanation: Explanation | None = None,
) -> str:
    content = explanation.content if explanation else None
    lines = [
        f"AWS cost report, {spending.first_day} to {spending.last_day}",
        "",
        "WHAT YOU SPENT",
        f"Last 7 days: {usd(spending.total.now)} ({_versus(spending.total)})",
    ]
    for name, title in (("service", "service"), ("region", "region"), ("project", "project")):
        lines += _group(title, spending.groups[name])

    lines += ["", "WHAT YOU PAY FOR WITHOUT USING IT"]
    if result.findings:
        lines.append(f"Possible saving: {usd(result.total_usd)} per month")
    else:
        lines.append("Nothing found.")
    if content:
        lines += ["", f"Where to start: {_one_line(content['start_with'])}"]
        for number, entry in enumerate(content["findings"], start=1):
            lines += _finding(number, result.findings[entry["id"] - 1], entry)
    else:
        for number, finding in enumerate(result.findings, start=1):
            lines += _finding(number, finding)

    lines += ["", "ABOUT THIS REPORT"]
    if result.skipped:
        lines.append(f"- Skipped because of the tag advisor=ignore: {result.skipped}")
    if content:
        lines.append("- An AI model wrote the explanations. Fixed rules found the waste.")
    elif explanation:
        lines.append(f"- Standard sentences, no AI text. Reason: {explanation.failure}.")
    lines += [
        f"- Resources were checked in {prices.region} only. The spending covers all regions.",
        "- Credits and refunds are left out of the spending.",
        f"- Savings use list prices from {prices.as_of}, for a full month.",
        "- Unused does not mean not needed. Check before you delete.",
    ]
    return "\n".join(lines) + "\n"


def usd(amount: Decimal) -> str:
    if 0 < amount < Decimal("0.01"):
        return "less than $0.01"
    return f"${cents(amount):,}"


def _versus(change: Change) -> str:
    difference = cents(change.difference)
    if difference == 0:
        return "about the same as the 7 days before"
    direction = "more" if difference > 0 else "less"
    return f"{usd(abs(difference))} {direction} than the 7 days before"


def _group(title: str, changes: list[Change]) -> list[str]:
    visible = [c for c in changes if c.now > 0 or cents(c.before) > 0]
    if not visible:
        return []
    lines = ["", f"By {title}:"]
    lines += [f"- {_label(c.name)}: {usd(c.now)} ({_versus(c)})" for c in visible[:TOP]]
    if rest := visible[TOP:]:
        lines.append(f"- {len(rest)} more: {usd(sum((c.now for c in rest), Decimal(0)))}")
    return lines


def _label(name: str) -> str:
    """Cost Explorer returns tag groups as Project$value."""
    return name.removeprefix("Project$") or "no project tag"


def _finding(number: int, finding: Finding, entry: dict | None = None) -> list[str]:
    sentences = SENTENCES[finding.kind]
    amount = "no amount" if finding.monthly_usd is None else f"{usd(finding.monthly_usd)} per month"
    lines = [
        "",
        f"{number}. {sentences.title} {finding.resource}: {amount}",
        f"   {finding.fact}",
    ]
    if entry:
        lines.append(f"   Why: {_one_line(entry['explanation'])}")
    action = _one_line(entry["next_step"]) if entry else sentences.action
    check_first = _one_line(entry["check_first"]) if entry else sentences.check_first
    return [*lines, f"   What to do: {action}", f"   Check first: {check_first}"]


def _one_line(text: str) -> str:
    return " ".join(text.split())
