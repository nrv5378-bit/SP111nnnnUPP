import os, sqlite3, hmac, hashlib, json
from urllib.parse import parse_qsl
import requests
from flask import Flask, request, abort

TOKEN = os.environ["BOT_TOKEN"]
SECRET = os.environ["WEBHOOK_SECRET"]
API = f"https://api.telegram.org/bot{TOKEN}"

SUPPORT = "@твій_нік"  # впиши свій юзернейм для підтримки
WEBAPP_URL = "https://nrv5378-bit.github.io/sp1nUP-ap/"  # адреса міні-застосунку

START_TEXT = (
    "@sp1nUP — игры с подарками и скинами 🎁\n\n"
    "Відкрий застосунок, щоб поповнити баланс"
)

app = Flask(__name__)

with sqlite3.connect("pay.db") as db:
    db.execute("CREATE TABLE IF NOT EXISTS pay(id TEXT PRIMARY KEY, user INT, stars INT)")


def tg(method, **data):
    return requests.post(f"{API}/{method}", json=data, timeout=8).json()


def play_keyboard():
    return {"inline_keyboard": [[{
        "text": "🚀 Играть",
        "web_app": {"url": WEBAPP_URL},
        "style": "success",  # зелена кнопка
    }]]}


def invoice_data(n):
    return dict(title="Поповнення", description=f"{n} зірок на баланс",
                payload=f"topup_{n}", currency="XTR",
                prices=[{"label": "Баланс", "amount": n}])


def get_user(init_data):
    d = dict(parse_qsl(init_data))
    got = d.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(d.items()))
    key = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    good = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(good.encode(), got.encode()):
        return None
    return json.loads(d["user"])


@app.after_request
def cors(r):
    r.headers["Access-Control-Allow-Origin"] = "*"
    r.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return r


@app.post("/invoice")
def invoice():
    data = request.get_json()
    n = data.get("amount")
    if not get_user(data.get("initData", "")):
        abort(403)
    if type(n) is not int or not 1 <= n <= 10000:
        abort(400)
    res = tg("createInvoiceLink", **invoice_data(n))
    return {"link": res["result"]}


@app.post("/webhook")
def webhook():
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
        abort(403)
    update = request.get_json()

    # підтвердити треба за 10 секунд
    if q := update.get("pre_checkout_query"):
        tg("answerPreCheckoutQuery", pre_checkout_query_id=q["id"], ok=True)

    msg = update.get("message", {})
    if not msg:
        return "ok"
    chat = msg["chat"]["id"]
    text = msg.get("text", "")

    if p := msg.get("successful_payment"):
        with sqlite3.connect("pay.db") as db:
            db.execute("INSERT OR IGNORE INTO pay VALUES (?,?,?)",
                       (p["telegram_payment_charge_id"], msg["from"]["id"], p["total_amount"]))
        tg("sendMessage", chat_id=chat, text=f"Оплачено: {p['total_amount']} зірок ✅")
    elif text.startswith("/start"):
        tg("sendMessage", chat_id=chat, text=START_TEXT,
           reply_markup=play_keyboard())
    elif text == "/paysupport":
        tg("sendMessage", chat_id=chat,
           text=f"Проблема з оплатою? Напиши {SUPPORT}")
    elif text.isdecimal():
        n = int(text)
        if 1 <= n <= 10000:
            tg("sendInvoice", chat_id=chat, **invoice_data(n))
        else:
            tg("sendMessage", chat_id=chat, text="Введи число від 1 до 10000")
    return "ok"


if __name__ == "__main__":
    app.run(port=8000)
