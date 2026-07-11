"""
Input validation for the Binance Futures trading bot.

All validation is performed *before* any network calls are made.
Any rule violation raises :class:`~bot.exceptions.ValidationError` with a
descriptive, user-friendly message.

Public API
----------
validate_order_params(symbol, side, order_type, quantity, price, stop_price) -> None
"""

import re
from typing import Optional

from bot.exceptions import ValidationError

# ---------------------------------------------------------------------------
# Allowed enum values
# ---------------------------------------------------------------------------
VALID_SIDES: frozenset[str] = frozenset({"BUY", "SELL"})
VALID_ORDER_TYPES: frozenset[str] = frozenset({"MARKET", "LIMIT", "STOP_LIMIT"})

# Minimum symbol sanity: 2–20 uppercase letters/digits, ending in USDT/BUSD/BTC etc.
# We do a lightweight format check only — full symbol validation requires a network call.
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,20}$")


def validate_symbol(symbol: str) -> None:
    """
    Validate that *symbol* conforms to Binance uppercase-alphanumeric format.

    Parameters
    ----------
    symbol : str
        Trading pair symbol, e.g. ``BTCUSDT``.

    Raises
    ------
    ValidationError
        If the symbol is empty or contains characters outside ``[A-Z0-9]``.
    """
    if not symbol:
        raise ValidationError("Symbol cannot be empty.")
    if not _SYMBOL_RE.match(symbol):
        raise ValidationError(
            f"Invalid symbol '{symbol}'. "
            "Symbol must be 2–20 uppercase letters/digits only (e.g. BTCUSDT)."
        )


def validate_side(side: str) -> None:
    """
    Validate that *side* is either ``BUY`` or ``SELL``.

    Parameters
    ----------
    side : str
        Order side (expected uppercase).

    Raises
    ------
    ValidationError
        If *side* is not a recognised value.
    """
    if side not in VALID_SIDES:
        raise ValidationError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )


def validate_order_type(order_type: str) -> None:
    """
    Validate that *order_type* is one of the supported types.

    Parameters
    ----------
    order_type : str
        Order type string (expected uppercase).

    Raises
    ------
    ValidationError
        If *order_type* is not a recognised value.
    """
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )


def validate_quantity(quantity: float) -> None:
    """
    Validate that *quantity* is a strictly positive number.

    Parameters
    ----------
    quantity : float
        Order quantity.

    Raises
    ------
    ValidationError
        If *quantity* is zero or negative.
    """
    if quantity <= 0:
        raise ValidationError(
            f"Quantity must be greater than 0. Received: {quantity}."
        )


def validate_price(
    order_type: str,
    price: Optional[float],
    stop_price: Optional[float] = None,
) -> None:
    """
    Validate price fields based on the order type.

    Rules
    -----
    - **MARKET**: ``price`` must NOT be provided; ``stop_price`` is ignored.
    - **LIMIT**: ``price`` is required and must be > 0.
    - **STOP_LIMIT**: both ``price`` and ``stop_price`` are required and must be > 0.

    Parameters
    ----------
    order_type : str
        One of ``MARKET``, ``LIMIT``, ``STOP_LIMIT``.
    price : float | None
        Limit price (required for LIMIT / STOP_LIMIT, forbidden for MARKET).
    stop_price : float | None
        Stop trigger price (required only for STOP_LIMIT).

    Raises
    ------
    ValidationError
        On any rule violation.
    """
    if order_type == "MARKET":
        if price is not None:
            raise ValidationError(
                "--price should not be provided for MARKET orders. "
                "Remove the --price flag."
            )
        if stop_price is not None:
            raise ValidationError(
                "--stop-price should not be provided for MARKET orders. "
                "Remove the --stop-price flag."
            )

    elif order_type == "LIMIT":
        if price is None:
            raise ValidationError(
                "--price is required for LIMIT orders. Provide a positive price value."
            )
        if price <= 0:
            raise ValidationError(
                f"Price must be greater than 0 for LIMIT orders. Received: {price}."
            )
        if stop_price is not None:
            raise ValidationError(
                "--stop-price should not be provided for LIMIT orders. "
                "Use --order-type STOP_LIMIT if you need a stop-limit order."
            )

    elif order_type == "STOP_LIMIT":
        if price is None:
            raise ValidationError(
                "--price is required for STOP_LIMIT orders (the limit execution price)."
            )
        if price <= 0:
            raise ValidationError(
                f"Price must be greater than 0 for STOP_LIMIT orders. Received: {price}."
            )
        if stop_price is None:
            raise ValidationError(
                "--stop-price is required for STOP_LIMIT orders (the trigger price)."
            )
        if stop_price <= 0:
            raise ValidationError(
                f"Stop price must be greater than 0 for STOP_LIMIT orders. "
                f"Received: {stop_price}."
            )


def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
) -> None:
    """
    Run all field-level validations for a new order request.

    Calls each individual validator in sequence; the first failure raises
    :class:`~bot.exceptions.ValidationError` immediately.

    Parameters
    ----------
    symbol : str
        Trading pair, e.g. ``BTCUSDT``.
    side : str
        ``BUY`` or ``SELL`` (uppercase).
    order_type : str
        ``MARKET``, ``LIMIT``, or ``STOP_LIMIT`` (uppercase).
    quantity : float
        Positive order quantity.
    price : float | None
        Limit price; required for LIMIT / STOP_LIMIT, forbidden for MARKET.
    stop_price : float | None
        Trigger price; required only for STOP_LIMIT.

    Raises
    ------
    ValidationError
        On the first validation rule that is violated.
    """
    validate_symbol(symbol)
    validate_side(side)
    validate_order_type(order_type)
    validate_quantity(quantity)
    validate_price(order_type, price, stop_price)
