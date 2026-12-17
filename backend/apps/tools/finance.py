"""Finance tools (read-only). All sums are computed here in Python from BC rows - never by the model."""
import datetime
from collections import defaultdict
from decimal import Decimal

from bc import eq

from . import bcdata, matching
from .registry import tool

A = "FINANCE"


def _d(v) -> Decimal:
    return Decimal(str(v or 0))


def _money(v: Decimal) -> float:
    return float(round(v, 2))


def _open_invoices():
    """Open customer ledger entries that are invoices still owing money."""
    return [e for e in bcdata.fetch("openCustomerEntries")
            if e.get("documentType") == "Invoice" and _d(e.get("remainingAmount")) > 0]


def _pick_customer(query):
    rows = bcdata.fetch("customerBalances")
    best, cands = matching.find(query, rows, "number", "displayName")
    if best:
        return best, None
    return None, matching.clarify("customer", query, cands, "displayName", "number")


@tool("customers_with_unpaid_invoices", A, "List customers who have unpaid (open) invoices, with how much each owes.")
def customers_with_unpaid_invoices(ctx):
    per = defaultdict(lambda: {"count": 0, "owed": Decimal(0), "max_days": 0, "name": ""})
    for e in _open_invoices():
        c = per[e["customerNumber"]]
        c["name"] = e.get("customerName", "")
        c["count"] += 1
        c["owed"] += _d(e["remainingAmount"])
        c["max_days"] = max(c["max_days"], int(e.get("daysOverdue") or 0))
    rows = [{"customer": v["name"], "customer_no": k, "unpaid_invoices": v["count"], "amount_owed": _money(v["owed"]),
             "max_days_overdue": v["max_days"]} for k, v in per.items()]
    rows.sort(key=lambda r: r["amount_owed"], reverse=True)
    total = sum(Decimal(str(r["amount_owed"])) for r in rows)
    return {"currency": bcdata.currency(), "rows": rows, "total_owed": _money(total),
            "summary": f"{len(rows)} customers have unpaid invoices, total {_money(total)} {bcdata.currency()}."}


@tool("overdue_invoices", A, "List invoices that are past their due date, optionally only those more than N days overdue "
      "or only for one customer.", days=("integer", "Minimum days overdue (default 0 = any overdue)"),
      customer=("string", "Customer name or number to restrict to"))
def overdue_invoices(ctx, days=0, customer=None):
    days = int(days or 0)
    entries = _open_invoices()
    if customer:
        best, ask = _pick_customer(customer)
        if ask:
            return ask
        entries = [e for e in entries if e["customerNumber"] == best["number"]]
    rows = [{"customer": e["customerName"], "document_no": e["documentNumber"], "due_date": e["dueDate"],
             "days_overdue": int(e["daysOverdue"]), "remaining": _money(_d(e["remainingAmount"]))}
            for e in entries if int(e.get("daysOverdue") or 0) > days]
    rows.sort(key=lambda r: r["days_overdue"], reverse=True)
    total = sum(Decimal(str(r["remaining"])) for r in rows)
    return {"currency": bcdata.currency(), "rows": rows, "total_overdue": _money(total),
            "summary": f"{len(rows)} overdue invoices, total {_money(total)} {bcdata.currency()}."}


@tool("customer_details", A, "Look up one customer's record: exact name, customer number, city, country, email and phone. "
      "A customer number (like C00060) identifies the record exactly.", customer=("string", "Customer number or name"))
def customer_details(ctx, customer=""):
    best, ask = _pick_customer(customer)
    if ask:
        return ask
    # City and country are only in BC's standard API.
    extra = bcdata.fetch_standard("customers", eq("number", best["number"]))
    extra = extra[0] if extra else {}
    row = {"customer_no": best["number"], "name": str(best["displayName"]).strip(), "city": extra.get("city") or "",
           "country": extra.get("country") or "", "email": best.get("email") or "", "phone": best.get("phoneNumber") or ""}
    shown = ", ".join(f"{label}: {row[key]}" for key, label in (("city", "City"), ("country", "Country"),
                      ("email", "Email"), ("phone", "Phone")) if row[key])
    return {"found": True, "rows": [row], "summary": f"{row['name']} ({row['customer_no']}). {shown}".strip()}


@tool("customer_balance", A, "Get one customer's balance, amount due and credit limit. Matches names loosely.",
      customer=("string", "Customer name or number"))
def customer_balance(ctx, customer=""):
    best, ask = _pick_customer(customer)
    if ask:
        return ask
    return {"found": True, "currency": bcdata.currency(), "customer": best["displayName"], "customer_no": best["number"],
            "balance": _money(_d(best["balanceLCY"])), "balance_due": _money(_d(best["balanceDueLCY"])),
            "credit_limit": _money(_d(best["creditLimitLCY"])),
            "summary": f"{best['displayName']} ({best['number']}) owes {_money(_d(best['balanceLCY']))} "
                       f"{bcdata.currency()}, of which {_money(_d(best['balanceDueLCY']))} is due."}


