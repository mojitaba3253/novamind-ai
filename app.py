import os
import logging
import requests
from flask import Flask, request, jsonify

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
PUBLIC_URL = os.getenv("PUBLIC_URL", "").strip().rstrip("/")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

def telegram(method, payload):
    if not BOT_TOKEN:
        logging.error("TELEGRAM_BOT_TOKEN is missing")
        return None
    try:
        r = requests.post(f"{TELEGRAM_API}/{method}", json=payload, timeout=25)
        r.raise_for_status()
        return r.json()
    except Exception:
        logging.exception("Telegram API request failed")
        return None

def send_message(chat_id, text):
    # Telegram message limit is 4096 characters.
    telegram("sendMessage", {"chat_id": chat_id, "text": text[:4000]})

def ai_answer(prompt, language="auto"):
    if not OPENAI_API_KEY:
        return ("سرویس هوش مصنوعی هنوز به کلید API متصل نشده است. مدیر ربات باید "
                "OPENAI_API_KEY را در تنظیمات محیطی سرویس وارد کند.")
    try:
        r = requests.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
                "input": (
                    "You are NovaMind AI, a helpful Persian-English digital assistant. "
                    "Reply in the language used by the user. Provide concise, useful "
                    "content. Do not claim a payment was made or a file was created "
                    "unless that actually happened.\n\nUser request: " + prompt
                ),
            },
            timeout=60,
        )
        r.raise_for_status()
        data = r.json()
        # Responses API returns output_text in common response payloads.
        if data.get("output_text"):
            return data["output_text"].strip()
        parts = []
        for item in data.get("output", []):
            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    parts.append(content.get("text", ""))
        return "\n".join(parts).strip() or "متأسفم، پاسخی دریافت نشد. دوباره تلاش کن."
    except Exception:
        logging.exception("OpenAI API request failed")
        return "فعلاً در تولید پاسخ مشکلی پیش آمد. لطفاً کمی بعد دوباره امتحان کن."

WELCOME = (
    "سلام! به NovaMind AI خوش اومدی. 🚀\n\n"
    "من می‌تونم در تولید متن، کپشن، ایده تبلیغاتی و ترجمه کمکت کنم.\n"
    "برای شروع، درخواستت رو همین‌جا بنویس.\n\n"
    "Hello! Welcome to NovaMind AI. Send a request for writing, captions, "
    "marketing ideas, or translation.\n\n"
    "دستورات: /start ، /services ، /help"
)

def handle_update(update):
    message = update.get("message") or update.get("edited_message")
    if not message or not message.get("text"):
        return
    chat_id = message["chat"]["id"]
    text = message["text"].strip()

    if text.startswith("/start"):
        send_message(chat_id, WELCOME)
    elif text.startswith("/help"):
        send_message(chat_id, "درخواستت رو به فارسی یا انگلیسی بنویس. برای نمونه: «برای کافه‌ام کپشن تبلیغاتی بنویس».")
    elif text.startswith("/services"):
        send_message(chat_id,
            "خدمات فعلی:\n"
            "✍️ تولید متن و کپشن\n"
            "📣 ایده و متن تبلیغاتی\n"
            "🌍 ترجمه و بازنویسی\n"
            "🧠 ایده‌پردازی محتوا\n\n"
            "برای استفاده، درخواستت رو همین‌جا بنویس.")
    else:
        answer = ai_answer(text)
        send_message(chat_id, answer)

@app.get("/")
def home():
    return """
    <!doctype html><html lang="fa"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>NovaMind AI</title>
    <style>
    body{font-family:Arial,sans-serif;background:#101018;color:#fff;margin:0;
    display:grid;place-items:center;min-height:100vh;text-align:center}
    main{max-width:680px;padding:32px}h1{font-size:42px;color:#c5a3ff}
    p{font-size:19px;line-height:1.9;color:#ddd}
    a{display:inline-block;background:#8b5cf6;color:white;padding:14px 22px;
    border-radius:12px;text-decoration:none;margin-top:16px}
    </style><main><h1>NovaMind AI 🚀</h1>
    <p>دستیار هوشمند تولید محتوا، کپشن، ایده تبلیغاتی و ترجمه.<br>
    Your AI assistant for content, marketing ideas and translation.</p>
    <a href="https://t.me/novamind_ai2026_bot">شروع در تلگرام / Open Telegram</a>
    </main></html>
    """

@app.get("/health")
def health():
    return jsonify(status="ok")

@app.post("/telegram-webhook")
def webhook():
    if WEBHOOK_SECRET:
        supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if supplied != WEBHOOK_SECRET:
            return jsonify(ok=False), 403
    update = request.get_json(silent=True) or {}
    handle_update(update)
    return jsonify(ok=True)

@app.get("/set-webhook")
def set_webhook():
    if not BOT_TOKEN or not PUBLIC_URL:
        return jsonify(error="Set TELEGRAM_BOT_TOKEN and PUBLIC_URL first"), 400
    result = telegram("setWebhook", {
        "url": f"{PUBLIC_URL}/telegram-webhook",
        "secret_token": WEBHOOK_SECRET
    })
    return jsonify(result or {"ok": False})

if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
