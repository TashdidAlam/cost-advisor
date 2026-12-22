from decimal import Decimal

from advisor.costs import compare


def row(day: str, name: str, usd: str) -> dict:
    return {"day": day, "name": name, "usd": usd}


def test_weeks_are_split_on_the_right_day(empty):
    empty["costs"]["service"] = [
        row("2026-12-28", "S3", "1"),
        row("2027-01-03", "S3", "2"),
        row("2027-01-04", "S3", "4"),
        row("2027-01-10", "S3", "8"),
    ]

    spending = compare(empty)

    assert (str(spending.first_day), str(spending.last_day)) == ("2027-01-04", "2027-01-10")
    assert (spending.total.before, spending.total.now) == (Decimal(3), Decimal(12))
    assert spending.total.difference == Decimal(9)


def test_new_and_stopped_services_are_both_listed(empty):
    empty["costs"]["service"] = [
        row("2027-01-01", "Stopped", "5"),
        row("2027-01-05", "New", "3"),
    ]

    changes = compare(empty).groups["service"]

    assert [(c.name, c.before, c.now) for c in changes] == [("New", 0, 3), ("Stopped", 5, 0)]


def test_no_costs_give_zero(empty):
    assert compare(empty).total.now == 0
