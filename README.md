# cost-advisor

Finds AWS resources that cost money without being used, and explains them in a report. It never changes anything in the account.

It checks the setup of [platform-infra](https://github.com/TashdidAlam/platform-infra) and [platform-app](https://github.com/TashdidAlam/platform-app).

**Status:** finished as a command line tool. The rules and the report work on a real AWS account. The explanations by Claude on Amazon Bedrock are built and tested with hand-written answers, but have never run with the real model, because AWS did not approve Bedrock access for this account. The report uses its fixed sentences instead. A weekly run in AWS Lambda was planned and is not built.

## How it works

```mermaid
flowchart LR
  A["AWS<br/>costs, resources"] --> F["Fixed rules<br/>find waste, calculate"] --> S["Standard<br/>sentences"] --> R["Report"]
  F -.-> E["Claude explains<br/>never run live"] -.-> C["Text check"] -.-> R
  E -. "call fails" .-> S
  C -. "rejected twice" .-> S
```

Dashed = the optional AI step. More detailed versions, with the pull request checks, are in [docs/architecture-icons.drawio](docs/architecture-icons.drawio) (icons) and [docs/architecture.drawio](docs/architecture.drawio) (text boxes). Open the files in [draw.io](https://app.diagrams.net).

1. **Collect** the costs of the last 14 days and the resources that exist now. All calls are read-only.
2. **Find** the waste with fixed rules in Python.
3. **Calculate** the savings from a dated price file.
4. **Explain** the findings with Claude Haiku 5.5 on Amazon Bedrock. This step is optional.
5. **Check** the model's text.
6. **Write** the report.

## Why the model can't invent savings

- It never sees an amount, and its answer has no field for one. The program adds the amounts.
- It must explain every finding exactly once, so it can't hide or add one.
- Its text is rejected if it contains money, a number that is not in the finding, an unknown resource ID or log group, or a link.
- After a rejected answer it gets one more attempt. If that fails too, or Bedrock can't be used, the report uses fixed sentences and says why.

The check can't prove that a sentence is true. That is what the [test cases](evals/cases.py) are for.

## What it finds

| Finding | How it knows | Saving |
|---|---|---|
| Unattached disk | The EBS volume is not in use | Price of the disk |
| Old disk type | An attached volume has the type gp2 | Difference between gp2 and gp3 |
| Unused public IP address | The Elastic IP has no association | Price of the address |
| NAT gateway | It exists; this setup doesn't use one | Hourly price, without traffic |
| Load balancer left on | It is older than 8 hours | Hourly price, without traffic |
| Logs that never expire | The log group has no retention time | No amount |

Each resource is counted once. To skip a resource, give it the tag `advisor` with the value `ignore`; the report says how many were skipped.

## Run it

You need [uv](https://docs.astral.sh/uv/). The sample works without an AWS account:

```sh
uv run python -m advisor report samples/lab.json
```

The result is in [samples/lab-report.txt](samples/lab-report.txt). The IDs in the sample are made up.

With an AWS login, check your own account in `us-east-1`. This makes 3 requests to Cost Explorer, which cost $0.01 each:

```sh
uv run python -m advisor collect snapshot.json
uv run python -m advisor report snapshot.json
```

Add `--explain` to let the model explain the findings. This needs access to Claude Haiku 5.5 in Amazon Bedrock.

A snapshot holds resource IDs and spending, so Git ignores `snapshot*.json`.

## Run the tests

```sh
uv run pytest
```

They use saved cost data, hand-written model answers and [moto](https://docs.getmoto.org/), so they need no AWS account.

There are also 10 made-up accounts to test the real model. They have not been run yet, because they need access to Claude Haiku 5.5 in Amazon Bedrock:

```sh
uv run python -m evals
```

To update the prices from the AWS Price List, run `scripts/refresh_prices.py` with an AWS login:

```sh
uv run python -m scripts.refresh_prices
```

## Pull request checks

| Check | Tool | Blocks the merge on |
|---|---|---|
| Unit tests and lint | pytest, Ruff | Any failure |
| Code scan | CodeQL | High or critical security alerts, or errors |
| Secret scan | Gitleaks | Any secret in the Git history |
| Dependency review | GitHub dependency review | A new dependency with a moderate or worse vulnerability |

[Pull request 1](https://github.com/TashdidAlam/cost-advisor/pull/1) ignores the `advisor` tag on purpose. The unit tests stop it, and it was closed without merging.

The merge rules are in [.github/rulesets/main.json](.github/rulesets/main.json). Actions are pinned to a commit SHA, and Dependabot proposes the updates.
