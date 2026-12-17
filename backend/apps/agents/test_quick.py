"""Quick reports skip the model's rewrite only when the table already answers the question."""
import pytest

from apps.agents.loop import run_agent
from apps.agents.tests import FakeAI, call
from apps.llm.providers import ChatResult
from apps.tools.tests import ctx, fake_bc  # noqa: F401

pytestmark = pytest.mark.django_db
TOOL = "customers_with_unpaid_invoices"


def run(text, lang="en", *then):
    ai = FakeAI(call(TOOL), *then)   # with no second answer queued, a second model call would fail the test
    return run_agent(ctx("FINANCE_MANAGER"), "FINANCE", text, lang, ai, quick_reports=True)


def test_simple_report_needs_only_one_model_call():
    out = run("Show me unpaid customers")
    assert "unpaid invoices" in out["reply"] and out["tables"][0]["tool"] == TOOL


def test_swahili_reply_keeps_the_amount():
    reply = run("Show me unpaid customers", "sw")["reply"]
    assert reply.startswith("Wateja") and "1,800" in reply.replace("1800", "1,800")


def test_question_that_needs_thinking_still_goes_back_to_the_model():
    out = run("Which customer owes the most?", "en", ChatResult("Here is the answer.", []))
    assert out["reply"] == "Here is the answer."
