import json
from datetime import UTC, datetime

import boto3
import pytest
from moto import mock_aws

from advisor.collect import collect
from advisor.rules import check

REGION = "us-east-1"
NOW = datetime(2027, 1, 11, 3, tzinfo=UTC)
IGNORE = [{"Key": "advisor", "Value": "ignore"}]


class CostExplorer:
    """Two saved pages per query, because moto has no cost data."""

    def __init__(self):
        self.queries = []

    def get_cost_and_usage(self, **query):
        self.queries.append(query)
        first = "NextPageToken" not in query
        page = {
            "ResultsByTime": [
                {
                    "TimePeriod": {"Start": "2027-01-04" if first else "2027-01-05"},
                    "Groups": [
                        {
                            "Keys": ["Amazon Simple Storage Service"],
                            "Metrics": {"UnblendedCost": {"Amount": "0.5", "Unit": "USD"}},
                        }
                    ],
                }
            ]
        }
        return page | {"NextPageToken": "2"} if first else page


class Session:
    def __init__(self):
        self.ce = CostExplorer()

    def client(self, name, **kwargs):
        return self.ce if name == "ce" else boto3.client(name, **kwargs)


@pytest.fixture
def session(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with mock_aws():
        yield Session()


def create_waste() -> dict[str, str]:
    ec2 = boto3.client("ec2", region_name=REGION)
    elb = boto3.client("elbv2", region_name=REGION)
    logs = boto3.client("logs", region_name=REGION)

    zone = f"{REGION}a"
    lost = ec2.create_volume(AvailabilityZone=zone, Size=20, VolumeType="gp2")
    kept = ec2.create_volume(
        AvailabilityZone=zone,
        Size=1,
        VolumeType="gp3",
        TagSpecifications=[{"ResourceType": "volume", "Tags": IGNORE}],
    )
    address = ec2.allocate_address(Domain="vpc")
    vpc = ec2.create_vpc(CidrBlock="10.0.0.0/16")["Vpc"]["VpcId"]
    subnets = [
        ec2.create_subnet(VpcId=vpc, CidrBlock=f"10.0.{n}.0/24", AvailabilityZone=REGION + z)[
            "Subnet"
        ]["SubnetId"]
        for n, z in enumerate("ab")
    ]
    nat = ec2.create_nat_gateway(SubnetId=subnets[0], ConnectivityType="private")
    elb.create_load_balancer(Name="web", Subnets=subnets, Type="application")
    logs.create_log_group(logGroupName="/forever")
    logs.create_log_group(logGroupName="/a-week")
    logs.put_retention_policy(logGroupName="/a-week", retentionInDays=7)
    return {
        "lost": lost["VolumeId"],
        "kept": kept["VolumeId"],
        "address": address["AllocationId"],
        "nat": nat["NatGateway"]["NatGatewayId"],
    }


def test_snapshot_has_the_resources(session, prices):
    ids = create_waste()

    snapshot = collect(session, REGION, NOW)

    volumes = {v["id"]: v for v in snapshot["volumes"]}
    assert volumes[ids["lost"]] == {
        "id": ids["lost"],
        "type": "gp2",
        "size_gb": 20,
        "attached": False,
    }
    assert {"id": ids["address"], "in_use": False} in snapshot["addresses"]
    assert snapshot["nat_gateways"] == [{"id": ids["nat"]}]
    assert snapshot["load_balancers"][0]["id"].startswith("loadbalancer/app/web/")
    assert snapshot["log_groups"] == [
        {"name": "/a-week", "retention_days": 7},
        {"name": "/forever", "retention_days": None},
    ]
    assert snapshot["ignored"] == [f"volume/{ids['kept']}"]

    saved = json.loads(json.dumps(snapshot))
    assert ids["lost"] in {f.resource for f in check(saved, prices).findings}


def test_snapshot_has_no_account_id(session):
    create_waste()

    assert "123456789012" not in json.dumps(collect(session, REGION, NOW))


def test_cost_queries(session):
    snapshot = collect(session, REGION, NOW)

    assert [c["day"] for c in snapshot["costs"]["service"]] == ["2027-01-04", "2027-01-05"]
    assert snapshot["costs"]["service"][0]["usd"] == "0.5"

    query = session.ce.queries[0]
    assert query["TimePeriod"] == {"Start": "2026-12-28", "End": "2027-01-11"}
    assert query["Filter"]["Not"]["Dimensions"]["Values"] == ["Credit", "Refund"]
