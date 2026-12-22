"""Prices come from a dated file, so the same snapshot always gives the same amounts."""

import json
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

PRICE_FILE = Path(__file__).with_name("prices.json")
HOURS_PER_MONTH = 730


@dataclass(frozen=True)
class Prices:
    region: str
    as_of: str
    usd: dict[str, Decimal]

    @classmethod
    def load(cls, path: Path = PRICE_FILE) -> Prices:
        data = json.loads(path.read_text(encoding="utf-8"))
        usd = {name: Decimal(price) for name, price in data["usd"].items()}
        return cls(data["region"], data["as_of"], usd)

    def per_month(self, name: str, amount: int = 1) -> Decimal | None:
        """Monthly price, or None if the file has no price for it."""
        price = self.usd.get(name)
        if price is None:
            return None
        if name.endswith("_hour"):
            price *= HOURS_PER_MONTH
        return cents(price * amount)


def cents(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), ROUND_HALF_UP)
