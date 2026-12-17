"""Safe OData helpers. Never build a $filter by pasting raw user text into it."""


def quote(value) -> str:
    """Return value as an OData string literal ('O''Brien'). Single quotes are doubled."""
    return "'" + str(value).replace("'", "''") + "'"


def eq(field: str, value) -> str:
    return f"{field} eq {quote(value)}"
