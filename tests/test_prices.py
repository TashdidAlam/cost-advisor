from decimal import Decimal

from advisor.prices import Prices


def test_price_file_has_a_price_for_every_rule():
    prices = Prices.load()

    assert prices.region == "us-east-1"
    assert set(prices.usd) == {
        "ebs_gp2_gb_month",
        "ebs_gp3_gb_month",
        "idle_ipv4_hour",
        "nat_gateway_hour",
        "application_load_balancer_hour",
        "network_load_balancer_hour",
    }
    assert all(price > 0 for price in prices.usd.values())


def test_hourly_prices_become_monthly(prices):
    assert prices.per_month("idle_ipv4_hour") == Decimal("3.65")
    assert prices.per_month("ebs_gp2_gb_month", 20) == Decimal("2.00")
    assert prices.per_month("unknown") is None
