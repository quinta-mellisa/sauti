"""Every tool that prepares a change must have an executor (and a card), or confirming it would fail."""
from apps.approvals.cards import render
from apps.approvals.service import EXECUTORS
from apps.tools.registry import REGISTRY


def test_every_write_tool_has_an_executor():
    writes = [name for name, t in REGISTRY.items() if t.kind == "write"]
    assert writes, "no write tools registered"
    assert [n for n in writes if n not in EXECUTORS] == []


def test_requisition_tools_share_one_card():
    d = {"qty": 5, "item": "Office Desk", "item_no": "70063", "employee": "E0040", "estimated_total": 100, "currency": "GBP"}
    assert render("check_stock_and_prepare_purchase_requisition", d, "en") == render("prepare_purchase_requisition", d, "en")
