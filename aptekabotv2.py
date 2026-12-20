
# Apteka Nazorat Bot - FULL - Russian interface
# Render: Build: pip install python-telegram-bot | Start: python aptekabotfull.py
# Env: BOT_TOKEN, ADMIN_ID
import os, sqlite3, datetime, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ConversationHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN", "")
_admin_raw = os.getenv("ADMIN_ID", "0")
ADMIN_IDS = set(int(x.strip()) for x in _admin_raw.split(",") if x.strip().isdigit())
ADMIN_ID = next(iter(ADMIN_IDS), 0)
DB = "apteka.db"

def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c
def init():
    c = db()
    c.execute("CREATE TABLE IF NOT EXISTS pharmacies (number INTEGER PRIMARY KEY)")
    c.execute("CREATE TABLE IF NOT EXISTS requests (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, display_name TEXT, phone TEXT, night_phone TEXT, requested_pharmacy INTEGER, role TEXT, shift TEXT, status TEXT DEFAULT 'pending', created TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS assignments (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, pharmacy INTEGER, role TEXT, shift TEXT, display_name TEXT, phone TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, pharmacy INTEGER, shift TEXT, report_date TEXT, cash INTEGER, uzcard INTEGER, humo INTEGER, expense INTEGER, expense_reason TEXT, debt_has INTEGER, debt_name TEXT, debt_phone TEXT, debt_collateral TEXT, note TEXT, submitter TEXT, created TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS corrections (id INTEGER PRIMARY KEY AUTOINCREMENT, report_id INTEGER, cash INTEGER, uzcard INTEGER, humo INTEGER, expense INTEGER, expense_reason TEXT, reason TEXT, created TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, pharmacy INTEGER, card_type TEXT, shift TEXT, report_date TEXT, file_id TEXT, submitter TEXT, created TEXT)")
    c.commit(); c.close()
init()

def is_admin(uid): return uid in ADMIN_IDS
def get_assign(uid):
    c=db(); r=c.execute("SELECT * FROM assignments WHERE user_id=?", (uid,)).fetchone(); c.close(); return r

# HTTP for Render free Web Service
def _run_http():
    port=int(os.getenv("PORT","10000"))
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
        def log_message(self,*a): pass
    try: HTTPServer(("0.0.0.0",port),H).serve_forever()
    except: pass
threading.Thread(target=_run_http,daemon=True).start()

