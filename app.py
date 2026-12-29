# pip install flask requests
import os, sqlite3, requests
from flask import Flask, request, abort

TOKEN = os.environ["BOT_TOKEN"]
SECRET = os.environ["WEBHOOK_SECRET"]
API = f"https://api.telegram.org/bot{TOKEN}"

app = Flask(__name__)
with sqlite3.connect("pay.db") as db:
    db.execute("CREATE TABLE IF NOT EXISTS pay(id TEXT PRIMARY KEY, user INT, stars INT)")

def tg(method, **data):
    return requests.post(f"{API}/{method}", json=data, timeout=8).json()

@app.post("/webhook")
def webhook():
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
        abort(403)
    update = request.get_json()

    # підтвердити треба за 10 секунд
    if q := update.get("pre_checkout_query"):
        tg("answerPreCheckoutQuery", pre_checkout_query_id=q["id"], ok=True)

    msg = update.get("message", {})
    if p := msg.get("successful_payment"):
        with sqlite3.connect("pay.db") as db:
            db.execute("INSERT OR IGNORE INTO pay VALUES (?,?,?)",
                (p["telegram_payment_charge_id"], msg["from"]["id"], p["total_amount"]))
    elif msg.get("text") == "/start":
        tg("sendInvoice", chat_id=msg["chat"]["id"], title="Поповнення",
           description="50 зірок на баланс", payload="topup_50",
           currency="XTR", prices=[{"label": "Баланс", "amount": 50}])
    return "ok"

if __name__ == "__main__":
    app.run(port=8000)
