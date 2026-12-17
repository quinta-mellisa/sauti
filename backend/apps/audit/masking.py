"""Mask personal data before it is written to the audit log: phone numbers, national ID numbers, KRA PINs."""
import re

PHONE = re.compile(r"(?<!\d)(?:\+?254|0)[17]\d{8}(?!\d)")           # +2547XXXXXXXX, 07XXXXXXXX, 01XXXXXXXX
KRA_PIN = re.compile(r"\b[AP]\d{9}[A-Z]\b", re.I)
ID_NUMBER = re.compile(r"(?i)\b(id(?:\s*(?:no|number|#))?|national\s*id|kitambulisho)\s*[:#]?\s*(\d{7,8})\b")


def mask(text: str) -> str:
    text = PHONE.sub(lambda m: m.group()[:4] + "*" * (len(m.group()) - 6) + m.group()[-2:], text)
    text = KRA_PIN.sub("[KRA PIN]", text)
    return ID_NUMBER.sub(lambda m: f"{m.group(1)} ********", text)   # only when labelled as an ID: amounts are left alone


def mask_obj(obj):
    if isinstance(obj, str):
        return mask(obj)
    if isinstance(obj, dict):
        return {k: mask_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask_obj(v) for v in obj]
    return obj
