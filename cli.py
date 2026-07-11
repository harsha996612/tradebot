"""
CLI entry point for the Binance Futures Testnet trading bot.

Usage
-----
    python cli.py --symbol BTCUSDT --side BUY --order-type MARKET --quantity 0.01
    python cli.py --symbol BTCUSDT --side SELL --order-type LIMIT --quantity 0.01 --price 45000
    python cli.py --symbol BTCUSDT --side BUY --order-type STOP_LIMIT \\
                  --quantity 0.01 --price 44000 --stop-price 43500

Exit codes
----------
0 : Order accepted by Binance (SUCCESS)
1 : Validation error / API error / Network error (FAILURE)
2 : Click usage error (wrong flag / missing required argument)
"""

# Ensure stdout uses UTF-8 on Windows (avoids cp1252 UnicodeEncodeError)
import io
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from typing import Optional

import click

from bot.exceptions import ValidationError
from bot.logging_config import configure_logging, get_logger
from bot.orders import OrderResult, place_order

# Initialise logging before anything else so all imports are covered
configure_logging()
logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# ANSI colour helpers (gracefully degrade when colours are unsupported)
# ---------------------------------------------------------------------------
_GREEN = "\033[92m"
_RED = "\033[91m"
_YELLOW = "\033[93m"
_CYAN = "\033[96m"
_BOLD = "\033[1m"
_RESET = "\033[0m"


def _c(text: str, *codes: str) -> str:
    """Wrap *text* with ANSI *codes* and reset."""
    return "".join(codes) + str(text) + _RESET


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def print_order_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
    stop_price: Optional[float],
) -> None:
    """
    Print a formatted "Order Request Summary" block to stdout.

    Parameters
    ----------
    symbol, side, order_type, quantity, price, stop_price
        The canonicalised order parameters (post-normalisation).
    """
    click.echo("")
    click.echo(_c("+--- Order Request Summary -------------------------------------------+", _BOLD, _CYAN))
    click.echo(f"  Symbol      : {_c(symbol, _BOLD)}")
    click.echo(f"  Side        : {_c(side, _BOLD, _GREEN if side == 'BUY' else _RED)}")
    click.echo(f"  Order Type  : {_c(order_type, _BOLD)}")
    click.echo(f"  Quantity    : {_c(quantity, _BOLD)}")
    if price is not None:
        click.echo(f"  Price       : {_c(price, _BOLD)}")
    if stop_price is not None:
        click.echo(f"  Stop Price  : {_c(stop_price, _BOLD)}")
    click.echo(_c("+--------------------------------------------------------------------+", _BOLD, _CYAN))
    click.echo("")


def print_order_result(result: OrderResult) -> None:
    """
    Print a formatted "Order Response" block to stdout.

    Parameters
    ----------
    result : OrderResult
        The structured result returned by :func:`~bot.orders.place_order`.
    """
    if result.success:
        status_line = _c("[SUCCESS]", _BOLD, _GREEN)
    else:
        status_line = _c("[FAILURE]", _BOLD, _RED)

    click.echo(_c("+--- Order Response --------------------------------------------------+", _BOLD, _CYAN))
    click.echo(f"  Status      : {status_line}")

    if result.success:
        click.echo(f"  Order ID    : {_c(result.order_id, _BOLD)}")
        click.echo(f"  Exec Status : {_c(result.status, _BOLD)}")
        click.echo(f"  Executed Qty: {_c(result.executed_qty, _BOLD)}")
        avg = result.avg_price or "N/A"
        click.echo(f"  Avg Price   : {_c(avg, _BOLD)}")
    else:
        if result.error_code is not None:
            click.echo(
                f"  Error Code  : {_c(result.error_code, _BOLD, _RED)}"
            )
        click.echo(
            f"  Error Msg   : {_c(result.error_msg, _RED)}"
        )

    click.echo(_c("+--------------------------------------------------------------------+", _BOLD, _CYAN))
    click.echo("")


# ---------------------------------------------------------------------------
# Click CLI definition
# ---------------------------------------------------------------------------

@click.command(
    name="trading-bot",
    help=(
        "Place MARKET, LIMIT, or STOP_LIMIT orders on Binance USDT-M Futures Testnet.\n\n"
        "Credentials are loaded from a .env file (copy .env.example → .env)."
    ),
)
@click.option(
    "--symbol",
    required=True,
    type=str,
    help="Trading pair symbol, e.g. BTCUSDT (case-insensitive, normalised to uppercase).",
    metavar="SYMBOL",
)
@click.option(
    "--side",
    required=True,
    type=click.Choice(["BUY", "SELL", "buy", "sell"], case_sensitive=False),
    help="Order direction: BUY or SELL.",
    metavar="SIDE",
)
@click.option(
    "--order-type",
    "order_type",
    required=True,
    type=click.Choice(
        ["MARKET", "LIMIT", "STOP_LIMIT", "market", "limit", "stop_limit"],
        case_sensitive=False,
    ),
    help="Order type: MARKET, LIMIT, or STOP_LIMIT.",
    metavar="TYPE",
)
@click.option(
    "--quantity",
    required=True,
    type=float,
    help="Order quantity in base asset units (must be > 0).",
    metavar="QTY",
)
@click.option(
    "--price",
    default=None,
    type=float,
    help="Limit price (required for LIMIT / STOP_LIMIT; must NOT be set for MARKET).",
    metavar="PRICE",
)
@click.option(
    "--stop-price",
    "stop_price",
    default=None,
    type=float,
    help="Stop trigger price (required only for STOP_LIMIT orders).",
    metavar="STOP_PRICE",
)
def main(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
    stop_price: Optional[float],
) -> None:
    """
    Main CLI command handler.

    Normalises inputs, delegates to :func:`~bot.orders.place_order`,
    prints summary / result blocks, and exits with the appropriate code.
    """
    # Normalise to uppercase for consistent display and validation
    symbol = symbol.upper().strip()
    side = side.upper().strip()
    order_type = order_type.upper().strip()

    logger.info(
        "CLI invoked | symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    # Always show the request summary before any processing
    print_order_summary(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )

    try:
        result = place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValidationError as exc:
        logger.warning("Validation failed: %s", exc.message)
        click.echo(_c(f"\n  Input Error: {exc.message}\n", _RED), err=True)
        sys.exit(1)
    except EnvironmentError as exc:
        logger.error("Environment / credentials error: %s", exc)
        click.echo(_c(f"\n  Configuration Error: {exc}\n", _RED), err=True)
        sys.exit(1)
    except Exception as exc:  # pragma: no cover — safety net
        logger.exception("Unexpected error: %s", exc)
        click.echo(
            _c(f"\n  Unexpected error: {exc}\n  Check logs/trading_bot.log for details.\n", _RED),
            err=True,
        )
        sys.exit(1)

    print_order_result(result)
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
