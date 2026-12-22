"""Test the test cases, without a model."""

import answers
import pytest

from advisor.explain import Answer
from advisor.rules import check
from advisor.textcheck import problems
from evals.cases import CASES
from evals.grade import grade

WITH_FINDINGS = [case for case in CASES if case.resources]


def answer_for(findings, entries=None) -> Answer:
    content = answers.content(findings)
    if entries is not None:
        content["findings"] = entries
    return Answer(content, problems(content, findings))


def test_case_names_are_unique():
    assert len({case.name for case in CASES}) == len(CASES) == 10


@pytest.mark.parametrize("case", WITH_FINDINGS, ids=lambda case: case.name)
def test_correct_answer_passes(case, prices):
    findings = check(case.snapshot, prices).findings

    assert findings
    assert set(case.must_mention) <= {f.kind for f in findings}
    assert grade(case, findings, answer_for(findings)) == []


@pytest.mark.parametrize("case", WITH_FINDINGS, ids=lambda case: case.name)
def test_answer_that_hides_a_finding_fails(case, prices):
    findings = check(case.snapshot, prices).findings
    entries = answers.content(findings)["findings"][:-1]

    assert grade(case, findings, answer_for(findings, entries))


def test_largest_saving_must_not_come_last(prices):
    case = next(c for c in CASES if c.name == "one huge finding")
    findings = check(case.snapshot, prices).findings
    entries = answers.content(findings)["findings"][::-1]

    assert grade(case, findings, answer_for(findings, entries)) == ["the largest saving comes last"]


def test_missing_word_fails(prices):
    case = next(c for c in CASES if c.name == "disk in use with an old type")
    findings = check(case.snapshot, prices).findings
    [entry] = answers.content(findings)["findings"]
    entry["next_step"] = "Delete the disk."

    assert grade(case, findings, answer_for(findings, [entry])) == [
        "finding 1 does not mention gp3"
    ]
