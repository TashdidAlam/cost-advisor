import json
from decimal import Decimal
from pathlib import Path

import pytest

from advisor.prices import Prices

SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.fixture
def lab() -> dict:
    return json.loads((SAMPLES / "lab.json").read_text(encoding="utf-8"))


@pytest.fixture
def empty() -> dict:
    return {
        "taken_at": "2027-01-11T03:00:00+00:00",
        "region": "us-east-1",
        "costs": {"service": [], "region": [], "project": []},
        "volumes": [],
        "addresses": [],
        "nat_gateways": [],
        "load_balancers": [],
        "log_groups": [],
        "ignored": [],
    }


@pytest.fixture
def prices() -> Prices:
    """Fixed prices, so a price change at AWS doesn't break the tests."""
    return Prices(
        "us-east-1",
        "2026-12-22",
        {
            "ebs_gp2_gb_month": Decimal("0.10"),
            "ebs_gp3_gb_month": Decimal("0.08"),
            "idle_ipv4_hour": Decimal("0.005"),
            "nat_gateway_hour": Decimal("0.045"),
            "application_load_balancer_hour": Decimal("0.0225"),
        },
    )
