"""Looking a customer up by number returns that record, with city and country from BC's standard API."""
import pytest

from apps.tools import bcdata
from apps.tools.registry import call_tool
from apps.tools.tests import ctx, fake_bc  # noqa: F401

pytestmark = pytest.mark.django_db


def test_customer_found_by_number(monkeypatch):
    rows = [{"number": "C00060", "displayName": "Bahari Retail Solutions Ltd", "email": "info@bahari.example", "phoneNumber": ""}]
    monkeypatch.setattr(bcdata, "fetch", lambda entity, filter_=None: rows)
    monkeypatch.setattr(bcdata, "fetch_standard", lambda entity, filter_=None: [{"city": "Mombasa", "country": "KE"}])
    out = call_tool(ctx("ACCOUNTANT"), "customer_details", {"customer": "C00060"})
    assert out["ok"] and out["rows"][0]["city"] == "Mombasa" and "Bahari Retail Solutions Ltd (C00060)" in out["summary"]


def test_employee_may_not_look_up_customers():
    assert call_tool(ctx("EMPLOYEE"), "customer_details", {"customer": "C00060"})["error"] == "not_permitted"
