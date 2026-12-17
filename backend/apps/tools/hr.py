"""HR tools. 'my_*' tools only ever see the logged-in employee's own records (number comes from the token)."""
import datetime

from bc import eq

from . import bcdata, matching
from .registry import tool

A = "HR"
EMP_FIELDS = ("number", "firstName", "lastName", "jobTitle", "email", "phone", "status")


def _emp(e):
    return {k: e.get(k) for k in EMP_FIELDS}


@tool("employee_directory", A, "List employees (name, job title, contact), optionally filtered by name. HR managers only.",
      employee_name=("string", "Part of the employee's name"))
def employee_directory(ctx, employee_name=None):
    rows = [_emp(e) for e in bcdata.fetch("employeeDirectory") if e.get("status") == "Active"]
    if employee_name:
        n = employee_name.lower()
        rows = [r for r in rows if n in f"{r['firstName']} {r['lastName']}".lower()]
    return {"rows": rows, "summary": f"{len(rows)} active employees."}


@tool("my_profile", A, "Show the logged-in user's own employee profile.", own_records_only=True)
def my_profile(ctx):
    rows = bcdata.fetch("employeeDirectory", eq("number", ctx.employee_no))
    if not rows:
        return {"found": False, "message": "Your employee record was not found."}
    e = _emp(rows[0])
    return {"found": True, **e, "summary": f"{e['firstName']} {e['lastName']}, {e['jobTitle']} ({e['number']})."}


@tool("my_leave_balance", A, "Show the logged-in user's leave balances for this year.", own_records_only=True,
      leave_type=("string", "Leave type code such as ANNUAL"))
def my_leave_balance(ctx, leave_type=None):
    year = bcdata.today().year
    rows = [b for b in bcdata.by_employee("leaveBalances", ctx.employee_no) if int(b["year"]) == year]
    if leave_type:
        rows = [b for b in rows if b["leaveTypeCode"].lower() == leave_type.lower()]
    out = [{"leave_type": b["leaveTypeCode"], "entitled": float(b["entitledDays"]), "used": float(b["usedDays"]),
            "remaining": float(b["remainingDays"])} for b in rows]
    return {"year": year, "rows": out, "summary": ", ".join(f"{r['leave_type']}: {r['remaining']:g} days left" for r in out) or "No leave balances found."}


@tool("my_leave_requests", A, "Show the logged-in user's own leave requests and their status.", own_records_only=True)
def my_leave_requests(ctx):
    rows = [{"from": r["startDate"], "to": r["endDate"], "days": float(r["numberOfDays"]), "type": r["leaveTypeCode"],
             "status": r["status"]} for r in bcdata.by_employee("leaveRequests", ctx.employee_no)]
    rows.sort(key=lambda r: r["from"], reverse=True)
    return {"rows": rows, "summary": f"{len(rows)} leave requests."}


@tool("pending_leave_approvals", A, "List leave requests that are waiting for approval. HR managers only.")
def pending_leave_approvals(ctx):
    rows = [{"employee_no": r["employeeNumber"], "from": r["startDate"], "to": r["endDate"], "days": float(r["numberOfDays"]),
             "type": r["leaveTypeCode"], "reason": r.get("reason")}
            for r in bcdata.fetch("leaveRequests", "status eq 'Submitted'")]
    return {"rows": rows, "summary": f"{len(rows)} leave requests are waiting for approval."}


@tool("apply_for_leave", A, "Prepare a leave request for the logged-in user (checks balance and dates). This only "
      "creates a REQUEST for a human to approve; nothing is sent to Business Central until they confirm.",
      kind="write", risk="medium", own_records_only=True, leave_type=("string", "Leave type code, e.g. ANNUAL"),
      date_from=("string", "First day YYYY-MM-DD"), date_to=("string", "Last day YYYY-MM-DD"), reason=("string", "Reason"))
def apply_for_leave(ctx, leave_type="ANNUAL", date_from="", date_to="", reason=""):
    start, end = datetime.date.fromisoformat(date_from), datetime.date.fromisoformat(date_to)
    if end < start:
        raise ValueError("The end date is before the start date.")
    if start < bcdata.today():
        raise ValueError("The start date is in the past.")
    types = {t["code"].upper() for t in bcdata.fetch("leaveTypes")}
    code = leave_type.upper()
    if code not in types:
        raise ValueError(f"Unknown leave type '{leave_type}'. Available: {', '.join(sorted(types))}.")
    days = sum(1 for i in range((end - start).days + 1) if (start + datetime.timedelta(i)).weekday() < 5)  # Mon-Fri
    balance = next((float(b["remainingDays"]) for b in bcdata.by_employee("leaveBalances", ctx.employee_no)
                    if b["leaveTypeCode"].upper() == code and int(b["year"]) == start.year), 0.0)
    if days > balance:
        raise ValueError(f"Not enough leave: {days} working day(s) requested but only {balance:g} remaining.")
    proposal = {"employeeNumber": ctx.employee_no, "leaveTypeCode": code, "startDate": date_from, "endDate": date_to,
                "reason": reason[:250]}
    return {"proposal": proposal, "display": {"type": code, "from": date_from, "to": date_to, "days": days, "balance": balance},
            "summary": f"Leave request: {code}, {date_from} to {date_to} ({days} working days, {balance:g} available)"}
