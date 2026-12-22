"""Hand-written model answers in the format of the Converse API."""

import json

from advisor.rules import Finding
from advisor.sentences import SENTENCES


def content(findings: list[Finding]) -> dict:
    """A correct answer for any list of findings."""
    return {
        "findings": [
            {
                "id": number,
                "explanation": f"You pay for {finding.resource} but nothing uses it.",
                "next_step": SENTENCES[finding.kind].action,
                "check_first": SENTENCES[finding.kind].check_first,
            }
            for number, finding in enumerate(findings, start=1)
        ],
        "start_with": f"Start with {findings[0].resource}, because it costs the most.",
    }


def response(answer: dict | str, stop_reason: str = "end_turn") -> dict:
    text = answer if isinstance(answer, str) else json.dumps(answer)
    thinking = {"reasoningContent": {"reasoningText": {"text": "", "signature": "c2lnbg=="}}}
    return {
        "output": {"message": {"role": "assistant", "content": [thinking, {"text": text}]}},
        "stopReason": stop_reason,
        "usage": {"inputTokens": 1200, "outputTokens": 400, "totalTokens": 1600},
        "metrics": {"latencyMs": 2000},
    }
