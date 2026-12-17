"""Quick reports. The agent still chooses the tool; when that one tool's table fully answers the question, we show it
with a ready-made sentence instead of asking the model (about a minute or more on the CPU server) to write it again.

Anything that needs thinking (comparisons, "who owes the most", several steps, approvals, no results) still goes
back to the model."""
import re

# Read-only list tools, with their Kiswahili sentence. {n} = number of rows.
SWAHILI = {
    "customers_with_unpaid_invoices": "Wateja {n} wana ankara ambazo hazijalipwa.",
    "overdue_invoices": "Kuna ankara {n} zilizochelewa kulipwa.",
    "payments_received": "Malipo {n} yamepokelewa.",
    "receivables_report": "Hii hapa ripoti ya madeni ya wateja {n}.",
    "aging_summary": "Huu hapa muhtasari wa umri wa madeni.",
    "vendor_balances": "Tunadaiwa na wauzaji {n}.",
    "low_stock_items": "Bidhaa {n} zimepungua stoo.",
    "open_purchase_orders": "Kuna LPO {n} zilizo wazi.",
    "employee_directory": "Wafanyakazi {n}.",
    "my_leave_balance": "Hili hapa salio lako la likizo.",
    "my_leave_requests": "Una maombi {n} ya likizo.",
    "pending_leave_approvals": "Maombi {n} ya likizo yanasubiri idhini.",
}

# Words that mean the user wants more than the list itself.
NEEDS_THINKING = re.compile(
    r"\b(and|then|also|why|compare|most|least|highest|lowest|biggest|largest|smallest|top|average|should|explain|"
    r"draft|prepare|send|create|order|apply)\b(?! orders?\b)", re.IGNORECASE)


def answer(request_english: str, tool: str, out: dict, lang: str):
    """The finished reply, or None if the model should write it."""
    if tool == "customer_details" and out.get("ok") and out.get("rows"):
        return out["summary"]      # a single record: names, codes and places are the same in both languages
    if tool not in SWAHILI or not out.get("ok") or not out.get("rows") or not out.get("summary"):
        return None
    # "purchase orders" is the name of a report, not an instruction to order something.
    if NEEDS_THINKING.search(re.sub(r"purchase orders?", "", request_english, flags=re.IGNORECASE)):
        return None
    if lang != "sw":
        return out["summary"]
    reply = SWAHILI[tool].format(n=len(out["rows"]))
    total = re.search(r"total (?:of )?([\d,]+(?:\.\d+)? [A-Z]{3})", out["summary"])
    return f"{reply} Jumla: {total.group(1)}." if total else reply
