import os
from flask import Flask, request, abort, jsonify

app = Flask(__name__)

TOKEN = os.environ.get("BOT_TOKEN", "")
SECRET = os.environ.get("WEBHOOK_SECRET", "")

@app.after_request
def cors(r):
    r.headers["Access-Control-Allow-Origin"] = "*"
    r.headers["Access-Control-Allow-Headers"] = "Content-Type"
    r.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS, GET"
    return r

@app.get("/")
def root():
    return {"status": "ok", "service": "sp1nup"}

@app.get("/health")
def health():
    return {"ok": True}

@app.route("/invoice", methods=["POST", "OPTIONS"])
def invoice():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True, silent=True) or {}
    n = data.get("amount")
    if not isinstance(n, int) or not (1 <= n <= 100000):
        abort(400)
    # Тимчасово повертаємо тестовий лінк, поки не підключимо повний бот
    return jsonify({"link": f"https://t.me/invoice/test_{n}"})

@app.post("/webhook")
def webhook():
    return "ok"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
