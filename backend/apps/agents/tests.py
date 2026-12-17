"""Agent tests with a scripted fake model (no VM needed)."""
import pytest

from apps.agents.chat import answer_language_choice, handle_message
from apps.agents.loop import numbers_grounded, run_agent, visible_tools
from apps.core.models import UserPreference
from apps.llm.providers import ChatResult
from apps.tools.context import UserContext
from apps.tools.tests import fake_bc, ctx  # noqa: F401  (reuse the mocked BC fixture and helper)


class FakeAI:
    """Returns scripted ChatResults in order; records what it was asked."""

    def __init__(self, *results):
        self.results, self.seen = list(results), []

    def chat(self, messages, **kw):
        self.seen.append((messages, kw))
        return self.results.pop(0)


def call(name, **args):
    return ChatResult("", [{"name": name, "arguments": args}])


def intent(name, module, lang="en", **ents):
    return {"module": module, "intent": name, "entities": ents, "language": lang, "normalized_english": "x",
            "confidence": 0.9, "needs_clarification": False, "clarification_question": ""}


def test_loop_calls_tool_then_answers():
    ai = FakeAI(call("customers_with_unpaid_invoices"), ChatResult("Two customers owe 1800 GBP.", []))
    out = run_agent(ctx("FINANCE_MANAGER"), "FINANCE", "who has not paid", "en", ai)
    assert out["reply"].startswith("Two customers") and out["tables"][0]["tool"] == "customers_with_unpaid_invoices"
    assert [s["status"] for s in out["steps"]] == ["running", "done"]


def test_invented_numbers_are_replaced_by_tool_summary():
    ai = FakeAI(call("customers_with_unpaid_invoices"), ChatResult("They owe 99999 in total.", []))
    out = run_agent(ctx("FINANCE_MANAGER"), "FINANCE", "who owes", "en", ai)
    assert "99999" not in out["reply"] and "1800" in out["reply"]


def test_numbers_grounded_accepts_formatting():
    assert numbers_grounded("Total 1,500.00", [{"total": 1500.0}])
    assert not numbers_grounded("Total 1,501", [{"total": 1500.0}])


def test_model_only_sees_permitted_tools_and_cannot_call_hidden_ones():
    names = {t.name for t in visible_tools(ctx("EMPLOYEE"), "HR")}
    assert "my_leave_balance" in names and "employee_directory" not in names
    ai = FakeAI(call("employee_directory"), ChatResult("Done.", []))
    out = run_agent(ctx("EMPLOYEE"), "HR", "list everyone", "en", ai)
    assert out["tables"] == []   # the hidden tool was refused, no data leaked


def test_stops_after_max_steps():
    ai = FakeAI(*[call("aging_summary") for _ in range(10)])
    assert run_agent(ctx("ACCOUNTANT"), "FINANCE", "loop", "en", ai)["error"] == "too_many_steps"


def test_router_refuses_role_without_access():
    out = handle_message(ctx("HR_MANAGER"), "show unpaid", FakeAI(), intent=intent("unpaid_customers", "FINANCE"))
    assert "not allowed" in out["reply"]
    out = handle_message(ctx("HR_MANAGER"), "x", FakeAI(), intent=intent("unpaid_customers", "FINANCE", "sw"))
    # first sw message and no saved preference -> asks language before anything else
    assert out["type"] == "ask_language"


def test_refusal_in_swahili_when_preference_set():
    c = ctx("HR_MANAGER")
    handle_message(c, "x", FakeAI(), intent=intent("set_reply_language", "NONE", "sw", language="SW"))
    out = handle_message(c, "nionyeshe wateja", FakeAI(), intent=intent("unpaid_customers", "FINANCE", "sw"))
    assert out["reply"].startswith("Samahani")


def test_asks_language_once_then_continues_original_request(monkeypatch):
    c = ctx("ACCOUNTANT")
    ai = FakeAI(call("aging_summary"), ChatResult("Jumla ni 1800 GBP.", []))
    monkeypatch.setattr("apps.agents.chat.understand", lambda text, provider: (intent("aging_summary", "FINANCE", "sw"), 0.1))
    first = handle_message(c, "Nionyeshe aging", ai)
    assert first["type"] == "ask_language" and [b[1] for b in first["buttons"]] == ["SW", "EN", "AUTO"]
    out = answer_language_choice(c, "SW", "Nionyeshe aging", ai)       # saved, then the original request runs
    assert out["type"] == "reply" and "Jumla" in out["reply"] and out["tables"]   # quick Kiswahili report
    again = handle_message(c, "Nionyeshe aging", FakeAI(call("aging_summary"), ChatResult("Jumla 1800 GBP", [])))
    assert again["type"] == "reply"                                      # never asked a second time


def test_set_reply_language_saves_and_confirms_in_new_language(db):
    c = ctx("ACCOUNTANT")
    out = handle_message(c, "answer in English", FakeAI(), intent=intent("set_reply_language", "NONE", "sw", language="EN"))
    assert out["reply"] == "Okay, I'll reply in English."
    assert UserPreference.objects.get(user_ref="u1").reply_language == "EN"


def test_token_lang_claim_sets_initial_default_without_asking():
    c = UserContext(portal="greencom-business-portal", user_ref="u9", role="ACCOUNTANT", lang="sw")
    out = handle_message(c, "x", FakeAI(call("aging_summary"), ChatResult("Jumla 1800 GBP", [])),
                         intent=intent("aging_summary", "FINANCE", "mixed"))
    assert out["type"] == "reply" and out["language"] == "sw"


def test_write_request_ends_pending_not_posted():
    ai = FakeAI(call("prepare_purchase_requisition", item="KEN-I001", quantity=30), ChatResult("Prepared.", []))
    c = ctx("PROCUREMENT_OFFICER")
    handle_message(c, "x", FakeAI(), intent=intent("set_reply_language", "NONE", "en", language="EN"))
    out = handle_message(c, "requisition", ai, intent=intent("create_requisition", "PROCUREMENT"))
    assert out["pending_action"]["id"]


def test_workflow_stock_ok_vs_short():
    from apps.tools.registry import call_tool
    ok = call_tool(ctx("PROCUREMENT_OFFICER"), "check_stock_and_prepare_purchase_requisition", {"item": "KEN-I002", "needed": 10})
    assert ok["enough_stock"] and "status" not in ok
    short = call_tool(ctx("PROCUREMENT_OFFICER"), "check_stock_and_prepare_purchase_requisition", {"item": "KEN-I001", "needed": 50})
    assert short["status"] == "pending_approval" and short["proposal"]["quantity"] == 45.0
    fup = call_tool(ctx("FINANCE_MANAGER"), "overdue_followup", {})
    assert fup["rows"][0]["customer"] == "Twiga Distributors" and "not sent" in fup["summary"]


def test_numbers_from_the_users_question_are_allowed():
    ai = FakeAI(call("overdue_invoices", days=60), ChatResult("No invoices are more than 60 days overdue.", []))
    out = run_agent(ctx("ACCOUNTANT"), "FINANCE", "overdue invoices more than 60 days", "en", ai)
    assert out["reply"].startswith("No invoices") and all(s["status"] != "failed" for s in out["steps"])
