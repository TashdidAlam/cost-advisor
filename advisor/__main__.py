"""python -m advisor collect snapshot.json   (reads AWS, costs about $0.03)
python -m advisor report snapshot.json    (works offline)
python -m advisor report snapshot.json --explain   (asks a model on Amazon Bedrock)
"""

import argparse
import json
from pathlib import Path

from advisor import costs, report, rules
from advisor.explain import CLIENT_CONFIG, explain
from advisor.prices import Prices


def main() -> None:
    parser = argparse.ArgumentParser(prog="advisor")
    parser.add_argument("command", choices=["collect", "report"])
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--explain", action="store_true", help="let a model explain the findings")
    args = parser.parse_args()

    if args.command == "collect":
        import boto3

        from advisor.collect import collect

        snapshot = collect(boto3.Session(), Prices.load().region)
        args.snapshot.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
        return

    prices = Prices.load()
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    result = rules.check(snapshot, prices)
    explanation = None
    if args.explain and result.findings:
        import boto3

        client = boto3.client("bedrock-runtime", region_name=prices.region, config=CLIENT_CONFIG)
        explanation = explain(result.findings, client)
    print(report.write(costs.compare(snapshot), result, prices, explanation), end="")


if __name__ == "__main__":
    main()
