"""python -m evals   (asks the real model once per case, needs an AWS login)

Every answer counts, also the ones that a second attempt would repair in production.
"""

import sys

import boto3
from botocore.exceptions import ClientError

from advisor.explain import CLIENT_CONFIG, MODEL_ID, ask
from advisor.prices import Prices
from advisor.rules import check
from evals.cases import CASES
from evals.grade import grade


def main() -> None:
    prices = Prices.load()
    client = boto3.client("bedrock-runtime", region_name=prices.region, config=CLIENT_CONFIG)
    failed = 0

    print(f"Model: {MODEL_ID}\n")
    print("| Case | Findings | Tokens in | Tokens out | Result |")
    print("|---|---|---|---|---|")
    for case in CASES:
        findings = check(case.snapshot, prices).findings
        if not findings:
            print(f"| {case.name} | 0 | 0 | 0 | pass, no request needed |")
            continue
        try:
            answer = ask(findings, client)
        except ClientError as error:
            sys.exit(f"\nStopped, no result: {error}")
        wrong = grade(case, findings, answer)
        failed += bool(wrong)
        result = "; ".join(wrong) or "pass"
        tokens = f"{answer.input_tokens} | {answer.output_tokens}"
        print(f"| {case.name} | {len(findings)} | {tokens} | {result} |")

    print(f"\n{len(CASES) - failed} of {len(CASES)} passed")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
