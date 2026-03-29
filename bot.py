#!/usr/bin/env python3
"""
Telegram Hatırlatıcı Botu
Railway.app üzerinde çalışır, iPhone'dan Telegram ile kullanılır.
"""

import asyncio
import logging
import os
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ─── AYARLAR ────────────────────────────────────────────────
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TIMEZONE   = ZoneInfo(os.getenv("TIMEZONE", "Europe/Istanbul"))
DB_PATH    = os.getenv("DB_PATH", "/data/reminders.db")  # Railway volume
# ────────────────────────────────────────────────────────────

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════
# VERİTABANI
# ════════════════════════════════════════════════════════════

def db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id    INTEGER NOT NULL,
                text       TEXT    NOT NULL,
                remind_at  TEXT    NOT NULL,
                sent       INTEGER DEFAULT 0,
                created_at TEXT    DEFAULT (datetime('now'))
            )
        """)
        conn.commit()


def add_reminder(chat_id: int, text: str, remind_at: datetime) -> int:
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO reminders (chat_id, text, remind_at) VALUES (?,?,?)",
            (chat_id, text, remind_at.strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        return cur.lastrowid


def list_reminders(chat_id: int):
    now = datetime.now(TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")
    with db() as conn:
        return conn.execute(
            "SELECT * FROM reminders WHERE chat_id=? AND sent=0 AND remind_at>? ORDER BY remind_at",
            (chat_id, now),
        ).fetchall()


def delete_reminder(rid: int, chat_id: int) -> bool:
    with db() as conn:
        cur = conn.execute(
            "DELETE FROM reminders WHERE id=? AND chat_id=? AND sent=0",
            (rid, chat_id),
        )
        conn.commit()
        return cur.rowcount > 0


def get_due_reminders():
    now = datetime.now(TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM reminders WHERE sent=0 AND remind_at<=?", (now,)
        ).fetchall()
        if rows:
            ids = ",".join(str(r["id"]) for r in rows)
            conn.execute(f"UPDATE reminders SET sent=1 WHERE id IN ({ids})")
            conn.commit()
        return rows


# ════════════════════════════════════════════════════════════
# ZAMAN ÇÖZÜMLEME
# ════════════════════════════════════════════════════════════

def parse_time_and_text(raw: str):
    """
    Örnekler:
      "yarın saat 09:00 doktor randevusu"
      "30 dakika sonra su iç"
      "2 saat sonra toplantı"
      "1 gün sonra ödev teslim"
      "25.07 14:30 tatil başlıyor"
      "2025-07-25 14:30 tatil"
    Döner: (datetime, metin) veya (None, None)
    """
    now = datetime.now(TIMEZONE)
    text = raw.strip()

    patterns = [
        # Göreceli
        (r"(\d+)\s*dakika?\s*sonra\b",      "min"),
        (r"(\d+)\s*saat\s*sonra\b",          "hour"),
        (r"(\d+)\s*gün\s*sonra\b",           "day"),
        # Yarın + saat
        (r"yarın\s+saat\s+(\d{1,2})[:\.](\d{2})", "tomorrow_clock"),
        (r"yarın\s+(\d{1,2})[:\.](\d{2})",        "tomorrow_clock"),
        # Yarın (saatsiz → 09:00)
        (r"\byarın\b",                             "tomorrow"),
        # Bugün + saat
        (r"bugün\s+saat\s+(\d{1,2})[:\.](\d{2})", "today_clock"),
        (r"bugün\s+(\d{1,2})[:\.](\d{2})",         "today_clock"),
        # Saat XX:XX
        (r"saat\s+(\d{1,2})[:\.](\d{2})",          "clock"),
        # GG.AA SS:DD
        (r"(\d{1,2})\.(\d{1,2})\s+(\d{1,2})[:\.](\d{2})", "date_clock"),
        # YYYY-MM-DD SS:DD
        (r"(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2})[:\.](\d{2})", "iso_clock"),
    ]

    for pattern, kind in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if not m:
            continue

        if kind == "min":
            dt = now + timedelta(minutes=int(m.group(1)))
        elif kind == "hour":
            dt = now + timedelta(hours=int(m.group(1)))
        elif kind == "day":
            dt = now + timedelta(days=int(m.group(1)))
        elif kind == "tomorrow_clock":
            h, mi = int(m.group(1)), int(m.group(2))
            dt = (now + timedelta(days=1)).replace(hour=h, minute=mi, second=0, microsecond=0)
        elif kind == "tomorrow":
            dt = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        elif kind == "today_clock":
            h, mi = int(m.group(1)), int(m.group(2))
            dt = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        elif kind == "clock":
            h, mi = int(m.group(1)), int(m.group(2))
            dt = now.replace(hour=h, minute=mi, second=0, microsecond=0)
            if dt <= now:
                dt += timedelta(days=1)
        elif kind == "date_clock":
            day, mon, h, mi = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
            year = now.year
            dt = now.replace(year=year, month=mon, day=day, hour=h, minute=mi, second=0, microsecond=0)
            if dt <= now:
                dt = dt.replace(year=year + 1)
        elif kind == "iso_clock":
            year, mon, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
            h, mi = int(m.group(4)), int(m.group(5))
            dt = now.replace(year=year, month=mon, day=day, hour=h, minute=mi, second=0, microsecond=0)
        else:
            continue

        # Zaman ifadesini metinden çıkar
        reminder_text = re.sub(pattern, "", text, flags=re.IGNORECASE).strip(" -:,.")
        if not reminder_text:
            reminder_text = "⏰ Hatırlatıcı!"

        return dt, reminder_text

    return None, None


def fmt_dt(dt_str: str) -> str:
    """'2025-07-25 14:30:00' → '25 Tem 2025, 14:30'"""
    MONTHS = ["Oca","Şub","Mar","Nis","May","Haz","Tem","Ağu","Eyl","Eki","Kas","Ara"]
    dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
    return f"{dt.day} {MONTHS[dt.month-1]} {dt.year}, {dt.hour:02d}:{dt.minute:02d}"


# ════════════════════════════════════════════════════════════
# KOMUTLAR
# ════════════════════════════════════════════════════════════

HELP_TEXT = """
🔔 *Telegram Hatırlatıcı Botu*

