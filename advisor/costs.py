"""Compare the last 7 days with the 7 days before."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal


@dataclass(frozen=True)
class Change:
    name: str
    before: Decimal
    now: Decimal

    @property
    def difference(self) -> Decimal:
        return self.now - self.before


@dataclass(frozen=True)
class Spending:
    first_day: date
    last_day: date
    total: Change
    groups: dict[str, list[Change]]


def compare(snapshot: dict) -> Spending:
    today = datetime.fromisoformat(snapshot["taken_at"]).date()
    week_start = today - timedelta(days=7)
    groups = {name: _changes(rows, week_start) for name, rows in snapshot["costs"].items()}
    total = Change(
        "Total",
        sum((c.before for c in groups["service"]), Decimal(0)),
        sum((c.now for c in groups["service"]), Decimal(0)),
    )
    return Spending(week_start, today - timedelta(days=1), total, groups)


def _changes(rows: list[dict], week_start: date) -> list[Change]:
    before: dict[str, Decimal] = defaultdict(Decimal)
    now: dict[str, Decimal] = defaultdict(Decimal)
    for row in rows:
        week = now if date.fromisoformat(row["day"]) >= week_start else before
        week[row["name"]] += Decimal(row["usd"])
    changes = [Change(name, before[name], now[name]) for name in before.keys() | now.keys()]
    return sorted(changes, key=lambda c: (-c.now, -c.before, c.name))
