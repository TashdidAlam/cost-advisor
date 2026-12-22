"""Update advisor/prices.json from the AWS Price List. Needs an AWS login."""

import json
from datetime import UTC, datetime

import boto3

from advisor.prices import PRICE_FILE

REGION = "us-east-1"

# name in prices.json: (service code, filters that match exactly one product)
PRODUCTS = {
    "ebs_gp2_gb_month": ("AmazonEC2", {"usagetype": "EBS:VolumeUsage.gp2"}),
    "ebs_gp3_gb_month": ("AmazonEC2", {"usagetype": "EBS:VolumeUsage.gp3"}),
    "idle_ipv4_hour": ("AmazonVPC", {"usagetype": "USE1-PublicIPv4:IdleAddress"}),
    "nat_gateway_hour": (
        "AmazonEC2",
        {"usagetype": "NatGateway-Hours", "operation": "NatGateway"},
    ),
    "application_load_balancer_hour": (
        "AWSELB",
        {"usagetype": "LoadBalancerUsage", "operation": "LoadBalancing:Application"},
    ),
    "network_load_balancer_hour": (
        "AWSELB",
        {"usagetype": "LoadBalancerUsage", "operation": "LoadBalancing:Network"},
    ),
}


def price(client, service: str, filters: dict[str, str]) -> str:
    fields = {"regionCode": REGION} | filters
    products = client.get_products(
        ServiceCode=service,
        Filters=[{"Type": "TERM_MATCH", "Field": f, "Value": v} for f, v in fields.items()],
    )["PriceList"]
    amounts = {
        dimension["pricePerUnit"]["USD"]
        for product in products
        for term in json.loads(product)["terms"]["OnDemand"].values()
        for dimension in term["priceDimensions"].values()
    }
    if len(amounts) != 1:
        raise SystemExit(f"Expected one price for {filters}, got {sorted(amounts)}")
    return f"{float(amounts.pop()):g}"


def main() -> None:
    client = boto3.client("pricing", region_name="us-east-1")
    data = {
        "region": REGION,
        "as_of": str(datetime.now(UTC).date()),
        "usd": {name: price(client, *product) for name, product in PRODUCTS.items()},
    }
    PRICE_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