MAIN = ReplyKeyboardMarkup([["📝 Отправить отчет"],["🧾 Чек Uzcard","🧾 Чек HUMO"],["✏️ Исправить отчет","📊 Мои отчеты"],["📋 Запросить привязку"]],resize_keyboard=True)
ADMIN_MAIN = ReplyKeyboardMarkup([["🏪 Аптеки"],["📥 Заявки","👥 Привязки"],["📊 Отчеты","📊 Итог"],["🧾 Чеки","🔄 Исправления"]],resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    if is_admin(uid):
        await update.message.reply_text("Здравствуйте, владелец! Панель управления:", reply_markup=ADMIN_MAIN); return
    a=get_assign(uid)
    if a:
        await update.message.reply_text(f"Здравствуйте, {a['display_name']}!\nВаша аптека: №{a['pharmacy']}\nСмена: {a['shift']}\nРоль: {a['role']}", reply_markup=MAIN); return
    await update.message.reply_text("Здравствуйте! Apteka Nazorat Bot\n\nДля работы нужно запросить привязку к аптеке.\nНажмите: 📋 Запросить привязку", reply_markup=MAIN)

# --- Request assignment ---
REQ_NAME, REQ_PHONE, REQ_NIGHT, REQ_PHARM, REQ_ROLE, REQ_SHIFT = range(100,106)
async def req_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Ваше имя (как вас знает владелец):"); return REQ_NAME
async def req_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['dn']=update.message.text.strip(); await update.message.reply_text("Ваш телефон / Telegram:"); return REQ_PHONE
async def req_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['ph']=update.message.text.strip(); await update.message.reply_text("Дополнительный ночной телефон (если нет — напишите -):"); return REQ_NIGHT
async def req_night(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['np']=update.message.text.strip(); await update.message.reply_text("Номер аптеки (например: 5):"); return REQ_PHARM
async def req_pharm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['rp']=update.message.text.strip(); await update.message.reply_text("Роль: напишите cashier (полный отчет) или receipt (только чеки):"); return REQ_ROLE
async def req_role(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['role']=update.message.text.strip().lower(); await update.message.reply_text("Смена: напишите kunduzgi (дневная) или kechgi (вечерняя):"); return REQ_SHIFT
async def req_shift(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d=context.user_data; uid=update.effective_user.id
    c=db(); cur=c.execute("INSERT INTO requests (user_id,display_name,phone,night_phone,requested_pharmacy,role,shift,created) VALUES (?,?,?,?,?,?,?,?)",(uid,d['dn'],d['ph'],d['np'],int(d['rp']) if d['rp'].isdigit() else 0,d['role'],d['shift'],datetime.datetime.now().isoformat())); c.commit(); rid=cur.lastrowid; c.close()
    await update.message.reply_text(f"✅ Заявка №{rid} отправлена владельцу. Ждите подтверждения.", reply_markup=MAIN)
    if ADMIN_ID:
        try: await context.bot.send_message(chat_id=ADMIN_ID, text=f"📥 Новая заявка №{rid}\nИмя: {d['dn']}\nТелефон: {d['ph']}\nНочной: {d['np']}\nАптека: {d['rp']}\nРоль: {d['role']}\nСмена: {d['shift']}\n\nДля подтверждения: /approve_{rid}")
        except: pass
    return ConversationHandler.END

# --- Report ---
R_SHIFT,R_DATE,R_CASH,R_UZ,R_HUMO,R_EXP,R_EXPREASON,R_DEBT,R_DNAME,R_DPHONE,R_DCOLL,R_NOTE = range(200,212)
async def rep_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    a=get_assign(update.effective_user.id)
    if not a: await update.message.reply_text("Сначала запросите привязку."); return ConversationHandler.END
    if a['role']!='cashier': await update.message.reply_text("Ваша роль - только чеки."); return ConversationHandler.END
    await update.message.reply_text(f"Отчет. Аптека №{a['pharmacy']}\nСмена: напишите kunduzgi или kechgi:"); return R_SHIFT
async def r_shift(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['shift']=update.message.text.strip(); await update.message.reply_text("Дата (ГГГГ-ММ-ДД, например 2026-12-10):"); return R_DATE
async def r_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['date']=update.message.text.strip(); await update.message.reply_text("Наличные - сумма (только цифры):"); return R_CASH
async def r_cash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['cash']=int(update.message.text.strip() or 0); await update.message.reply_text("Uzcard - ОТДЕЛЬНО (только цифры):"); return R_UZ
async def r_uz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['uz']=int(update.message.text.strip() or 0); await update.message.reply_text("HUMO - ОТДЕЛЬНО (только цифры):"); return R_HUMO
async def r_humo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['humo']=int(update.message.text.strip() or 0); await update.message.reply_text("Расход - сумма (если нет - 0):"); return R_EXP
async def r_exp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['exp']=int(update.message.text.strip() or 0); await update.message.reply_text("Причина расхода - ОБЯЗАТЕЛЬНО:"); return R_EXPREASON
async def r_expreason(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['expreason']=update.message.text.strip(); await update.message.reply_text("Был ли долг? Напишите Ha или Yo'q:"); return R_DEBT
async def r_debt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    v=update.message.text.strip().lower()
    if v in ["yo'q","yoq","yo'q","net","no","yoq"]:
        context.user_data.update({'debt':0,'dname':'','dphone':'','dcoll':''}); await update.message.reply_text("Примечание (если нет - напишите -):"); return R_NOTE
    context.user_data['debt']=1; await update.message.reply_text("Кому дали долг? Имя:"); return R_DNAME
async def r_dname(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['dname']=update.message.text.strip(); await update.message.reply_text("Телефон должника:"); return R_DPHONE
async def r_dphone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['dphone']=update.message.text.strip(); await update.message.reply_text("Что взяли в залог?"); return R_DCOLL
async def r_dcoll(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['dcoll']=update.message.text.strip(); await update.message.reply_text("Примечание (если нет - напишите -):"); return R_NOTE
async def r_note(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d=context.user_data; a=get_assign(update.effective_user.id)
    c=db(); cur=c.execute("INSERT INTO reports (user_id,pharmacy,shift,report_date,cash,uzcard,humo,expense,expense_reason,debt_has,debt_name,debt_phone,debt_collateral,note,submitter,created) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(update.effective_user.id,a['pharmacy'],d['shift'],d['date'],d['cash'],d['uz'],d['humo'],d['exp'],d['expreason'],d['debt'],d.get('dname',''),d.get('dphone',''),d.get('dcoll',''),update.message.text.strip(),a['display_name'],datetime.datetime.now().isoformat())); c.commit(); rid=cur.lastrowid; c.close()
    txt=f"📋 Новый отчет №{rid}\nАптека: №{a['pharmacy']}\nКто: {a['display_name']}\nСмена: {d['shift']} | Дата: {d['date']}\nНаличные: {d['cash']}\nUzcard: {d['uz']}\nHUMO: {d['humo']}\nРасход: {d['exp']} - {d['expreason']}\nДолг: {'Да - '+d.get('dname','')+' '+d.get('dphone','')+' Залог: '+d.get('dcoll','') if d['debt'] else 'Нет'}"
    await update.message.reply_text("✅ Отчет отправлен. Спасибо!", reply_markup=MAIN)
    if ADMIN_ID:
        try: await context.bot.send_message(chat_id=ADMIN_ID, text=txt)
        except: pass
    return ConversationHandler.END

# --- Receipt ---
RC_TYPE,RC_SHIFT,RC_DATE,RC_PHOTO = range(300,304)
async def rc_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    a=get_assign(update.effective_user.id)
    if not a: await update.message.reply_text("Сначала запросите привязку."); return ConversationHandler.END
    await update.message.reply_text("Какой чек? Напишите uzcard или humo:"); return RC_TYPE
async def rc_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['ct']=update.message.text.strip().lower(); await update.message.reply_text("Смена: kunduzgi или kechgi:"); return RC_SHIFT
async def rc_shift(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['sh']=update.message.text.strip(); await update.message.reply_text("Дата (ГГГГ-ММ-ДД):"); return RC_DATE
async def rc_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['dt']=update.message.text.strip(); await update.message.reply_text("Отправьте фото чека:"); return RC_PHOTO
async def rc_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d=context.user_data; a=get_assign(update.effective_user.id); fid=update.message.photo[-1].file_id
    c=db(); c.execute("INSERT INTO receipts (user_id,pharmacy,card_type,shift,report_date,file_id,submitter,created) VALUES (?,?,?,?,?,?,?,?)",(update.effective_user.id,a['pharmacy'],d['ct'],d['sh'],d['dt'],fid,a['display_name'],datetime.datetime.now().isoformat())); c.commit(); c.close()
    await update.message.reply_text("✅ Чек отправлен.", reply_markup=MAIN)
    if ADMIN_ID:
        try: await context.bot.send_photo(chat_id=ADMIN_ID, photo=fid, caption=f"🧾 {d['ct']} чек\nАптека №{a['pharmacy']}\nКто: {a['display_name']}\nСмена: {d['sh']} | Дата: {d['dt']}")
        except: pass
    return ConversationHandler.END

# --- Admin ---
async def admin_reports(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    c=db(); rows=c.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 20").fetchall(); c.close()
    if not rows: await update.message.reply_text("Отчетов пока нет."); return
    txt="📊 Последние отчеты:\n\n"
    for r in rows: txt+=f"№{r['id']} | Аптека {r['pharmacy']} | {r['report_date']} {r['shift']}\nНалич: {r['cash']} | Uz: {r['uzcard']} | HUMO: {r['humo']} | Расход: {r['expense']} - {r['expense_reason']}\n\n"
    await update.message.reply_text(txt)
async def admin_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    args=context.args; date=args[0] if args else datetime.date.today().isoformat()
    c=db(); rows=c.execute("SELECT * FROM reports WHERE report_date=?", (date,)).fetchall(); c.close()
    txt=f"📊 Итог за {date}\n\n"; tot_c=tot_u=tot_h=tot_e=0
    # group by pharmacy
    from collections import defaultdict
    g=defaultdict(list)
    for r in rows: g[r['pharmacy']].append(r)
    for pharm in sorted(g):
        s_c=sum(x['cash'] for x in g[pharm]); s_u=sum(x['uzcard'] for x in g[pharm]); s_h=sum(x['humo'] for x in g[pharm]); s_e=sum(x['expense'] for x in g[pharm])
        tot_c+=s_c; tot_u+=s_u; tot_h+=s_h; tot_e+=s_e
        txt+=f"Аптека №{pharm}:\nНалич: {s_c} | Uzcard: {s_u} | HUMO: {s_h} | Расход: {s_e}\n\n"
    txt+=f"=== ОБЩИЙ ИТОГ ===\nНаличные: {tot_c}\nUzcard: {tot_u}\nHUMO: {tot_h}\nРасход: {tot_e}\nИтого продаж: {tot_c+tot_u+tot_h}"
    await update.message.reply_text(txt)
async def admin_pharm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    c=db(); rows=c.execute("SELECT number FROM pharmacies ORDER BY number").fetchall(); c.close()
    await update.message.reply_text("🏪 Аптеки: "+", ".join(str(r['number']) for r in rows) if rows else "Аптек пока нет. Добавьте: /addpharm_5")
async def admin_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    c=db(); rows=c.execute("SELECT * FROM requests WHERE status='pending'").fetchall(); c.close()
    if not rows: await update.message.reply_text("Новых заявок нет."); return
    for r in rows: await update.message.reply_text(f"Заявка №{r['id']}\nИмя: {r['display_name']}\nТел: {r['phone']} | Ночной: {r['night_phone']}\nАптека: {r['requested_pharmacy']} | Роль: {r['role']} | Смена: {r['shift']}\nПодтвердить: /approve_{r['id']}")
async def admin_assigns(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    c=db(); rows=c.execute("SELECT * FROM assignments").fetchall(); c.close()
    txt="👥 Привязки:\n\n"+"\n".join(f"№{r['id']} | {r['display_name']} | Аптека {r['pharmacy']} | {r['shift']} | {r['role']}" for r in rows) if rows else "Привязок нет."
    await update.message.reply_text(txt)
async def admin_receipts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    c=db(); rows=c.execute("SELECT * FROM receipts ORDER BY id DESC LIMIT 10").fetchall(); c.close()
    if not rows: await update.message.reply_text("Чеков нет."); return
    for r in rows:
        await context.bot.send_photo(chat_id=update.effective_user.id, photo=r['file_id'], caption=f"🧾 {r['card_type']} | Аптека {r['pharmacy']} | {r['report_date']} {r['shift']} | {r['submitter']}")
async def add_pharm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    try:
        n=int(update.message.text.split("_")[1]); c=db(); c.execute("INSERT OR IGNORE INTO pharmacies (number) VALUES (?)",(n,)); c.commit(); c.close(); await update.message.reply_text(f"✅ Аптека №{n} добавлена.")
    except: await update.message.reply_text("Формат: /addpharm_5")
async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    try:
        rid=int(update.message.text.split("_")[1]); c=db(); r=c.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
        if not r: await update.message.reply_text("Заявка не найдена."); return
        c.execute("INSERT INTO assignments (user_id,pharmacy,role,shift,display_name,phone) VALUES (?,?,?,?,?,?)",(r['user_id'],r['requested_pharmacy'],r['role'],r['shift'],r['display_name'],r['phone'])); c.execute("UPDATE requests SET status='approved' WHERE id=?", (rid,)); c.commit(); c.close()
        await update.message.reply_text(f"✅ Заявка №{rid} подтверждена.")
        try: await context.bot.send_message(chat_id=r['user_id'], text=f"✅ Вас привязали к аптеке №{r['requested_pharmacy']}\nСмена: {r['shift']} | Роль: {r['role']}\nТеперь нажмите /start")
        except: pass
    except: await update.message.reply_text("Формат: /approve_1")

async def my_reports(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c=db(); rows=c.execute("SELECT * FROM reports WHERE user_id=? ORDER BY id DESC LIMIT 5", (update.effective_user.id,)).fetchall(); c.close()
    if not rows: await update.message.reply_text("Ваших отчетов пока нет."); return
    txt="📊 Ваши последние отчеты:\n\n"
    for r in rows: txt+=f"№{r['id']} | {r['report_date']} {r['shift']} | Аптека {r['pharmacy']}\nНалич: {r['cash']} | Uz: {r['uzcard']} | HUMO: {r['humo']}\n\n"
    await update.message.reply_text(txt)

async def daily_job(context: ContextTypes.DEFAULT_TYPE):
    # 07:00 daily - job_queue runs, sends summary for yesterday
    if not ADMIN_ID: return
    yesterday=(datetime.date.today()-datetime.timedelta(days=1)).isoformat()
    c=db(); rows=c.execute("SELECT * FROM reports WHERE report_date=?", (yesterday,)).fetchall(); c.close()
    from collections import defaultdict
    g=defaultdict(list)
    for r in rows: g[r['pharmacy']].append(r)
    txt=f"📊 Ежедневный итог за {yesterday}\n\n"; tc=tu=th=te=0
    for pharm in sorted(g):
        sc=sum(x['cash'] for x in g[pharm]); su=sum(x['uzcard'] for x in g[pharm]); sh=sum(x['humo'] for x in g[pharm]); se=sum(x['expense'] for x in g[pharm]); tc+=sc; tu+=su; th+=sh; te+=se
        txt+=f"Аптека №{pharm}: Налич {sc} | Uz {su} | HUMO {sh} | Расход {se}\n"
    txt+=f"\n=== ОБЩИЙ ИТОГ ===\nНалич: {tc} | Uzcard: {tu} | HUMO: {th} | Расход: {te}"
    try: await context.bot.send_message(chat_id=ADMIN_ID, text=txt)
    except: pass

def build():
    app=ApplicationBuilder().token(TOKEN).build()
    # requests
    req=ConversationHandler(entry_points=[MessageHandler(filters.Regex("^📋 Запросить привязку$"), req_start)], states={REQ_NAME:[MessageHandler(filters.TEXT & ~filters.COMMAND, req_name)], REQ_PHONE:[MessageHandler(filters.TEXT & ~filters.COMMAND, req_phone)], REQ_NIGHT:[MessageHandler(filters.TEXT & ~filters.COMMAND, req_night)], REQ_PHARM:[MessageHandler(filters.TEXT & ~filters.COMMAND, req_pharm)], REQ_ROLE:[MessageHandler(filters.TEXT & ~filters.COMMAND, req_role)], REQ_SHIFT:[MessageHandler(filters.TEXT & ~filters.COMMAND, req_shift)]}, fallbacks=[])
    rep=ConversationHandler(entry_points=[MessageHandler(filters.Regex("^📝 Отправить отчет$"), rep_start)], states={R_SHIFT:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_shift)], R_DATE:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_date)], R_CASH:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_cash)], R_UZ:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_uz)], R_HUMO:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_humo)], R_EXP:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_exp)], R_EXPREASON:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_expreason)], R_DEBT:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_debt)], R_DNAME:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_dname)], R_DPHONE:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_dphone)], R_DCOLL:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_dcoll)], R_NOTE:[MessageHandler(filters.TEXT & ~filters.COMMAND, r_note)]}, fallbacks=[])
    rc=ConversationHandler(entry_points=[MessageHandler(filters.Regex("^🧾 Чек (Uzcard|HUMO)$"), rc_start)], states={RC_TYPE:[MessageHandler(filters.TEXT & ~filters.COMMAND, rc_type)], RC_SHIFT:[MessageHandler(filters.TEXT & ~filters.COMMAND, rc_shift)], RC_DATE:[MessageHandler(filters.TEXT & ~filters.COMMAND, rc_date)], RC_PHOTO:[MessageHandler(filters.PHOTO, rc_photo)]}, fallbacks=[])
    app.add_handler(CommandHandler("start", start))
    app.add_handler(req); app.add_handler(rep); app.add_handler(rc)
    app.add_handler(MessageHandler(filters.Regex("^🏪 Аптеки$"), admin_pharm))
    app.add_handler(MessageHandler(filters.Regex("^📥 Заявки$"), admin_requests))
    app.add_handler(MessageHandler(filters.Regex("^👥 Привязки$"), admin_assigns))
    app.add_handler(MessageHandler(filters.Regex("^📊 Отчеты$"), admin_reports))
    app.add_handler(MessageHandler(filters.Regex("^📊 Итог$"), admin_summary))
    app.add_handler(MessageHandler(filters.Regex("^🧾 Чеки$"), admin_receipts))
    app.add_handler(MessageHandler(filters.Regex("^📊 Мои отчеты$"), my_reports))
    app.add_handler(CommandHandler("reports", admin_reports))
    app.add_handler(CommandHandler("summary", admin_summary))
    app.add_handler(CommandHandler("pharmacies", admin_pharm))
    app.add_handler(CommandHandler("requests", admin_requests))
    app.add_handler(CommandHandler("receipts", admin_receipts))
    app.add_handler(MessageHandler(filters.Regex(r"^/addpharm_\d+$"), add_pharm))
    app.add_handler(MessageHandler(filters.Regex(r"^/approve_\d+$"), approve))
    # daily 07:00 - Asia/Tashkent 07:00 = 02:00 UTC
    try:
        import datetime as dt
        app.job_queue.run_daily(daily_job, time=dt.time(hour=2, minute=0))
    except: pass
    return app
if __name__=="__main__":
    build().run_polling()
