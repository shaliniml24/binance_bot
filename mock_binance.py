from flask import Flask, jsonify, request
import time
import os

app = Flask(__name__)

# Use an environment variable for mock API key, fallback to default
VALID_API_KEY = os.getenv("MOCK_BINANCE_KEY", "TESTKEY_XXXXXXXXXXXXXXXX")

# Home route
@app.route("/")
def home():
    return "Mock Binance API running. Use /api/v3/time, /api/v3/account, /api/v3/order"

# Public endpoint: server time
@app.route("/api/v3/time", methods=["GET"])
def server_time():
    return jsonify({"serverTime": int(time.time() * 1000)})

# Private endpoint: account info
@app.route("/api/v3/account", methods=["GET"])
def account():
    api_key = request.headers.get("X-MBX-APIKEY", "")
    if api_key != VALID_API_KEY:
        return jsonify({"code": -2015, "msg": "Invalid API-key"}), 401

    return jsonify({
        "makerCommission": 15,
        "takerCommission": 15,
        "buyerCommission": 0,
        "sellerCommission": 0,
        "balances": [
            {"asset": "BTC", "free": "0.005", "locked": "0.000"},
            {"asset": "USDT", "free": "1000.00", "locked": "0.00"}
        ],
        "updateTime": int(time.time() * 1000)
    })

# Private endpoint: create order
@app.route("/api/v3/order", methods=["POST"])
def create_order():
    api_key = request.headers.get("X-MBX-APIKEY", "")
    if api_key != VALID_API_KEY:
        return jsonify({"code": -2015, "msg": "Invalid API-key"}), 401

    data = request.form.to_dict() or request.get_json() or {}
    symbol = data.get("symbol", "UNKNOWN")
    side = data.get("side", "BUY")
    order_type = data.get("type", "MARKET")
    qty = data.get("quantity", "0")

    return jsonify({
        "symbol": symbol,
        "orderId": 123456789,
        "clientOrderId": "mockOrder1",
        "transactTime": int(time.time() * 1000),
        "price": "0.00000000",
        "origQty": qty,
        "executedQty": "0.00000000",
        "cummulativeQuoteQty": "0.00000000",
        "status": "NEW",
        "timeInForce": "GTC",
        "type": order_type,
        "side": side
    })

if __name__ == "__main__":
    print("Mock Binance API running on http://127.0.0.1:5000")
    app.run(debug=False)
