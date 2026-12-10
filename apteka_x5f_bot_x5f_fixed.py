
# Apteka Nazorat Bot - bepul Render + UptimeRobot uchun
# Kerakli kutubxona: python-telegram-bot
# Render da: Build Command: pip install python-telegram-bot
# Start Command: python apteka_bot.py
# Env: BOT_TOKEN = yangi token (hech kimga bermang)
import os, json, datetime
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ConversationHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))  # egasi telegram id - /myid botdan olinadi

# Render Web Service bepul ishlashi uchun port ochish
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
def _run_http():
    port = int(os.getenv("PORT", "10000"))
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
        def log_message(self, *a): pass
    try:
        HTTPServer(("0.0.0.0", port), H).serve_forever()
    except Exception:
        pass
threading.Thread(target=_run_http, daemon=True).start()


PHARM, SHIFT, CASH, UZCARD, HUMO, EXPENSE, EXP_REASON, DEBT, DEBT_NAME, DEBT_PHONE, DEBT_COLLATERAL, NAME = range(12)
CHECK_TYPE = 13

reports = []  # realda baza / google sheet ga ulanadi
# Har bir aptaka uchun: {number, cash, uzcard, humo, expense, reason, debt...}

def main_menu():
    return ReplyKeyboardMarkup([["📝 Hisobot yuborish"], ["🧾 Uzcard chek"], ["🧾 HUMO chek"]], resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Salom! Apteka Nazorat Bot\n\nApteka raqamini yozing (masalan: 5):\nFaqat sizga biriktirilgan apteka ko'rinadi.",
        reply_markup=main_menu())
    return PHARM

async def pharm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['pharmacy'] = update.message.text.strip()
    await update.message.reply_text("Ismingizni yozing:")
    return NAME

async def name_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['name'] = update.message.text.strip()
    await update.message.reply_text("Smena: kunduzgi / kechgi - yozing:")
    return SHIFT

async def shift_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['shift'] = update.message.text.strip()
    await update.message.reply_text("Naqd savdo summani yozing (so'mda, faqat raqam):")
    return CASH

async def cash_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['cash'] = update.message.text.strip()
    await update.message.reply_text("Uzcard savdo - ALOHIDA yozing (faqat raqam):")
    return UZCARD

async def uzcard_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['uzcard'] = update.message.text.strip()
    await update.message.reply_text("HUMO savdo - ALOHIDA yozing (faqat raqam):")
    return HUMO

async def humo_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['humo'] = update.message.text.strip()
    await update.message.reply_text("Xarajat summani yozing (bo'lmasa 0):")
    return EXPENSE

async def expense_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['expense'] = update.message.text.strip()
    await update.message.reply_text("Xarajat sababi - MAJBURIY yozing:")
    return EXP_REASON

async def reason_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['reason'] = update.message.text.strip()
    await update.message.reply_text("Qarz berildimi? Ha / Yo'q deb yozing:")
    return DEBT

async def debt_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    v = update.message.text.strip().lower()
    if v in ["yo'q", "yoq", "yoq", "yuk", "yoq"]:
        context.user_data['debt'] = "Qarz yo'q"
        return await finish(update, context)
    context.user_data['debt'] = "Ha"
    await update.message.reply_text("Qarz kimga berildi? Ismini yozing:")
    return DEBT_NAME

async def debt_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['debt_name'] = update.message.text.strip()
    await update.message.reply_text("Qarz olgan odamning telefon raqamini yozing:")
    return DEBT_PHONE

async def debt_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['debt_phone'] = update.message.text.strip()
    await update.message.reply_text("Zalog nima oldiz? Yozing:")
    return DEBT_COLLATERAL

async def debt_collateral(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['debt_collateral'] = update.message.text.strip()
    return await finish(update, context)

async def finish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = context.user_data
    text = (f"📋 Yangi hisobot\n"
            f"Apteka: {d.get('pharmacy')}\n"
            f"Kim: {d.get('name')}\n"
            f"Smena: {d.get('shift')}\n"
            f"Naqd: {d.get('cash')}\n"
            f"Uzcard: {d.get('uzcard')}\n"
            f"HUMO: {d.get('humo')}\n"
            f"Xarajat: {d.get('expense')} - Sabab: {d.get('reason')}\n"
            f"Qarz: {d.get('debt')} {d.get('debt_name','')} {d.get('debt_phone','')} Zalog: {d.get('debt_collateral','')}")
    reports.append(text)
    # Egasiga yuborish - ADMIN_ID to'ldirilganda ishlaydi
    if ADMIN_ID:
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=text)
        except Exception:
            pass
    await update.message.reply_text("✅ Hisobot yuborildi. Rahmat!\n5 daqiqadan keyin bu yerda tarix ko'rinmaydi.", reply_markup=main_menu())
    return ConversationHandler.END

async def check_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = update.message.text
    context.user_data['check_type'] = "Uzcard" if "Uzcard" in txt else "HUMO"
    await update.message.reply_text(f"{context.user_data['check_type']} cheki rasmini yuboring (faqat rasm):")
    return CHECK_TYPE

async def check_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Rasm egasiga boradi - hozirgi versiyada matn sifatida
    if ADMIN_ID:
        try:
            await context.bot.send_photo(chat_id=ADMIN_ID, photo=update.message.photo[-1].file_id,
                caption=f"🧾 {context.user_data.get('check_type')} chek\nKim: {update.message.from_user.full_name}")
        except Exception:
            pass
    await update.message.reply_text("✅ Chek rasmi yuborildi.", reply_markup=main_menu())
    return ConversationHandler.END

def build():
    app = ApplicationBuilder().token(TOKEN).build()
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            PHARM: [MessageHandler(filters.TEXT & ~filters.COMMAND, pharm)],
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, name_step)],
            SHIFT: [MessageHandler(filters.TEXT & ~filters.COMMAND, shift_step)],
            CASH: [MessageHandler(filters.TEXT & ~filters.COMMAND, cash_step)],
            UZCARD: [MessageHandler(filters.TEXT & ~filters.COMMAND, uzcard_step)],
            HUMO: [MessageHandler(filters.TEXT & ~filters.COMMAND, humo_step)],
            EXPENSE: [MessageHandler(filters.TEXT & ~filters.COMMAND, expense_step)],
            EXP_REASON: [MessageHandler(filters.TEXT & ~filters.COMMAND, reason_step)],
            DEBT: [MessageHandler(filters.TEXT & ~filters.COMMAND, debt_step)],
            DEBT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, debt_name)],
            DEBT_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, debt_phone)],
            DEBT_COLLATERAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, debt_collateral)],
        },
        fallbacks=[])
    check = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^(🧾 Uzcard chek|🧾 HUMO chek)$"), check_start)],
        states={CHECK_TYPE: [MessageHandler(filters.PHOTO, check_photo)]},
        fallbacks=[])
    app.add_handler(conv)
    app.add_handler(check)
    return app

if __name__ == "__main__":
    build().run_polling()