*Hatırlatıcı eklemek için direkt yaz:*
• `30 dakika sonra su iç`
• `2 saat sonra toplantı`
• `yarın saat 09:00 doktor randevusu`
• `yarın toplantı` _(→ sabah 09:00)_
• `bugün 18:30 spor`
• `saat 15:00 öğle yemeği`
• `25.07 14:30 tatil başlıyor`
• `1 gün sonra ödev teslim`

*Komutlar:*
/liste — Bekleyen hatırlatıcılar
/sil — Hatırlatıcı sil
/yardim — Bu menü
"""

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Merhaba! Ben hatırlatıcı botunuzum.\n\n" + HELP_TEXT,
        parse_mode="Markdown",
    )

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")

async def cmd_liste(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    rows = list_reminders(update.effective_chat.id)
    if not rows:
        await update.message.reply_text("📭 Bekleyen hatırlatıcı yok.")
        return
    lines = [f"📋 *Bekleyen Hatırlatıcılar:*\n"]
    for r in rows:
        lines.append(f"🔔 `#{r['id']}` — {fmt_dt(r['remind_at'])}\n    {r['text']}")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

async def cmd_sil(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    rows = list_reminders(update.effective_chat.id)
    if not rows:
        await update.message.reply_text("📭 Silinecek hatırlatıcı yok.")
        return
    buttons = [
        [InlineKeyboardButton(f"❌ #{r['id']} — {fmt_dt(r['remind_at'])} | {r['text'][:30]}", callback_data=f"del:{r['id']}")]
        for r in rows
    ]
    await update.message.reply_text(
        "Silmek istediğiniz hatırlatıcıyı seçin:",
        reply_markup=InlineKeyboardMarkup(buttons),
    )

async def callback_delete(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    rid = int(query.data.split(":")[1])
    if delete_reminder(rid, query.message.chat_id):
        await query.edit_message_text(f"✅ Hatırlatıcı #{rid} silindi.")
    else:
        await query.edit_message_text("⚠️ Hatırlatıcı bulunamadı veya zaten gönderildi.")

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ""
    dt, reminder_text = parse_time_and_text(text)

    if dt is None:
        await update.message.reply_text(
            "❓ Zaman ifadesi anlayamadım.\n\n"
            "Örnek: `30 dakika sonra su iç` veya `yarın saat 09:00 toplantı`\n\n"
            "/yardim ile tüm örneklere bakabilirsiniz.",
            parse_mode="Markdown",
        )
        return

    now = datetime.now(TIMEZONE)
    if dt <= now:
        await update.message.reply_text("⚠️ Bu zaman geçmişte kalıyor. Lütfen gelecek bir zaman girin.")
        return

    rid = add_reminder(update.effective_chat.id, reminder_text, dt)
    await update.message.reply_text(
        f"✅ Hatırlatıcı eklendi!\n\n"
        f"🔔 *{reminder_text}*\n"
        f"📅 {fmt_dt(dt.strftime('%Y-%m-%d %H:%M:%S'))}\n\n"
        f"_(ID: #{rid} — /sil ile iptal edebilirsiniz)_",
        parse_mode="Markdown",
    )


# ════════════════════════════════════════════════════════════
# ARKA PLAN: HATIRLATICI GÖNDER
# ════════════════════════════════════════════════════════════

async def reminder_loop(app: Application):
    """Her 30 saniyede bir gelen hatırlatıcıları kontrol eder."""
    while True:
        try:
            due = get_due_reminders()
            for r in due:
                await app.bot.send_message(
                    chat_id=r["chat_id"],
                    text=f"⏰ *Hatırlatıcı!*\n\n{r['text']}",
                    parse_mode="Markdown",
                )
                log.info(f"Gönderildi → chat={r['chat_id']} text={r['text']}")
        except Exception as e:
            log.error(f"reminder_loop hata: {e}")
        await asyncio.sleep(30)


async def post_init(app: Application):
    asyncio.create_task(reminder_loop(app))


# ════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════

def main():
    init_db()
    log.info("Bot başlatılıyor...")

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start",   cmd_start))
    app.add_handler(CommandHandler("yardim",  cmd_help))
    app.add_handler(CommandHandler("liste",   cmd_liste))
    app.add_handler(CommandHandler("sil",     cmd_sil))
    app.add_handler(CallbackQueryHandler(callback_delete, pattern=r"^del:\d+$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    log.info("Bot çalışıyor ✅")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
