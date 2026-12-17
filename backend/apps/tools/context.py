from dataclasses import dataclass


@dataclass(frozen=True)
class UserContext:
    """Who is asking. Built ONLY from the verified portal token - never from user text or model output."""

    portal: str            # portal slug
    user_ref: str          # stable user id from the token
    role: str              # e.g. FINANCE_MANAGER
    employee_no: str = ""  # BC employee number from the token (for 'own records' tools)
    display_name: str = ""
    lang: str = ""         # token "lang" claim: sw | en | ""
