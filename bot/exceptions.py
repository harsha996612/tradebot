"""
Custom exception classes for the Binance Futures trading bot.

Provides clear semantic separation between:
- ValidationError  : bad user input caught before any network call
- APIError         : Binance returned a well-formed error response (code / msg)
- NetworkError     : connection failure, timeout, DNS issue
"""


class TradingBotError(Exception):
    """Base exception for all trading bot errors."""


class ValidationError(TradingBotError):
    """
    Raised when user-supplied CLI input fails business-rule validation.

    Examples
    --------
    - Symbol format is not alphanumeric uppercase
    - ``--price`` omitted for a LIMIT order
    - ``--price`` supplied for a MARKET order
    - ``--quantity`` is zero or negative
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def __str__(self) -> str:
        return f"Validation Error: {self.message}"


class APIError(TradingBotError):
    """
    Raised when Binance returns an HTTP-level or JSON-level error.

    Attributes
    ----------
    code : int
        Binance internal error code (negative integer), or the HTTP status code
        when no JSON body is available.
    msg : str
        Human-readable error message from the API response.
    """

    def __init__(self, code: int, msg: str) -> None:
        super().__init__(msg)
        self.code = code
        self.msg = msg

    def __str__(self) -> str:
        return f"API Error [{self.code}]: {self.msg}"


class NetworkError(TradingBotError):
    """
    Raised on transport-level failures (timeout, DNS, connection refused, etc.).

    Attributes
    ----------
    message : str
        Descriptive message including the original exception type.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def __str__(self) -> str:
        return f"Network Error: {self.message}"
