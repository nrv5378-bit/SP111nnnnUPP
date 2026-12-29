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
    "@sp1nUP — ігри з подарунками та скинами 🎁\n\n"
    "Відкрий застосунок, щоб поповнити баланс"
)

app = Flask(__name__)

with sqlite3.connect("pay.db") as db:
    db.execute("""CREATE TABLE IF NOT EXISTS pay(
        id TEXT PRIMARY KEY,
        user INT,
        stars INT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS balances(
        user_id INTEGER PRIMARY KEY,
        stars INTEGER DEFAULT 0
    )""")


def tg(method, **data):
    return requests.post(f"{API}/{method}", json=data, timeout=10).json()


def play_keyboard():
    return {"inline_keyboard": [[{
        "text": "🚀 Грати",
        "web_app": {"url": WEBAPP_URL},
    }]]}


def invoice_data(n):
    return dict(
        title="Поповнення Sp1nUp",
        description=f"{n} зірок на баланс",
        payload=f"topup_{n}",
        currency="XTR",
        prices=[{"label": "Баланс", "amount": n}]
    )


def get_user(init_data):
    if not init_data:
        return None
    d = dict(parse_qsl(init_data))
    got = d.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(d.items()))
    key = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    good = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(good.encode(), got.encode()):
        return None
    try:
        return json.loads(d["user"])
    except Exception:
        return None


def add_stars(user_id, amount):
    with sqlite3.connect("pay.db") as db:
        db.execute(
            "INSERT INTO balances(user_id, stars) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET stars = stars + ?",
            (user_id, amount, amount)
        )
        db.commit()


@app.after_request
def cors(r):
    r.headers["Access-Control-Allow-Origin"] = "*"
    r.headers["Access-Control-Allow-Headers"] = "Content-Type"
    r.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    return r


@app.route("/invoice", methods=["POST", "OPTIONS"])
def invoice():
    if request.method == "OPTIONS":
        return "", 204
    data = request.get_json(force=True, silent=True) or {}
    n = data.get("amount")
    user = get_user(data.get("initData", ""))
    if not user:
        abort(403)
    if not isinstance(n, int) or not (1 <= n <= 100000):
        abort(400)
    res = tg("createInvoiceLink", **invoice_data(n))
    if not res.get("ok"):
        abort(500)
    return {"link": res["result"]}


@app.post("/webhook")
def webhook():
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
        abort(403)
    update = request.get_json() or {}

    if q := update.get("pre_checkout_query"):
        tg("answerPreCheckoutQuery", pre_checkout_query_id=q["id"], ok=True)

    msg = update.get("message", {})
    if not msg:
        return "ok"

    chat = msg["chat"]["id"]
    text = msg.get("text", "")
    user_id = msg.get("from", {}).get("id")

    if p := msg.get("successful_payment"):
        amount = p["total_amount"]
        with sqlite3.connect("pay.db") as db:
            db.execute(
                "INSERT OR IGNORE INTO pay(id, user, stars) VALUES (?,?,?)",
                (p["telegram_payment_charge_id"], user_id, amount)
            )
            db.commit()
        if user_id and amount > 0:
            add_stars(user_id, amount)
        tg("sendMessage", chat_id=chat, text=f"Оплачено: {amount} зірок ✅")
    elif text.startswith("/start"):
        tg("sendMessage", chat_id=chat, text=START_TEXT, reply_markup=play_keyboard())
    elif text == "/paysupport":
        tg("sendMessage", chat_id=chat, text=f"Проблема з оплатою? Напиши {SUPPORT}")
    elif text.isdecimal():
        n = int(text)
        if 1 <= n <= 100000:
            tg("sendInvoice", chat_id=chat, **invoice_data(n))
        else:
            tg("sendMessage", chat_id=chat, text="Введи число від 1 до 100000")
    return "ok"


@app.get("/health")
def health():
    return {"ok": True}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
