"""Find waste in a snapshot. One resource gives at most one finding."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from advisor.prices import Prices

PLATFORM_MAX_AGE = timedelta(hours=8)


@dataclass(frozen=True)
class Finding:
    kind: str
    resource: str
    fact: str
    monthly_usd: Decimal | None


@dataclass(frozen=True)
class Result:
    findings: list[Finding]
    skipped: int

    @property
    def total_usd(self) -> Decimal:
        return sum((f.monthly_usd for f in self.findings if f.monthly_usd), Decimal(0))


def check(snapshot: dict, prices: Prices) -> Result:
    if snapshot["region"] != prices.region:
        raise ValueError(f"Prices are for {prices.region}, resources for {snapshot['region']}")

    ignored = set(snapshot["ignored"])
    found = list(_find(snapshot, prices))
    kept = [finding for key, finding in found if key not in ignored]
    kept.sort(key=lambda f: (-(f.monthly_usd or 0), f.kind, f.resource))
    return Result(kept, skipped=len(found) - len(kept))


def _find(snapshot: dict, prices: Prices) -> Iterator[tuple[str, Finding]]:
    """Yield each finding with the key that the ignore tag uses for its resource."""
    for v in snapshot["volumes"]:
        if finding := _volume(v, prices):
            yield f"volume/{v['id']}", finding

    for a in snapshot["addresses"]:
        if not a["in_use"]:
            price = prices.per_month("idle_ipv4_hour")
            yield (
                f"elastic-ip/{a['id']}",
                Finding("unused_address", a["id"], "It is not connected to anything.", price),
            )

    for n in snapshot["nat_gateways"]:
        price = prices.per_month("nat_gateway_hour")
        yield (
            f"natgateway/{n['id']}",
            Finding("nat_gateway", n["id"], "It is running. Traffic costs extra.", price),
        )

    now = datetime.fromisoformat(snapshot["taken_at"])
    for lb in snapshot["load_balancers"]:
        age = now - datetime.fromisoformat(lb["created_at"])
        if age > PLATFORM_MAX_AGE:
            fact = f"It has been on for {_duration(age)}. Tasks and IP addresses cost extra."
            price = prices.per_month(f"{lb['type']}_load_balancer_hour")
            yield lb["id"], Finding("load_balancer_left_on", lb["name"], fact, price)

    for g in snapshot["log_groups"]:
        if g["retention_days"] is None:
            yield (
                f"log-group:{g['name']}",
                Finding("logs_never_expire", g["name"], "Its logs are kept forever.", None),
            )


def _volume(volume: dict, prices: Prices) -> Finding | None:
    size, kind = volume["size_gb"], volume["type"]
    fact = f"{size} GB, type {kind}."
    price = prices.per_month(f"ebs_{kind}_gb_month", size)
    if not volume["attached"]:
        return Finding("unattached_volume", volume["id"], fact, price)
    if kind == "gp2":
        saving = price - prices.per_month("ebs_gp3_gb_month", size)
        return Finding("old_volume_type", volume["id"], fact, saving)
    return None


def _duration(age: timedelta) -> str:
    hours = int(age.total_seconds() // 3600)
    return f"{hours} hours" if hours < 48 else f"{hours // 24} days"
