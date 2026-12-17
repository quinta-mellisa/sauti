import pytest

from apps.agents.chat import handle_message
from apps.audit.masking import mask
from apps.audit.models import AuditLog, UsageEvent
from apps.audit.service import seed_tool_values, value_summary
from apps.tools.registry import call_tool
from apps.tools.tests import ctx, fake_bc  # noqa: F401
from apps.agents.tests import FakeAI, call, intent   # noqa: F401
from apps.llm.providers import ChatResult


def test_masking_phones_ids_pins_but_not_amounts():
    assert mask("call 0712345678") == "call 0712****78"
    assert "0712345678" not in mask("call 0712345678") and "+254722000111" not in mask("+254722000111")
    assert "A123456789Z" not in mask("PIN A123456789Z")
    assert "12345678" not in mask("ID No 12345678")
    assert "1514868" in mask("total 1514868 GBP")           # amounts are left alone


def test_audit_masks_on_write_and_is_append_only():
    call_tool(ctx("FINANCE_MANAGER"), "customer_balance", {"customer": "call 0712345678"})
    row = AuditLog.objects.filter(tool="customer_balance").first()
    assert "0712345678" not in str(row.arguments)
    row.detail = "edited"
    with pytest.raises(PermissionError):
        row.save()
    with pytest.raises(PermissionError):
        row.delete()


def test_session_appears_in_audit_and_value_summary():
    seed_tool_values()
    c = ctx("FINANCE_MANAGER")
    ai = FakeAI(call("receivables_report"), ChatResult("Two customers owe money.", []))
    out = handle_message(c, "receivables report", ai, intent=intent("receivables_report", "FINANCE"))
    assert out["type"] == "reply"
    assert AuditLog.objects.filter(tool="receivables_report", outcome="ok").count() == 1
    ev = UsageEvent.objects.get()
    assert ev.completed and ev.agent == "FINANCE" and ev.minutes_saved == 45
    v = value_summary()
    assert v["total_tasks"] == 1 and v["total_hours_saved"] == 0.75 and v["per_agent"][0]["agent"] == "FINANCE"


def test_refused_or_failed_requests_save_no_time():
    seed_tool_values()
    handle_message(ctx("HR_MANAGER"), "x", FakeAI(), intent=intent("unpaid_customers", "FINANCE"))
    assert value_summary()["total_tasks"] == 0
