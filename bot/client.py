"""
Binance Futures Testnet REST API client.

Handles:
- Loading credentials from environment / .env file
- HMAC-SHA256 request signing
- Timestamp and recvWindow injection
- Automatic one-time retry on transient network failures
- Raising typed exceptions (:class:`~bot.exceptions.APIError`,
  :class:`~bot.exceptions.NetworkError`) so callers stay clean

Public API
----------
BinanceClient
    .place_order(symbol, side, order_type, quantity, price, stop_price) -> dict
    .get_account_balance() -> list[dict]
"""

import hashlib
import hmac
import os
import time
from typing import Any, Optional
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv

from bot.exceptions import APIError, NetworkError
from bot.logging_config import get_logger

# ---------------------------------------------------------------------------
# Module-level logger
# ---------------------------------------------------------------------------
logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Load .env from project root (two levels up from this file)
# ---------------------------------------------------------------------------
_ENV_PATH = os.path.join(
    os.path.dirname(__file__), "..", ".env"
)
load_dotenv(dotenv_path=_ENV_PATH)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_DEFAULT_BASE_URL = "https://demo-fapi.binance.com"
_RECV_WINDOW = 5_000        # milliseconds; Binance max is 60 000
_REQUEST_TIMEOUT = 10       # seconds for connect + read
_RETRY_DELAY = 1.5          # seconds before the single retry attempt
_ORDER_ENDPOINT = "/fapi/v1/order"
_ALGO_ORDER_ENDPOINT = "/fapi/v1/algoOrder"
_ACCOUNT_ENDPOINT = "/fapi/v2/account"


