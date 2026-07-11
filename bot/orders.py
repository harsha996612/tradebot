"""
Order placement logic for the Binance Futures trading bot.

This module is the bridge between the CLI layer and the API client layer.
It is responsible for:
1. Running full input validation (:mod:`bot.validators`)
2. Delegating the actual API call to :class:`~bot.client.BinanceClient`
3. Parsing and returning a structured :class:`OrderResult` to the caller

Public API
----------
place_order(symbol, side, order_type, quantity, price, stop_price) -> OrderResult
"""

from dataclasses import dataclass, field
from typing import Any, Optional

from bot.client import BinanceClient
from bot.exceptions import APIError, NetworkError, ValidationError
from bot.logging_config import get_logger
from bot.validators import validate_order_params

logger = get_logger(__name__)


@dataclass
class OrderResult:
    """
    Structured representation of a completed (or failed) order attempt.

    Attributes
    ----------
    success : bool
        ``True`` if the order was accepted by Binance.
    order_id : int | None
        Binance-assigned order ID on success.
    status : str | None
        Binance order status string, e.g. ``"FILLED"``, ``"NEW"``.
    executed_qty : str | None
        Quantity actually executed so far.
    avg_price : str | None
        Average fill price (may be ``"0"`` for unfilled orders).
    raw_response : dict
        Full raw JSON body returned by Binance (empty on failure).
    error_code : int | None
        Binance error code on failure (negative integer), or None on success.
    error_msg : str | None
        Human-readable error message on failure, or None on success.
    """

    success: bool
    order_id: Optional[int] = None
    status: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    raw_response: dict[str, Any] = field(default_factory=dict)
    error_code: Optional[int] = None
    error_msg: Optional[str] = None


def place_order(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float] = None,
    stop_price: Optional[float] = None,
) -> OrderResult:
    """
    Validate inputs, then place an order on Binance Futures Testnet.

    This is the single entry point called by the CLI.  It orchestrates:
    - Input validation (raises :class:`~bot.exceptions.ValidationError` on bad input)
    - API client creation
    - Order placement via :class:`~bot.client.BinanceClient`
    - Structured result construction

    Parameters
    ----------
    symbol : str
        Trading pair, e.g. ``BTCUSDT`` (will be normalised to uppercase).
    side : str
        ``BUY`` or ``SELL`` (normalised to uppercase before validation).
    order_type : str
        ``MARKET``, ``LIMIT``, or ``STOP_LIMIT`` (normalised to uppercase).
    quantity : float
        Positive order size in base asset units.
    price : float | None
        Limit execution price.  Required for ``LIMIT`` / ``STOP_LIMIT``.
    stop_price : float | None
        Stop trigger price.  Required only for ``STOP_LIMIT``.

    Returns
    -------
    OrderResult
        Always returns an :class:`OrderResult`; ``success=False`` with
        ``error_code`` / ``error_msg`` filled when the order fails.

    Raises
    ------
    ValidationError
        Propagated from :func:`~bot.validators.validate_order_params` so the
        CLI can catch it separately and print a friendly message.
    """
    # Normalise string fields so validators see canonical values
    symbol = symbol.upper().strip()
    side = side.upper().strip()
    order_type = order_type.upper().strip()

    logger.debug(
        "order request received | symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    # --- Validate first — no network call until inputs are clean ------------
    validate_order_params(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )

    # --- Instantiate client (reads credentials from env) -------------------
    client = BinanceClient()

    # --- Place the order ---------------------------------------------------
    try:
        raw = client.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )

        result = OrderResult(
            success=True,
            order_id=raw.get("orderId") or raw.get("algoId"),
            status=raw.get("status") or raw.get("algoStatus"),
            executed_qty=raw.get("executedQty"),
            avg_price=raw.get("avgPrice"),
            raw_response=raw,
        )
        logger.debug("OrderResult constructed: %s", result)
        return result

    except APIError as exc:
        logger.error("API error while placing order: %s", exc)
        return OrderResult(
            success=False,
            error_code=exc.code,
            error_msg=exc.msg,
        )

    except NetworkError as exc:
        logger.error("Network error while placing order: %s", exc)
        return OrderResult(
            success=False,
            error_code=None,
            error_msg=str(exc),
        )
