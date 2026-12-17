"""Procurement tools: stock, vendors, purchase orders (read) and requisition preparation (write, needs approval)."""
from decimal import Decimal

from . import bcdata, matching
from .registry import tool

A = "PROCUREMENT"


def _n(v) -> float:
    return float(Decimal(str(v or 0)))


@tool("item_stock", A, "Get current stock for one item (matches item code or description loosely).",
      item=("string", "Item number or description"))
def item_stock(ctx, item=""):
    best, cands = matching.find(item, bcdata.fetch("itemStocks"), "number", "description")
    if not best:
        return matching.clarify("item", item, cands, "description", "number")
    return {"found": True, "item": best["description"], "item_no": best["number"], "stock": _n(best["inventory"]),
            "unit": best.get("baseUnitOfMeasure"), "reorder_point": _n(best["reorderPoint"]),
            "below_reorder_point": bool(best["belowReorderPoint"]),
            "summary": f"{best['description']} ({best['number']}): {_n(best['inventory'])} {best.get('baseUnitOfMeasure') or ''} in stock."}


@tool("low_stock_items", A, "List items whose stock is below their reorder point.")
def low_stock_items(ctx):
    rows = [{"item": i["description"], "item_no": i["number"], "stock": _n(i["inventory"]),
             "reorder_point": _n(i["reorderPoint"]), "short_by": _n(i["reorderPoint"]) - _n(i["inventory"])}
            for i in bcdata.fetch("itemStocks") if i.get("belowReorderPoint")]
    rows.sort(key=lambda r: r["short_by"], reverse=True)
    return {"rows": rows, "summary": f"{len(rows)} items are below their reorder point."}


@tool("vendor_details", A, "Details for one vendor: what we owe and their unpaid invoices.",
      vendor=("string", "Vendor name or number"))
def vendor_details(ctx, vendor=""):
    best, cands = matching.find(vendor, bcdata.fetch("vendorBalances"), "number", "displayName")
    if not best:
        return matching.clarify("vendor", vendor, cands, "displayName", "number")
    open_entries = [e for e in bcdata.fetch("openVendorEntries") if e["vendorNumber"] == best["number"]]
    return {"found": True, "vendor": best["displayName"], "vendor_no": best["number"], "currency": bcdata.currency(),
            "balance": abs(_n(best["balanceLCY"])), "due": abs(_n(best["balanceDueLCY"])),
            "open_invoices": len(open_entries),
            "oldest_days_overdue": max([int(e.get("daysOverdue") or 0) for e in open_entries], default=0),
            "summary": f"We owe {best['displayName']} {abs(_n(best['balanceLCY']))} {bcdata.currency()} "
                       f"across {len(open_entries)} open invoices."}


OPEN_PO_STATUS = ("Draft", "Open", "In_x0020_Review", "In Review")


@tool("open_purchase_orders", A, "List purchase orders that are not yet completed, optionally for one vendor.",
      vendor=("string", "Vendor name or number"))
def open_purchase_orders(ctx, vendor=None):
    pos = [p for p in bcdata.fetch_standard("purchaseOrders") if p.get("status") in OPEN_PO_STATUS]
    if vendor:
        v = vendor.lower()
        pos = [p for p in pos if v in str(p.get("vendorName", "")).lower() or v == str(p.get("vendorNumber", "")).lower()]
    rows = [{"po_number": p["number"], "vendor": p.get("vendorName"), "order_date": p.get("orderDate"),
             "status": str(p.get("status")).replace("_x0020_", " "), "total": _n(p.get("totalAmountIncludingTax")),
             "currency": p.get("currencyCode") or bcdata.currency()} for p in pos]
    return {"rows": rows, "summary": f"{len(rows)} open purchase orders."}


@tool("purchase_order_status", A, "Status of one purchase order by its number.", po_number=("string", "Purchase order number"))
def purchase_order_status(ctx, po_number=""):
    for p in bcdata.fetch_standard("purchaseOrders"):
        if str(p.get("number")).lower() == str(po_number).strip().lower():
            return {"found": True, "po_number": p["number"], "vendor": p.get("vendorName"),
                    "status": str(p.get("status")).replace("_x0020_", " "), "order_date": p.get("orderDate"),
                    "total": _n(p.get("totalAmountIncludingTax")), "currency": p.get("currencyCode") or bcdata.currency(),
                    "summary": f"Purchase order {p['number']} for {p.get('vendorName')} is {str(p.get('status')).replace('_x0020_', ' ')}."}
    return {"found": False, "message": f"Purchase order {po_number} was not found."}


@tool("prepare_purchase_requisition", A, "Prepare a purchase requisition for an item. This only creates a REQUEST for a human to "
      "approve; nothing is sent to Business Central until they confirm.", kind="write", risk="medium",
      own_records_only=True, item=("string", "Item number or description"), quantity=("number", "Quantity needed"),
      reason=("string", "Why it is needed"))
def prepare_purchase_requisition(ctx, item="", quantity=0, reason=""):
    qty = float(quantity or 0)
    if qty <= 0:
        raise ValueError("Quantity must be greater than zero.")
    best, cands = matching.find(item, bcdata.fetch("itemStocks"), "number", "description")
    if not best:
        return {"ok": True, **matching.clarify("item", item, cands, "description", "number")}
    # requestedBy comes from the verified token (ctx), never from what the user typed.
    proposal = {"requestedBy": ctx.employee_no, "itemNumber": best["number"], "quantity": qty, "reason": reason[:250]}
    unit = _n(best.get("unitCost"))
    display = {"qty": qty, "item": best["description"], "item_no": best["number"], "employee": ctx.employee_no,
               "unit_cost": unit, "estimated_total": round(unit * qty, 2), "currency": bcdata.currency()}
    return {"proposal": proposal, "display": display,
            "summary": f"Purchase requisition: {qty:g} x {best['description']} ({best['number']}) for employee {ctx.employee_no}"}