@tool("payments_received", A, "List customer payments received in a date range (default: this month).",
      date_from=("string", "Start date YYYY-MM-DD"), date_to=("string", "End date YYYY-MM-DD"),
      customer=("string", "Customer name or number to restrict to"))
def payments_received(ctx, date_from=None, date_to=None, customer=None):
    today = bcdata.today()
    start = datetime.date.fromisoformat(date_from) if date_from else today.replace(day=1)
    end = datetime.date.fromisoformat(date_to) if date_to else today
    payments = bcdata.fetch("customerPayments")
    names = {c["number"]: c["displayName"] for c in bcdata.fetch("customerBalances")}
    if customer:
        best, ask = _pick_customer(customer)
        if ask:
            return ask
        payments = [p for p in payments if p["customerNumber"] == best["number"]]
    rows = []
    for p in payments:
        when = datetime.date.fromisoformat(p["postingDate"])
        if start <= when <= end:
            rows.append({"date": p["postingDate"], "customer": names.get(p["customerNumber"], p["customerNumber"]),
                         "document_no": p["documentNumber"], "amount": _money(abs(_d(p["amount"])))})
    rows.sort(key=lambda r: r["date"], reverse=True)
    total = sum(Decimal(str(r["amount"])) for r in rows)
    return {"currency": bcdata.currency(), "rows": rows, "total_received": _money(total), "from": str(start), "to": str(end),
            "summary": f"{len(rows)} payments from {start} to {end}, total {_money(total)} {bcdata.currency()}."}


@tool("receivables_report", A, "Full receivables report: for every customer, how much has been paid, how much is still "
      "owed, and whether they are fully paid.")
def receivables_report(ctx):
    owed = defaultdict(Decimal)
    for e in _open_invoices():
        owed[e["customerNumber"]] += _d(e["remainingAmount"])
    paid = defaultdict(Decimal)
    for p in bcdata.fetch("customerPayments"):
        paid[p["customerNumber"]] += abs(_d(p["amount"]))
    rows = []
    for c in bcdata.fetch("customerBalances"):
        n = c["number"]
        if owed[n] == 0 and paid[n] == 0 and _d(c["balanceLCY"]) == 0:
            continue  # customer with no activity
        rows.append({"customer": c["displayName"], "customer_no": n, "paid": _money(paid[n]), "still_owed": _money(owed[n]),
                     "status": "Unpaid" if owed[n] > 0 else "Paid up"})
    rows.sort(key=lambda r: r["still_owed"], reverse=True)
    unpaid = [r for r in rows if r["status"] == "Unpaid"]
    return {"currency": bcdata.currency(), "rows": rows, "customers_unpaid": len(unpaid),
            "total_owed": _money(sum(Decimal(str(r["still_owed"])) for r in rows)),
            "total_paid": _money(sum(Decimal(str(r["paid"])) for r in rows)),
            "summary": f"{len(unpaid)} of {len(rows)} customers still owe money."}


BUCKETS = [("Not yet due", None, 0), ("1-30 days", 1, 30), ("31-60 days", 31, 60), ("61-90 days", 61, 90), ("Over 90 days", 91, None)]


@tool("aging_summary", A, "Receivables aging: open invoice totals grouped by how many days overdue they are.")
def aging_summary(ctx):
    totals = {name: Decimal(0) for name, _a, _b in BUCKETS}
    for e in _open_invoices():
        d = int(e.get("daysOverdue") or 0)
        for name, lo, hi in BUCKETS:
            if (lo is None or d >= lo) and (hi is None or d <= hi):
                totals[name] += _d(e["remainingAmount"])
                break
    rows = [{"bucket": k, "amount": _money(v)} for k, v in totals.items()]
    return {"currency": bcdata.currency(), "rows": rows, "total": _money(sum(totals.values())),
            "summary": f"Open receivables total {_money(sum(totals.values()))} {bcdata.currency()}."}


@tool("vendor_balances", A, "Show how much we owe vendors (balance and amount due), optionally for one vendor.",
      vendor=("string", "Vendor name or number"))
def vendor_balances(ctx, vendor=None):
    rows = bcdata.fetch("vendorBalances")
    if vendor:
        best, cands = matching.find(vendor, rows, "number", "displayName")
        if not best:
            return matching.clarify("vendor", vendor, cands, "displayName", "number")
        rows = [best]
    out = [{"vendor": r["displayName"], "vendor_no": r["number"], "balance": _money(abs(_d(r["balanceLCY"]))),
            "due": _money(abs(_d(r["balanceDueLCY"])))} for r in rows if _d(r["balanceLCY"]) != 0]
    out.sort(key=lambda r: r["balance"], reverse=True)
    total = sum(Decimal(str(r["balance"])) for r in out)
    return {"currency": bcdata.currency(), "rows": out, "total_owed": _money(total),
            "summary": f"We owe {len(out)} vendors a total of {_money(total)} {bcdata.currency()}."}
