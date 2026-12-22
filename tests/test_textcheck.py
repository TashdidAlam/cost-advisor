import answers
import pytest

from advisor.rules import check
from advisor.textcheck import problems


@pytest.fixture
def findings(lab, prices):
    """1: address, 2: disk of 20 GB, 3: log group."""
    return check(lab, prices).findings


def with_text(findings, text: str, number: int = 2) -> dict:
    content = answers.content(findings)
    content["findings"][number - 1]["explanation"] = text
    return content


def test_correct_answer_is_accepted(findings):
    assert problems(answers.content(findings), findings) == []


@pytest.mark.parametrize(
    "text",
    [
        "This 20 GB disk of type gp2 is not attached to an EC2 instance.",
        "The disk vol-0aaaaaaaaaaaaaaaa stores data that nothing reads.",
        "Nobody reads it, and/or nobody needs it, 20 GB in total.",
        "It is in us-east-1 and still uses S3 for snapshots.",
    ],
)
def test_harmless_text_is_accepted(findings, text):
    assert problems(with_text(findings, text), findings) == []


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("You waste $2.00 per month.", "mentions money"),
        ("You waste two dollars per month.", "mentions money"),
        ("You waste 2 USD per month.", "mentions money"),
        ("It has been unused for 45 days.", "uses a number"),
        ("It wastes 99% of its space.", "uses a number"),
        ("Also delete vol-0123456789abcdef0.", "names an unknown resource"),
        ("See arn:aws:ec2:us-east-1::volume/x.", "names an unknown resource"),
        ("The log group /app/secret is similar.", "names an unknown resource"),
        ("Read https://example.com first.", "contains a link"),
        ("  ", "is empty"),
        ("Unused. " * 100, "is too long"),
    ],
)
def test_bad_text_is_rejected(findings, text, problem):
    found = problems(with_text(findings, text), findings)

    assert any(p.startswith(f"explanation of finding 2 {problem}") for p in found)


def test_resource_of_another_finding_is_rejected(findings):
    other = findings[0].resource

    assert problems(with_text(findings, f"This belongs to {other}."), findings)


def test_name_with_an_addition_is_not_the_same_name(findings):
    text = f"Look at {findings[2].resource}/backup too."

    assert problems(with_text(findings, text, number=3), findings)


def test_every_field_is_checked(findings):
    for field in ("explanation", "next_step", "check_first"):
        content = answers.content(findings)
        content["findings"][0][field] = "It costs many dollars."
        assert problems(content, findings) == [f"{field} of finding 1 mentions money"]

    content = answers.content(findings) | {"start_with": "Save $5 now."}
    assert "start_with mentions money" in problems(content, findings)


@pytest.mark.parametrize("numbers", [[1, 2], [1, 2, 2], [1, 2, 4], [1, 2, 3, 3], []])
def test_every_finding_must_be_explained_once(findings, numbers):
    entry = answers.content(findings)["findings"][0]
    content = {"findings": [entry | {"id": n} for n in numbers], "start_with": "Start."}

    assert problems(content, findings) == ["not every finding is explained exactly once"]
