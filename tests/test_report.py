from decimal import Decimal

import pytest
from conftest import SAMPLES

from advisor import costs, report, rules
from advisor.sentences import SENTENCES


def write(snapshot: dict, prices) -> str:
    return report.write(costs.compare(snapshot), rules.check(snapshot, prices), prices)


def test_lab_report_matches_the_saved_one(lab, prices):
    assert write(lab, prices) == (SAMPLES / "lab-report.txt").read_text(encoding="utf-8")


def test_empty_account(empty, prices):
    text = write(empty, prices)

    assert "Last 7 days: $0.00 (about the same as the 7 days before)" in text
    assert "Nothing found." in text
    assert "Skipped" not in text


def test_long_lists_are_cut(empty, prices):
    empty["costs"]["service"] = [
        {"day": "2027-01-05", "name": f"Service {n}", "usd": str(n)} for n in range(1, 8)
    ]

    text = write(empty, prices)

    assert "- Service 7: $7.00" in text
    assert "Service 2:" not in text
    assert "- 2 more: $3.00" in text


@pytest.mark.parametrize(
    ("amount", "text"),
    [("0", "$0.00"), ("0.004", "less than $0.01"), ("0.015", "$0.02"), ("1234.5", "$1,234.50")],
)
def test_usd(amount, text):
    assert report.usd(Decimal(amount)) == text


def test_every_rule_has_sentences(empty, prices):
    empty |= {
        "volumes": [
            {"id": "vol-1", "type": "gp2", "size_gb": 1, "attached": True},
            {"id": "vol-2", "type": "gp2", "size_gb": 1, "attached": False},
        ],
        "addresses": [{"id": "eipalloc-1", "in_use": False}],
        "nat_gateways": [{"id": "nat-1"}],
        "load_balancers": [
            {
                "id": "loadbalancer/app/web/1",
                "name": "web",
                "type": "application",
                "created_at": "2027-01-01T00:00:00+00:00",
            }
        ],
        "log_groups": [{"name": "/app", "retention_days": None}],
    }

    assert {f.kind for f in rules.check(empty, prices).findings} == set(SENTENCES)
    assert "6. " in write(empty, prices)
