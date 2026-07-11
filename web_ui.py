import os
import sys

# Ensure stdout uses UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Ensure project root is in sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template, request, jsonify
from bot.client import BinanceClient
from bot.orders import place_order
from bot.exceptions import ValidationError

app = Flask(__name__)

# Paths
LOG_FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "trading_bot.log")

@app.route("/")
def index():
    """Serve the dashboard UI page."""
    return render_template("index.html")

@app.route("/api/balance", methods=["GET"])
def get_balance():
    """Retrieve non-zero demo wallet balances."""
    try:
        client = BinanceClient()
        balances = client.get_account_balance()
        # Return all assets for the UI grid selection
        return jsonify(balances)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/order", methods=["POST"])
def post_order():
    """Place an order through the core bot order system."""
    data = request.get_json() or {}
    
    symbol = data.get("symbol", "").upper().strip()
    side = data.get("side", "").upper().strip()
    order_type = data.get("order_type", "").upper().strip()
    
    try:
        quantity = float(data.get("quantity", 0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error_code": None, "error_msg": "Invalid quantity value."}), 400

    price = data.get("price")
    if price is not None:
        try:
            price = float(price)
        except (ValueError, TypeError):
            price = None

    stop_price = data.get("stop_price")
    if stop_price is not None:
        try:
            stop_price = float(stop_price)
        except (ValueError, TypeError):
            stop_price = None

    try:
        result = place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price
        )
        return jsonify({
            "success": result.success,
            "order_id": result.order_id,
            "status": result.status,
            "error_code": result.error_code,
            "error_msg": result.error_msg
        })
    except ValidationError as e:
        return jsonify({"success": False, "error_code": None, "error_msg": e.message}), 400
    except Exception as e:
        return jsonify({"success": False, "error_code": None, "error_msg": f"Server error: {str(e)}"}), 500

@app.route("/api/logs", methods=["GET"])
def get_logs():
    """Stream latest 80 lines of the trading bot log."""
    if not os.path.exists(LOG_FILE_PATH):
        return jsonify([])
    try:
        with open(LOG_FILE_PATH, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        # Return the last 80 log entries
        return jsonify([line.strip() for line in lines[-80:]])
    except Exception as e:
        return jsonify([f"Error reading logs: {str(e)}"])

if __name__ == "__main__":
    # Start the server on port 5000 (accessible locally)
    print("--------------------------------------------------")
    print("🚀 PrimeTrade Trading Bot Web Dashboard starting...")
    print("👉 Open http://127.0.0.1:5000 in your web browser!")
    print("--------------------------------------------------")
    app.run(host="127.0.0.1", port=5000, debug=False)
