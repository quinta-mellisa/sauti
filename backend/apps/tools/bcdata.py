"""Thin BC data access for the tools (the only place tools touch the BC connector). Tests replace `fetch`."""
import datetime

from bc import eq, get_client
from django.conf import settings


def fetch(entity: str, filter_: str = None) -> list:
    """All rows of a Green Com Sauti API entity (paged, briefly cached)."""
    client = get_client()
    params = {"$filter": filter_} if filter_ else None
    return client.cached((entity, filter_), lambda: client.get_all(client.company_path(entity), params))


def fetch_standard(entity: str, filter_: str = None) -> list:
    """Rows from BC's standard API v2.0 (e.g. purchaseOrders), same server and company."""
    client = get_client()
    base = settings.BC_STANDARD_API_URL
    params = {"$filter": filter_} if filter_ else None
    path = f"companies({client.company_id})/{entity}"

    def load():
        # The client builds URLs from its configured base; temporarily point it at the standard API.
        old = client.settings
        try:
            from dataclasses import replace
            client.settings = replace(old, base_url=base)
            return client.get_all(path, params)
        finally:
            client.settings = old
    return client.cached(("std", entity, filter_), load)


def currency() -> str:
    """Local currency label shown next to amounts. Configured via BC_LOCAL_CURRENCY (never hard-coded in code)."""
    return settings.BC_LOCAL_CURRENCY or "LCY"


def today() -> datetime.date:
    return datetime.date.today()


def by_employee(entity: str, employee_no: str, field: str = "employeeNumber") -> list:
    return fetch(entity, eq(field, employee_no))
