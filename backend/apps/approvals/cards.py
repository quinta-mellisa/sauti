"""Approval cards rendered by code in the reply language. Names, numbers, item codes and currency codes stay as they are."""


def _f(x):
    return f"{x:,.2f}"


def render(tool: str, d: dict, lang: str) -> str:
    sw = lang == "sw"
    if tool in ("prepare_purchase_requisition", "check_stock_and_prepare_purchase_requisition"):
        head = "Ombi la ununuzi" if sw else "Purchase requisition"
        who = "kwa mfanyakazi" if sw else "for employee"
        est = "Makadirio" if sw else "Estimated"
        return (f"{head}: {d['qty']:g} x {d['item']} ({d['item_no']}) {who} {d['employee']}. "
                f"{est}: {_f(d['estimated_total'])} {d['currency']}")
    if tool == "apply_for_leave":
        if sw:
            return (f"Ombi la likizo {d['type']}: {d['from']} hadi {d['to']} (siku {d['days']:g} za kazi; "
                    f"zilizobaki {d['balance']:g})")
        return f"Leave request {d['type']}: {d['from']} to {d['to']} ({d['days']:g} working days; {d['balance']:g} available)"
    if tool == "draft_payment_reminders":
        names = ", ".join(d["customers"])
        if sw:
            return (f"Hifadhi rasimu {d['count']} za vikumbusho vya malipo (jumla iliyochelewa {_f(d['total'])} "
                    f"{d['currency']}): {names}. Hakuna kinachotumwa kwa wateja")
        return (f"Save {d['count']} payment reminder drafts (total overdue {_f(d['total'])} {d['currency']}): {names}. "
                "Nothing is sent to customers")
    return ""
