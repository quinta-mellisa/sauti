"""Multi-step workflow tools: they combine several BC reads (and at most PREPARE a request for approval)."""
from . import bcdata, finance, matching
from .registry import call_tool, tool
from .procurement import _n


@tool("overdue_followup", "FINANCE", "Overdue follow-up: find customers with overdue invoices and draft a short payment "
      "reminder for each. Drafts are text only - nothing is sent.", days=("integer", "Minimum days overdue (default 1)"))
def overdue_followup(ctx, days=1):
    days = max(int(days or 1), 1)
    per = {}
    for e in finance._open_invoices():
        if int(e.get("daysOverdue") or 0) >= days:
            c = per.setdefault(e["customerNumber"], {"customer": e["customerName"], "invoices": [], "total": 0.0})
            c["invoices"].append(e["documentNumber"])
            c["total"] += float(e["remainingAmount"])
    cur = bcdata.currency()
    rows = []
    for no, c in sorted(per.items(), key=lambda kv: kv[1]["total"], reverse=True):
        rows.append({"customer": c["customer"], "customer_no": no, "overdue_total": round(c["total"], 2),
                     "invoices": ", ".join(c["invoices"]),
                     "draft_reminder": f"Dear {c['customer']}, our records show invoice(s) {', '.join(c['invoices'])} "
                                       f"totalling {c['total']:.2f} {cur} are overdue. Please arrange payment or contact us. Thank you."})
    return {"currency": cur, "rows": rows, "summary": f"{len(rows)} customers have overdue invoices; reminders drafted (not sent)."}


@tool("check_stock_and_prepare_purchase_requisition", "PROCUREMENT", "Check stock for an item against the quantity needed and, if "
      "stock is not enough, prepare a purchase requisition for the shortfall (a human must approve it).",
      kind="write", risk="medium", own_records_only=True, item=("string", "Item number or description"),
      needed=("number", "Quantity needed"))
def check_stock_and_prepare_purchase_requisition(ctx, item="", needed=0):
    best, cands = matching.find(item, bcdata.fetch("itemStocks"), "number", "description")
    if not best:
        return matching.clarify("item", item, cands, "description", "number")
    stock, needed = _n(best["inventory"]), float(needed or 0)
    if needed <= 0:
        raise ValueError("The quantity needed must be greater than zero.")
    if stock >= needed:
        return {"found": True, "enough_stock": True, "item_no": best["number"], "stock": stock, "needed": needed,
                "summary": f"{best['description']} ({best['number']}): {stock:g} in stock, enough for {needed:g}. No requisition needed."}
    short = needed - stock
    from .procurement import prepare_purchase_requisition
    prep = prepare_purchase_requisition(ctx, item=best["number"], quantity=short, reason=f"Stock {stock:g}, needed {needed:g}")
    prep["summary"] += f" (stock {stock:g}, needed {needed:g}, short by {short:g})"
    return prep


@tool("draft_payment_reminders", "FINANCE", "Draft payment reminders for customers with overdue invoices and save the drafts "
      "in Sauti after a human approves. Nothing is sent to customers.", kind="write", risk="medium",
      days=("integer", "Minimum days overdue (default 1)"), customer=("string", "Only this customer (name or number)"))
def draft_payment_reminders(ctx, days=1, customer=None):
    rows = overdue_followup(ctx, days)["rows"]
    if customer:
        best, ask = finance._pick_customer(customer)
        if ask:
            return ask
        rows = [r for r in rows if r["customer_no"] == best["number"]]
    if not rows:
        return {"found": False, "summary": "No customers have overdue invoices, so there is nothing to draft."}
    total = round(sum(r["overdue_total"] for r in rows), 2)
    drafts = [{"customer_no": r["customer_no"], "customer": r["customer"], "message": r["draft_reminder"]} for r in rows]
    return {"proposal": {"drafts": drafts},
            "display": {"count": len(rows), "total": total, "currency": bcdata.currency(), "customers": [r["customer"] for r in rows][:5]},
            "summary": f"Save {len(rows)} payment reminder drafts (total overdue {total} {bcdata.currency()})"}
