import json

import answers
import boto3
import pytest
from botocore.exceptions import ReadTimeoutError
from botocore.stub import ANY, Stubber

from advisor import costs, report
from advisor.explain import SCHEMA, explain
from advisor.rules import check


@pytest.fixture
def findings(lab, prices):
    return check(lab, prices).findings


@pytest.fixture
def bedrock():
    """A real client whose requests and answers are checked against the AWS API model."""
    client = boto3.client(
        "bedrock-runtime",
        region_name="us-east-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",  # noqa: S106
    )
    with Stubber(client) as stub:
        yield stub
        stub.assert_no_pending_responses()


def bad_content(findings) -> dict:
    return answers.content(findings) | {"start_with": "Delete the disk and save $500."}


def test_correct_answer_is_used(findings, bedrock):
    bedrock.add_response("converse", answers.response(answers.content(findings)))

    assert explain(findings, bedrock.client).content == answers.content(findings)


def test_request_has_no_amounts(findings, bedrock):
    sent = {}
    bedrock.client.meta.events.register(
        "provide-client-params.bedrock-runtime.Converse", lambda params, **_: sent.update(params)
    )
    bedrock.add_response("converse", answers.response(answers.content(findings)))
    explain(findings, bedrock.client)

    data = sent["messages"][0]["content"][0]["text"]
    assert [f["resource"] for f in json.loads(data)] == [f.resource for f in findings]
    assert "3.65" not in data
    assert "2.00" not in data
    assert "usd" not in data.lower()


def test_second_attempt_is_told_what_was_wrong(findings, bedrock):
    bedrock.add_response("converse", answers.response(bad_content(findings)))
    bedrock.add_response(
        "converse",
        answers.response(answers.content(findings)),
        {
            "modelId": ANY,
            "system": ANY,
            "inferenceConfig": ANY,
            "outputConfig": ANY,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        ANY,
                        {
                            "text": "An earlier answer was rejected: start_with mentions money; "
                            "start_with uses a number that is not in the finding"
                        },
                    ],
                }
            ],
        },
    )

    assert explain(findings, bedrock.client).content == answers.content(findings)


def test_made_up_amount_never_reaches_the_report(lab, findings, prices, bedrock):
    for _ in range(2):
        bedrock.add_response("converse", answers.response(bad_content(findings)))

    explanation = explain(findings, bedrock.client)
    text = report.write(costs.compare(lab), check(lab, prices), prices, explanation)

    assert explanation.content is None
    assert "$500" not in text
    assert "Possible saving: $5.65 per month" in text
    assert "Standard sentences, no AI text. Reason: start_with mentions money" in text


@pytest.mark.parametrize(
    ("answer", "stop_reason", "failure"),
    [
        ('{"findings": [', "max_tokens", "the model stopped with max_tokens"),
        ("", "content_filtered", "the model stopped with content_filtered"),
        ("Sorry, no.", "end_turn", "the answer does not have the requested format"),
        ("[]", "end_turn", "the answer does not have the requested format"),
        ('{"findings": [{}]}', "end_turn", "the answer does not have the requested format"),
    ],
)
def test_unusable_answers_fall_back(findings, bedrock, answer, stop_reason, failure):
    for _ in range(2):
        bedrock.add_response("converse", answers.response(answer, stop_reason))

    assert explain(findings, bedrock.client).failure == failure


def test_blocked_model_is_asked_only_once(findings, bedrock):
    bedrock.add_client_error("converse", "AccessDeniedException")

    assert explain(findings, bedrock.client).failure == "AccessDeniedException"


def test_timeout_falls_back(findings):
    class Client:
        def converse(self, **_):
            raise ReadTimeoutError(endpoint_url="https://bedrock")

    assert explain(findings, Client()).failure == "ReadTimeoutError"


def test_report_uses_the_order_of_the_model(lab, findings, prices, bedrock):
    content = answers.content(findings)
    content["findings"].reverse()
    content["findings"][0]["explanation"] = "Nobody reads\n\nthese old logs."
    bedrock.add_response("converse", answers.response(content))

    explanation = explain(findings, bedrock.client)
    text = report.write(costs.compare(lab), check(lab, prices), prices, explanation)

    assert text.index("/waste-lab/forgotten") < text.index("vol-0aaaaaaaaaaaaaaaa: $2.00")
    assert "   Why: Nobody reads these old logs." in text
    assert "An AI model wrote the explanations." in text


def test_schema_forbids_extra_fields():
    """Bedrock rejects a schema with an object that allows extra fields."""
    assert SCHEMA["additionalProperties"] is False
    assert SCHEMA["properties"]["findings"]["items"]["additionalProperties"] is False
