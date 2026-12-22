"""python -m advisor collect snapshot.json   (reads AWS, costs about $0.03)
python -m advisor report snapshot.json    (works offline)
"""

import argparse
import json
from pathlib import Path

from advisor import costs, report, rules
from advisor.prices import Prices


def main() -> None:
    parser = argparse.ArgumentParser(prog="advisor")
    parser.add_argument("command", choices=["collect", "report"])
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()

    if args.command == "collect":
        import boto3

        from advisor.collect import collect

        snapshot = collect(boto3.Session(), Prices.load().region)
        args.snapshot.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
        return

    prices = Prices.load()
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    print(report.write(costs.compare(snapshot), rules.check(snapshot, prices), prices), end="")


if __name__ == "__main__":
    main()
