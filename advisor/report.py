"""Write the plain text report with fixed sentences, without a model."""

from decimal import Decimal

from advisor.costs import Change, Spending
from advisor.prices import Prices, cents
from advisor.rules import Finding, Result

TOP = 5

# kind: (title, what to do, what to check first)
SENTENCES = {
    "unattached_volume": (
        "Unattached disk",
        "Delete the disk.",
        "Do you still need the data? If so, take a snapshot first.",
    ),
    "old_volume_type": (
        "Disk with the old type gp2",
        "Change the type to gp3. The amount is the difference in price.",
        "Does the disk need more speed than gp3 includes?",
    ),
    "unused_address": (
        "Unused public IP address",
        "Release the address.",
        "Is the address written down in a DNS record or a firewall? You can't get it back.",
    ),
    "nat_gateway": (
        "NAT gateway",
        "Delete it. This project uses public subnets and gateway endpoints instead.",
        "Does a private subnet still send traffic through it?",
    ),
    "load_balancer_left_on": (
        "Load balancer left on",
        "Destroy the layer it belongs to, not only the load balancer.",
        "Is anybody working with it right now?",
    ),
    "logs_never_expire": (
        "Logs that never expire",
        "Set a retention time, for example 30 days.",
        "Do you have to keep these logs for longer?",
    ),
}


def write(spending: Spending, result: Result, prices: Prices) -> str:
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
    for number, finding in enumerate(result.findings, start=1):
        lines += _finding(number, finding)

    lines += ["", "ABOUT THIS REPORT"]
    if result.skipped:
        lines.append(f"- Skipped because of the tag advisor=ignore: {result.skipped}")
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


def _finding(number: int, finding: Finding) -> list[str]:
    title, action, check_first = SENTENCES[finding.kind]
    amount = "no amount" if finding.monthly_usd is None else f"{usd(finding.monthly_usd)} per month"
    return [
        "",
        f"{number}. {title} {finding.resource}: {amount}",
        f"   {finding.fact}",
        f"   What to do: {action}",
        f"   Check first: {check_first}",
    ]
