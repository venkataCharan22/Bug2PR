"""ShopFast - intentionally buggy demo app for Bug2PR live demos.

Run:
    pip install flask
    python demo_app/shopfast.py

Then hit any of the buggy routes to trigger a real production-style stack
trace, copy the traceback from the console, and paste it into the War Room.

Routes (each demonstrates a different error class Bug2PR handles):
    GET  /                       — home, lists buggy routes
    GET  /user/<id>              — AttributeError (NoneType.username)
    GET  /price/<count>          — ZeroDivisionError when count=0
    GET  /coupon                 — KeyError on missing dict key
    GET  /items/<idx>            — IndexError on empty list
    GET  /search?q=foo           — TypeError when ?q not provided

We deliberately keep this single-file for portability.
"""

import logging
import sys

try:
    from flask import Flask, request, jsonify
except ImportError:
    print("Flask is required. Install with: pip install flask")
    sys.exit(1)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

# --- Pretend "database" (kept tiny to make bugs obvious) ----------------------

USERS = {
    1: {"id": 1, "username": "alice", "email": "alice@example.com"},
    2: {"id": 2, "username": "bob",   "email": "bob@example.com"},
}

# Note: order #42 has NO 'coupon' key — that triggers the KeyError demo.
ORDERS = {
    42: {"id": 42, "items": [{"name": "Widget", "price": 9.99}]},
    43: {"id": 43, "items": [], "coupon": {"amount": 5}},
}


# --- Routes -------------------------------------------------------------------

@app.route("/")
def home():
    return jsonify({
        "app": "ShopFast",
        "version": "0.1.0-buggy",
        "tagline": "Bug2PR demo — five staged bugs waiting for you",
        "routes": [
            {"path": "/user/99",       "bug": "AttributeError (NoneType.username)"},
            {"path": "/price/0",       "bug": "ZeroDivisionError"},
            {"path": "/coupon",        "bug": "KeyError on 'coupon'"},
            {"path": "/items/5",       "bug": "IndexError on empty list"},
            {"path": "/search",        "bug": "TypeError when ?q omitted"},
        ],
    })


@app.route("/user/<int:user_id>")
def get_username(user_id):
    """BUG: USERS.get(...) returns None for missing IDs; we touch .username anyway."""
    user = USERS.get(user_id)
    return jsonify({"username": user.username.lower()})  # AttributeError on None


@app.route("/price/<int:count>")
def average_price(count):
    """BUG: divide by count without checking for zero."""
    total = 100.0
    return jsonify({"avg_price": total / count})  # ZeroDivisionError when count=0


@app.route("/coupon")
def apply_coupon():
    """BUG: assumes order #42 has a 'coupon' field; it doesn't."""
    order = ORDERS[42]
    discount = order["coupon"]["amount"]  # KeyError: 'coupon'
    return jsonify({"discount": discount})


@app.route("/items/<int:idx>")
def latest_item(idx):
    """BUG: indexes a possibly-empty list."""
    order = ORDERS[43]
    return jsonify({"item": order["items"][idx]})  # IndexError on empty list


@app.route("/search")
def search():
    """BUG: forgets to handle missing query param."""
    query = request.args.get("q")
    return jsonify({"echo": query.upper()})  # AttributeError when q is None


# --- Error handler that prints the full traceback to console ------------------

@app.errorhandler(Exception)
def handle_exception(exc):
    import traceback
    tb = traceback.format_exc()
    # Print the traceback so it shows up in your terminal, perfect for copy/paste
    print("\n" + "=" * 60, file=sys.stderr)
    print("🐛 ShopFast caught an exception — copy this into Bug2PR:", file=sys.stderr)
    print("=" * 60, file=sys.stderr)
    print(tb, file=sys.stderr)
    print("=" * 60 + "\n", file=sys.stderr)
    return jsonify({"error": str(exc), "traceback": tb}), 500


if __name__ == "__main__":
    print("\n🛒 ShopFast running at http://127.0.0.1:5050")
    print("   Visit / for the list of buggy routes.\n")
    app.run(host="127.0.0.1", port=5050, debug=False)
