# Binance Futures Testnet Trading Bot

A production-quality Python CLI application for placing **MARKET**, **LIMIT**, and **STOP_LIMIT** orders on the **Binance USDT-M Futures Testnet**. Built for a job-application assignment demonstrating clean architecture, structured logging, robust error handling, and clear code quality.

---

## Project Overview

This bot demonstrates:

- **Clean layered architecture** — CLI → Orders → Client, each with a single responsibility
- **HMAC-SHA256 request signing** from scratch (no heavy SDK dependency)
- **Structured logging** — console (INFO) + rotating file (DEBUG) simultaneously
- **Custom exception hierarchy** — `ValidationError`, `APIError`, `NetworkError`
- **Full input validation** before any network call
- **Automatic one-time retry** on transient network failures
- **Bonus feature** — `STOP_LIMIT` orders with trigger + limit prices

> ⚠️ **This bot uses the Binance Futures Testnet only. No real funds are involved.**

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package docstring
│   ├── client.py            # Binance REST client — auth, signing, HTTP, retries
│   ├── orders.py            # Order placement logic — validate → call → parse result
│   ├── validators.py        # All field-level input validation
│   ├── logging_config.py    # Console + rotating file handler setup
│   └── exceptions.py        # ValidationError, APIError, NetworkError
├── cli.py                   # Click CLI entry point
├── logs/
│   └── .gitkeep             # Directory tracked; *.log files are gitignored
├── .env.example             # Credential template (safe to commit)
├── .env                     # Your real credentials (gitignored — NEVER commit)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Prerequisites

