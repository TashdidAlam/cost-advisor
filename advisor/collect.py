"""Read the account and return one snapshot. Every call here is read-only.

The snapshot holds only the fields the rules need, and no account ID.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

IGNORE_TAG = {"Key": "advisor", "Values": ["ignore"]}

COST_GROUPS = {
    "service": {"Type": "DIMENSION", "Key": "SERVICE"},
    "region": {"Type": "DIMENSION", "Key": "REGION"},
    "project": {"Type": "TAG", "Key": "Project"},
}

# With credits included, the spending looks like $0.
WITHOUT_CREDITS = {
    "Not": {"Dimensions": {"Key": "RECORD_TYPE", "Values": ["Credit", "Refund"]}},
}


def collect(session: Any, region: str, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    ec2 = session.client("ec2", region_name=region)
    return {
        "taken_at": now.isoformat(timespec="seconds"),
        "region": region,
        "costs": _costs(session.client("ce", region_name="us-east-1"), now),
        "volumes": _volumes(ec2),
        "addresses": _addresses(ec2),
        "nat_gateways": _nat_gateways(ec2),
        "load_balancers": _load_balancers(session.client("elbv2", region_name=region)),
        "log_groups": _log_groups(session.client("logs", region_name=region)),
        "ignored": _ignored(session.client("resourcegroupstaggingapi", region_name=region)),
    }


def resource_part(arn: str) -> str:
    """arn:aws:ec2:us-east-1:<account-id>:volume/vol-1 -> volume/vol-1"""
    return arn.split(":", 5)[5]


def _costs(ce: Any, now: datetime) -> dict[str, list[dict]]:
    """Daily costs of the last 14 full days. Each request costs $0.01."""
    end = now.date()
    query = {
        "TimePeriod": {"Start": str(end - timedelta(days=14)), "End": str(end)},
        "Granularity": "DAILY",
        "Metrics": ["UnblendedCost"],
        "Filter": WITHOUT_CREDITS,
    }
    return {name: _daily_costs(ce, query | {"GroupBy": [g]}) for name, g in COST_GROUPS.items()}


def _daily_costs(ce: Any, query: dict) -> list[dict]:
    rows = []
    while True:
        page = ce.get_cost_and_usage(**query)
        rows += [
            {
                "day": day["TimePeriod"]["Start"],
                "name": group["Keys"][0],
                "usd": group["Metrics"]["UnblendedCost"]["Amount"],
            }
            for day in page["ResultsByTime"]
            for group in day["Groups"]
        ]
        if not page.get("NextPageToken"):
            return rows
        query = query | {"NextPageToken": page["NextPageToken"]}


def _pages(client: Any, operation: str, key: str, **kwargs: Any) -> list[dict]:
    pages = client.get_paginator(operation).paginate(**kwargs)
    return [item for page in pages for item in page[key]]


def _volumes(ec2: Any) -> list[dict]:
    return [
        {
            "id": v["VolumeId"],
            "type": v["VolumeType"],
            "size_gb": v["Size"],
            "attached": v["State"] != "available",
        }
        for v in _pages(ec2, "describe_volumes", "Volumes")
    ]


def _addresses(ec2: Any) -> list[dict]:
    return [
        {"id": a["AllocationId"], "in_use": "AssociationId" in a}
        for a in ec2.describe_addresses()["Addresses"]
    ]


def _nat_gateways(ec2: Any) -> list[dict]:
    running = [{"Name": "state", "Values": ["pending", "available"]}]
    gateways = _pages(ec2, "describe_nat_gateways", "NatGateways", Filters=running)
    return [{"id": n["NatGatewayId"]} for n in gateways]


def _load_balancers(elb: Any) -> list[dict]:
    return [
        {
            "id": resource_part(lb["LoadBalancerArn"]),
            "name": lb["LoadBalancerName"],
            "type": lb["Type"],
            "created_at": lb["CreatedTime"].isoformat(),
        }
        for lb in _pages(elb, "describe_load_balancers", "LoadBalancers")
    ]


def _log_groups(logs: Any) -> list[dict]:
    return [
        {"name": g["logGroupName"], "retention_days": g.get("retentionInDays")}
        for g in _pages(logs, "describe_log_groups", "logGroups")
    ]


def _ignored(tagging: Any) -> list[str]:
    tagged = _pages(tagging, "get_resources", "ResourceTagMappingList", TagFilters=[IGNORE_TAG])
    return sorted(resource_part(t["ResourceARN"]) for t in tagged)
