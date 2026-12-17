"""One error family so views can translate failures into clean HTTP responses.

None of these messages may contain credentials or tokens.
"""


class BCError(Exception):
    """Base class for all Business Central integration errors."""


class BCConfigError(BCError):
    """Configuration is missing or invalid."""


class BCAuthError(BCError):
    """We could not authenticate (bad credentials, token request failed, ...)."""


class BCConnectionError(BCError):
    """BC could not be reached."""


class BCTimeoutError(BCError):
    """BC did not answer in time."""


class BCResponseError(BCError):
    """BC answered with an error status or an unusable body."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code
