"""Turns raw BC rows into small, safe dictionaries.

Each mapper has an explicit allow-list of fields. Anything not listed (bank accounts,
birth dates, tax ids, internal GUIDs...) is dropped here and can never reach the browser.
"""
import re

from .errors import BCResponseError

_ENCODED = re.compile(r"_x([0-9A-Fa-f]{4})_")
_EMPTY_DATE = "0001-01-01"


def decode(value):
    """BC encodes spaces/punctuation in option names, e.g. 'Positive_x0020_Adjmt_x002E_'."""
    if isinstance(value, str):
        value = _ENCODED.sub(lambda m: chr(int(m.group(1), 16)), value).strip()
        return None if value == _EMPTY_DATE else value
    return value


def _pick(row, fields, required=("id",)):
    if not isinstance(row, dict):
        raise BCResponseError("Unexpected row format from Business Central.")
    for key in required:
        if key not in row:
            raise BCResponseError(f"Business Central row is missing '{key}'.")
    return {name: decode(row.get(name)) for name in fields}


EMPLOYEE_FIELDS = (
    "id", "number", "displayName", "givenName", "surname", "jobTitle", "email", "phoneNumber",
    "mobilePhone", "employmentDate", "terminationDate", "status", "city", "country",
)
CUSTOMER_FIELDS = (
    "id", "number", "displayName", "type", "city", "country", "phoneNumber", "email",
    "currencyCode", "balanceDue", "creditLimit", "blocked",
)
FINANCIAL_FIELDS = ("balance", "totalSalesExcludingTax", "overdueAmount")
INVOICE_LIST_FIELDS = (
    "id", "number", "invoiceDate", "postingDate", "dueDate", "customerNumber", "customerName",
    "currencyCode", "totalAmountExcludingTax", "totalTaxAmount", "totalAmountIncludingTax",
    "remainingAmount", "status",
)
INVOICE_DETAIL_FIELDS = INVOICE_LIST_FIELDS + (
    "externalDocumentNumber", "billToName", "billToCustomerNumber", "sellToAddressLine1",
    "sellToCity", "sellToCountry", "sellToPostCode", "shipToName", "salesperson",
    "discountAmount", "orderNumber", "email", "phoneNumber",
)
LINE_FIELDS = (
    "id", "sequence", "lineType", "lineObjectNumber", "description", "unitOfMeasureCode",
    "quantity", "unitPrice", "discountAmount", "discountPercent", "amountExcludingTax",
    "taxPercent", "totalTaxAmount", "amountIncludingTax", "netAmount", "shipmentDate",
)
ITEM_FIELDS = (
    "id", "number", "displayName", "type", "baseUnitOfMeasureCode", "unitPrice", "unitCost",
    "inventory", "blocked", "itemCategoryCode", "inventoryPostingGroupCode",
)
LOCATION_FIELDS = ("id", "code", "displayName", "city", "country", "phoneNumber", "email")
LEDGER_FIELDS = (
    "id", "entryNumber", "itemNumber", "postingDate", "entryType", "sourceType", "sourceNumber",
    "documentType", "documentNumber", "description", "quantity", "salesAmountActual",
    "costAmountActual",
)


def employee(row): return _pick(row, EMPLOYEE_FIELDS, ("id", "number"))
def customer(row): return _pick(row, CUSTOMER_FIELDS, ("id", "number"))
def financial(row): return _pick(row, FINANCIAL_FIELDS)
def invoice(row): return _pick(row, INVOICE_LIST_FIELDS, ("id", "number"))
def invoice_detail(row): return _pick(row, INVOICE_DETAIL_FIELDS, ("id", "number"))
def invoice_line(row): return _pick(row, LINE_FIELDS)
def item(row): return _pick(row, ITEM_FIELDS, ("id", "number"))
def location(row): return _pick(row, LOCATION_FIELDS, ("id", "code"))
def ledger_entry(row): return _pick(row, LEDGER_FIELDS, ("id", "entryNumber"))