1. **Python 3.10+** installed on your system
2. **Binance Futures Testnet / Demo Account**:
   - Visit [https://demo.binance.com](https://demo.binance.com)
   - Log in using your Binance account and access the simulated environment.
   - Go to your profile settings / **API Management** to create a mock API Key and Secret.
   - Ensure you claim mock trading funds (such as USDT) from the UI faucet if your balance is empty.

---

## Setup

```bash
# 1. Clone the repository
git clone <repo-url>
cd trading_bot

# 2. Create and activate a virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure credentials
copy .env.example .env         # Windows
# cp .env.example .env         # macOS / Linux

# Edit .env and fill in your testnet API key and secret:
#   BINANCE_API_KEY=your_key_here
#   BINANCE_API_SECRET=your_secret_here
```

---

## How to Run

All commands are run from inside the `trading_bot/` directory.

### MARKET Order (BUY)

```bash
python cli.py --symbol BTCUSDT --side BUY --order-type MARKET --quantity 0.01
```

**Sample output:**

```
┌─── Order Request Summary ────────────────────────────────┐
  Symbol      : BTCUSDT
  Side        : BUY
  Order Type  : MARKET
  Quantity    : 0.01
└──────────────────────────────────────────────────────────┘

┌─── Order Response ────────────────────────────────────────┐
  Status      : ✔  SUCCESS
  Order ID    : 3822702847
  Exec Status : FILLED
  Executed Qty: 0.010
  Avg Price   : 107623.50
└──────────────────────────────────────────────────────────┘
```

---

### LIMIT Order (SELL)

```bash
python cli.py --symbol BTCUSDT --side SELL --order-type LIMIT --quantity 0.01 --price 45000
```

**Sample output:**

```
┌─── Order Request Summary ────────────────────────────────┐
  Symbol      : BTCUSDT
  Side        : SELL
  Order Type  : LIMIT
  Quantity    : 0.01
  Price       : 45000.0
└──────────────────────────────────────────────────────────┘

┌─── Order Response ────────────────────────────────────────┐
  Status      : ✔  SUCCESS
  Order ID    : 3822803112
  Exec Status : NEW
  Executed Qty: 0.000
  Avg Price   : 0
└──────────────────────────────────────────────────────────┘
```

*(Status is `NEW` because the limit price is below market — the order is resting on the book.)*

---

### STOP_LIMIT Order — Bonus Feature

```bash
python cli.py \
  --symbol BTCUSDT \
  --side BUY \
  --order-type STOP_LIMIT \
  --quantity 0.01 \
  --price 44000 \
  --stop-price 43500
```

**Sample output:**

```
┌─── Order Request Summary ────────────────────────────────┐
  Symbol      : BTCUSDT
  Side        : BUY
  Order Type  : STOP_LIMIT
  Quantity    : 0.01
  Price       : 44000.0
  Stop Price  : 43500.0
└──────────────────────────────────────────────────────────┘

┌─── Order Response ────────────────────────────────────────┐
  Status      : ✔  SUCCESS
  Order ID    : 3822904561
  Exec Status : NEW
  Executed Qty: 0.000
  Avg Price   : 0
└──────────────────────────────────────────────────────────┘
```

*(Order waits until market drops to 43 500, then places a limit buy at 44 000.)*

---

### Validation Error Examples

```bash
# Missing --price for LIMIT order
python cli.py --symbol BTCUSDT --side BUY --order-type LIMIT --quantity 0.01
# → Input Error: --price is required for LIMIT orders. ...

# Price provided for MARKET order
python cli.py --symbol BTCUSDT --side BUY --order-type MARKET --quantity 0.01 --price 50000
# → Input Error: --price should not be provided for MARKET orders. ...

# Invalid symbol
python cli.py --symbol "btc usdt" --side BUY --order-type MARKET --quantity 0.01
# → Input Error: Invalid symbol 'BTC USDT'. Symbol must be 2–20 uppercase letters/digits only.
```

---

## Logs

Log files are written to the `logs/` directory:

| File | Content |
|------|---------|
| `logs/trading_bot.log` | DEBUG-level rotating log (up to 5 × 5 MB files) |
| Console stdout | INFO-level concise messages |

**What is logged:**
- Every outgoing API request (endpoint + parameters, **API secret redacted**)
- Every raw HTTP response (first 500 chars of body)
- Order placement start / success / failure
- Validation failures
- Network errors and retry attempts
- Any unexpected exceptions with full traceback

**Log format (file):**
```
2025-01-15T14:32:01 | DEBUG    | trading_bot.bot.client:89  | → POST https://testnet.binancefuture.com/fapi/v1/order?symbol=BTCUSDT&...&signature=<redacted>
2025-01-15T14:32:01 | DEBUG    | trading_bot.bot.client:96  | ← HTTP 200 | body: {"orderId": 3822702847, "status": "FILLED", ...}
2025-01-15T14:32:01 | INFO     | trading_bot.bot.client:143 | Order placed successfully | orderId=3822702847 status=FILLED
```

---

## Bonus Features

### 1. STOP_LIMIT Orders
Implemented as `--order-type STOP_LIMIT` requiring both:
- `--price <limit>` — the limit price at which the order executes once triggered
- `--stop-price <trigger>` — the market price that triggers the order

Uses the dedicated Binance Algo Order API endpoint (`POST /fapi/v1/algoOrder`) for reliable conditional routing.

### 2. Glassmorphic Web Dashboard
A modern, responsive, and stunning dark-mode web user interface built with Flask and Vanilla CSS/JS. It lets you:
- Place MARKET, LIMIT, and STOP_LIMIT orders.
- View real-time USDT, USDC, and BTC wallet balances.
- Stream the `logs/trading_bot.log` entries in a built-in terminal console.

**To run the Web UI**:
```bash
python web_ui.py
```
Then open **[http://127.0.0.1:5000](http://127.0.0.1:5000)** in your web browser.

---

## Assumptions

| Topic | Assumption |
|-------|-----------|
| **Position mode** | One-way mode (default). `positionSide` is omitted from requests. If your account uses Hedge Mode, orders may fail — switch to One-way mode in Binance Testnet settings. |
| **Quantity precision** | The user is responsible for providing a quantity that meets the symbol's `stepSize` (lot size filter). The bot passes the value as-is. Invalid precision returns a Binance API error with a clear message. |
| **Symbol validation** | Lightweight format-only check (uppercase alphanumeric, 2–20 chars). Full symbol existence is enforced by Binance (returns code `-1121` for unknown symbols). |
| **Leverage / Margin mode** | Default testnet leverage and cross-margin mode are used. The bot does not set leverage programmatically. |
| **timeInForce** | LIMIT and STOP_LIMIT orders use `GTC` (Good Till Cancelled). |
| **Base URL** | `https://demo-fapi.binance.com` (current demo environment). The classic testnet environment `https://testnet.binancefuture.com` uses a similar API surface. |
| **Retry policy** | One automatic retry after 1.5 s on timeout / connection errors. API errors (4xx / JSON error codes) are **not** retried. |
| **recvWindow** | Fixed at 5 000 ms (Binance default). Adjust `_RECV_WINDOW` in `client.py` if clock drift causes `-1021` errors. |

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BINANCE_API_KEY` | ✅ | Your Binance Futures Testnet API key |
| `BINANCE_API_SECRET` | ✅ | Your Binance Futures Testnet API secret |

Loaded from `.env` via `python-dotenv` at startup. Never hardcoded.

---

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `requests` | 2.32.3 | HTTP client |
| `click` | 8.1.7 | CLI framework |
| `python-dotenv` | 1.0.1 | `.env` file loading |
| `urllib3` | 2.2.1 | HTTP connection pooling (requests dependency) |

No heavy SDK dependency — all Binance API interaction is implemented directly using `requests` with manual HMAC-SHA256 signing.

---

## Security Notes

- `.env` is listed in `.gitignore` and must **never** be committed
- The API secret is **never** logged — only `<redacted>` appears in log files
- All credentials are loaded exclusively from environment variables at runtime
- This project targets **Testnet/Demo only** — the default base URL points to `demo-fapi.binance.com`
