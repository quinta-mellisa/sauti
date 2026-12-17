"""The closed list of things Sauti understands. The model must pick from this list; code validates it.

intent -> (module, tool the agent should use first, entity names it may fill)
"""
CATALOG = {
    # FINANCE
    "customer_details":      ("FINANCE", "customer_details", ["customer"]),
    "unpaid_customers":      ("FINANCE", "customers_with_unpaid_invoices", []),
    "overdue_invoices":      ("FINANCE", "overdue_invoices", ["days", "customer"]),
    "customer_balance":      ("FINANCE", "customer_balance", ["customer"]),
    "payments_received":     ("FINANCE", "payments_received", ["date_from", "date_to", "customer"]),
    "receivables_report":    ("FINANCE", "receivables_report", []),
    "aging_summary":         ("FINANCE", "aging_summary", []),
    "vendor_balances":       ("FINANCE", "vendor_balances", ["vendor"]),
    "draft_reminders":       ("FINANCE", "draft_payment_reminders", ["days", "customer"]),
    # PROCUREMENT
    "item_stock":            ("PROCUREMENT", "item_stock", ["item"]),
    "low_stock":             ("PROCUREMENT", "low_stock_items", []),
    "vendor_details":        ("PROCUREMENT", "vendor_details", ["vendor"]),
    "open_purchase_orders":  ("PROCUREMENT", "open_purchase_orders", ["vendor"]),
    "purchase_order_status": ("PROCUREMENT", "purchase_order_status", ["po_number"]),
    "create_requisition":    ("PROCUREMENT", "prepare_purchase_requisition", ["item", "quantity"]),
    # HR
    "employee_directory":    ("HR", "employee_directory", ["employee_name"]),
    "my_profile":            ("HR", "my_profile", []),
    "my_leave_balance":      ("HR", "my_leave_balance", ["leave_type"]),
    "my_leave_requests":     ("HR", "my_leave_requests", []),
    "pending_leave_approvals": ("HR", "pending_leave_approvals", []),
    "apply_leave":           ("HR", "apply_for_leave", ["leave_type", "date_from", "date_to"]),
    # Not a business module
    "set_reply_language":    ("NONE", None, ["language"]),   # language: AUTO | SW | EN
    "greeting":              ("NONE", None, []),             # hi / habari / mambo: answered in code, no agent
    "unknown":               ("NONE", None, []),
}
MODULES = ("FINANCE", "PROCUREMENT", "HR", "NONE")
LANGUAGES = ("sw", "en", "mixed")