class BinanceClient:
    """
    Thin wrapper around the Binance USDT-M Futures Testnet REST API.

    Credentials are read from the environment variables
    ``BINANCE_API_KEY`` and ``BINANCE_API_SECRET``.  Load them via a
    ``.env`` file in the project root using ``python-dotenv``.

    Parameters
    ----------
    base_url : str, optional
        Base URL for the Binance Futures Testnet.  Defaults to
        ``https://testnet.binancefuture.com``.

    Raises
    ------
    EnvironmentError
        If either ``BINANCE_API_KEY`` or ``BINANCE_API_SECRET`` is absent
        from the environment.
    """

    def __init__(self, base_url: str = _DEFAULT_BASE_URL) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = os.getenv("BINANCE_API_KEY", "")
        self._api_secret = os.getenv("BINANCE_API_SECRET", "")

        if not self._api_key:
            raise EnvironmentError(
                "BINANCE_API_KEY is not set. "
                "Copy .env.example to .env and add your testnet API key."
            )
        if not self._api_secret:
            raise EnvironmentError(
                "BINANCE_API_SECRET is not set. "
                "Copy .env.example to .env and add your testnet API secret."
            )

        self._session = requests.Session()
        self._session.headers.update({"X-MBX-APIKEY": self._api_key})
        logger.debug("BinanceClient initialised (base_url=%s)", self.base_url)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _sign(self, query_string: str) -> str:
        """
        Generate HMAC-SHA256 signature for *query_string*.

        Parameters
        ----------
        query_string : str
            URL-encoded parameter string (without the ``&signature=`` suffix).

        Returns
        -------
        str
            Hex-encoded HMAC-SHA256 digest.
        """
        return hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _build_signed_params(self, payload: dict[str, Any]) -> str:
        """
        Inject ``timestamp`` and ``recvWindow`` into *payload*, then return
        the fully signed query string.

        Parameters
        ----------
        payload : dict
            Raw parameter dictionary (mutated in place for timestamp injection).

        Returns
        -------
        str
            ``key1=val1&key2=val2&...&signature=<hex>``
        """
        payload["timestamp"] = int(time.time() * 1000)
        payload["recvWindow"] = _RECV_WINDOW
        query_string = urlencode(payload)
        signature = self._sign(query_string)
        return f"{query_string}&signature={signature}"

    def _request(
        self,
        method: str,
        endpoint: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Send a signed HTTP request and return the parsed JSON response.

        Performs one automatic retry on transient network errors with a
        short backoff delay.

        Parameters
        ----------
        method : str
            HTTP verb, e.g. ``"POST"`` or ``"GET"``.
        endpoint : str
            API path, e.g. ``"/fapi/v1/order"``.
        payload : dict
            Request parameters (before signing).

        Returns
        -------
        dict
            Parsed JSON from Binance.

        Raises
        ------
        APIError
            Binance returned a non-2xx response or a JSON body with a
            negative ``code`` field.
        NetworkError
            Transport-level failure even after one retry.
        """
        signed_qs = self._build_signed_params(payload)
        url = f"{self.base_url}{endpoint}"

        # Log the outgoing request with secret redacted
        safe_qs = signed_qs.split("&signature=")[0] + "&signature=<redacted>"
        logger.debug("→ %s %s?%s", method, url, safe_qs)

        last_exc: Optional[Exception] = None
        for attempt in range(1, 3):   # max 2 attempts
            try:
                response = self._session.request(
                    method=method,
                    url=f"{url}?{signed_qs}",
                    timeout=_REQUEST_TIMEOUT,
                )
                logger.debug(
                    "← HTTP %s | body: %s",
                    response.status_code,
                    response.text[:500],   # cap at 500 chars to avoid log bloat
                )
                return self._handle_response(response)

            except requests.exceptions.Timeout as exc:
                last_exc = exc
                logger.warning(
                    "Request timed out (attempt %d/2): %s %s", attempt, method, endpoint
                )
            except requests.exceptions.ConnectionError as exc:
                last_exc = exc
                logger.warning(
                    "Connection error (attempt %d/2): %s %s — %s",
                    attempt, method, endpoint, exc,
                )
            except requests.exceptions.RequestException as exc:
                # Non-retryable transport errors
                logger.error("Non-retryable network error: %s", exc)
                raise NetworkError(str(exc)) from exc

            if attempt < 2:
                logger.info("Retrying in %.1fs…", _RETRY_DELAY)
                time.sleep(_RETRY_DELAY)

        raise NetworkError(
            f"Request failed after 2 attempts ({method} {endpoint}): {last_exc}"
        ) from last_exc

    @staticmethod
    def _handle_response(response: requests.Response) -> dict[str, Any]:
        """
        Parse and validate a Binance HTTP response.

        Parameters
        ----------
        response : requests.Response

        Returns
        -------
        dict
            Parsed JSON body on success.

        Raises
        ------
        APIError
            If the HTTP status indicates an error, or the JSON body contains
            a Binance error ``code``.
        """
        try:
            data: dict[str, Any] = response.json()
        except ValueError:
            raise APIError(
                response.status_code,
                f"Non-JSON response from Binance (HTTP {response.status_code}): "
                f"{response.text[:200]}",
            )

        # Binance signals errors with a negative integer ``code`` field
        if isinstance(data, dict) and "code" in data and int(data["code"]) < 0:
            raise APIError(code=int(data["code"]), msg=data.get("msg", "Unknown error"))

        if not response.ok:
            raise APIError(
                code=response.status_code,
                msg=str(data),
            )

        return data

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
    ) -> dict[str, Any]:
        """
        Place a new order on Binance USDT-M Futures Testnet.

        Parameters
        ----------
        symbol : str
            Trading pair, e.g. ``BTCUSDT``.
        side : str
            ``BUY`` or ``SELL``.
        order_type : str
            ``MARKET``, ``LIMIT``, or ``STOP_LIMIT``.
        quantity : float
            Order quantity in base asset units.
        price : float | None
            Limit execution price; required for ``LIMIT`` / ``STOP_LIMIT``.
        stop_price : float | None
            Stop trigger price; required for ``STOP_LIMIT``.

        Returns
        -------
        dict
            Raw JSON response from Binance containing ``orderId``, ``status``,
            ``executedQty``, ``avgPrice``, etc.

        Raises
        ------
        APIError, NetworkError
            Propagated from :meth:`_request`.
        """
        if order_type == "STOP_LIMIT":
            # Use Algo Order API
            payload: dict[str, Any] = {
                "algoType": "CONDITIONAL",
                "symbol": symbol,
                "side": side,
                "type": "STOP",
                "quantity": quantity,
                "price": price,
                "triggerPrice": stop_price,
                "timeInForce": "GTC",
            }
            endpoint = _ALGO_ORDER_ENDPOINT
        else:
            # Use Standard Order API
            payload = {
                "symbol": symbol,
                "side": side,
                "type": order_type,
                "quantity": quantity,
            }
            if order_type == "LIMIT":
                payload["price"] = price
                payload["timeInForce"] = "GTC"
            endpoint = _ORDER_ENDPOINT

        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s stopPrice=%s",
            side, order_type, symbol, quantity, price, stop_price,
        )

        result = self._request("POST", endpoint, payload)
        
        # Log successful placement
        order_identifier = result.get("orderId") or result.get("algoId")
        order_status = result.get("status") or result.get("algoStatus")
        logger.info(
            "Order placed successfully | orderId/algoId=%s status=%s",
            order_identifier, order_status,
        )
        return result

    def get_account_balance(self) -> list[dict[str, Any]]:
        """
        Retrieve account asset balances from the Binance Futures Testnet.

        Returns
        -------
        list[dict]
            List of asset balance dictionaries from ``/fapi/v2/account``.

        Raises
        ------
        APIError, NetworkError
            Propagated from :meth:`_request`.
        """
        logger.debug("Fetching account balance information")
        result = self._request("GET", _ACCOUNT_ENDPOINT, {})
        assets: list[dict[str, Any]] = result.get("assets", [])
        logger.debug("Fetched %d asset entries from account", len(assets))
        return assets
