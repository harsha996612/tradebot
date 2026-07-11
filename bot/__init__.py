# trading_bot/bot/__init__.py
"""
bot — Binance Futures Testnet trading bot core package.

Submodules
----------
client        : BinanceClient — auth, signing, HTTP, retries
orders        : place_order() — validation → client → structured result
validators    : validate_order_params() and individual field validators
logging_config: configure_logging() / get_logger()
exceptions    : ValidationError, APIError, NetworkError
"""
