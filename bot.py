# -*- coding: utf-8 -*-
"""
Telegram-бот для вивчення польської мови по рівнях (A1-B2).
Підготовка до екзамену: вікторина зі словами, приклади речень, трекінг прогресу.
"""

import logging
import os
import random
import sqlite3
from contextlib import closing

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

from words_data import WORDS, LEVELS, LEVEL_NAMES

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

DB_PATH = os.environ.get("DB_PATH", "progress.db")
LEARNED_THRESHOLD = 3  # скільки правильних відповідей поспіль, щоб слово вважалось "вивченим"


# ---------- База даних ----------

def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                level TEXT DEFAULT 'A1'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS progress (
                user_id INTEGER,
                level TEXT,
                word_pl TEXT,
                correct_streak INTEGER DEFAULT 0,
                correct_total INTEGER DEFAULT 0,
                wrong_total INTEGER DEFAULT 0,
                learned INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, level, word_pl)
            )
            """
        )
        conn.commit()


def get_user_level(user_id: int) -> str:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cur = conn.execute("SELECT level FROM users WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
        if row:
            return row[0]
        conn.execute("INSERT INTO users (user_id, level) VALUES (?, ?)", (user_id, "A1"))
        conn.commit()
        return "A1"


def set_user_level(user_id: int, level: str):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute(
            "INSERT INTO users (user_id, level) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET level = excluded.level",
            (user_id, level),
        )
        conn.commit()


def record_answer(user_id: int, level: str, word_pl: str, correct: bool):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cur = conn.execute(
            "SELECT correct_streak, correct_total, wrong_total FROM progress "
            "WHERE user_id=? AND level=? AND word_pl=?",
            (user_id, level, word_pl),
        )
        row = cur.fetchone()
        streak, total_c, total_w = row if row else (0, 0, 0)

        if correct:
            streak += 1
            total_c += 1
        else:
            streak = 0
            total_w += 1

        learned = 1 if streak >= LEARNED_THRESHOLD else 0

        conn.execute(
            """
            INSERT INTO progress (user_id, level, word_pl, correct_streak, correct_total, wrong_total, learned)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, level, word_pl) DO UPDATE SET
                correct_streak = excluded.correct_streak,
                correct_total = excluded.correct_total,
                wrong_total = excluded.wrong_total,
                learned = excluded.learned
            """,
            (user_id, level, word_pl, streak, total_c, total_w, learned),
        )
        conn.commit()


def get_stats(user_id: int):
    """Повертає dict: level -> (learned_count, total_words, attempts)"""
    stats = {}
    with closing(sqlite3.connect(DB_PATH)) as conn:
        for level in LEVELS:
            total_words = len(WORDS[level])
            cur = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(correct_total),0), COALESCE(SUM(wrong_total),0) "
                "FROM progress WHERE user_id=? AND level=? AND learned=1",
                (user_id, level),
            )
            learned_count, _, _ = cur.fetchone()
            cur2 = conn.execute(
                "SELECT COALESCE(SUM(correct_total),0), COALESCE(SUM(wrong_total),0) "
                "FROM progress WHERE user_id=? AND level=?",
                (user_id, level),
            )
            c_total, w_total = cur2.fetchone()
            stats[level] = (learned_count, total_words, c_total, w_total)
    return stats


def get_unlearned_words(user_id: int, level: str):
    """Слова цього рівня, які ще не позначені як вивчені."""
    learned_words = set()
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cur = conn.execute(
            "SELECT word_pl FROM progress WHERE user_id=? AND level=? AND learned=1",
            (user_id, level),
        )
        learned_words = {r[0] for r in cur.fetchall()}
    return [w for w in WORDS[level] if w["pl"] not in learned_words]


# ---------- Хендлери команд ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    get_user_level(user_id)  # створює запис, якщо новий користувач
    text = (
        "Cześć! 👋 Я допоможу тобі вивчити польські слова та підготуватись до екзамену.\n\n"
        "Команди:\n"
        "/level — обрати рівень (A1-B2)\n"
        "/quiz — почати вікторину\n"
        "/stats — переглянути прогрес\n"
        "/help — довідка\n\n"
        "Почнімо з вибору рівня 👇"
    )
    await update.message.reply_text(text)
    await level_cmd(update, context)


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "📚 <b>Як користуватись ботом</b>\n\n"
        "1. Обери рівень командою /level (A1, A2, B1, B2)\n"
        "2. Запусти вікторину командою /quiz — бот покаже слово і 4 варіанти перекладу\n"
        "3. Обирай правильну відповідь, натискаючи кнопку\n"
        "4. Дивись прогрес командою /stats\n\n"
        "Слово вважається вивченим після 3 правильних відповідей поспіль."
    )
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def level_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton(LEVEL_NAMES[lvl], callback_data=f"setlevel:{lvl}")]
        for lvl in LEVELS
    ]
    await update.effective_chat.send_message(
        "Обери рівень підготовки:", reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def set_level_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    level = query.data.split(":")[1]
    set_user_level(update.effective_user.id, level)
    await query.edit_message_text(
        f"✅ Рівень встановлено: {LEVEL_NAMES[level]}\n\nТепер напиши /quiz, щоб почати вікторину."
    )


async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    level = get_user_level(user_id)
    await send_question(update.effective_chat.id, user_id, level, context)


async def send_question(chat_id: int, user_id: int, level: str, context: ContextTypes.DEFAULT_TYPE):
    candidates = get_unlearned_words(user_id, level) or WORDS[level]
    word = random.choice(candidates)

    # 3 неправильні варіанти + 1 правильний
    others = [w for w in WORDS[level] if w["pl"] != word["pl"]]
    distractors = random.sample(others, k=min(3, len(others)))
    options = distractors + [word]
    random.shuffle(options)

    context.chat_data["current_word"] = word
    context.chat_data["current_level"] = level

    keyboard = [
        [InlineKeyboardButton(opt["ua"], callback_data=f"answer:{opt['pl']}")]
        for opt in options
    ]
    text = f"🇵🇱 Як перекладається слово:\n\n<b>{word['pl']}</b>"
    await context.bot.send_message(
        chat_id, text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML
    )


async def answer_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id

    word = context.chat_data.get("current_word")
    level = context.chat_data.get("current_level")
    if not word:
        await query.edit_message_text("Сесія застаріла. Напиши /quiz, щоб почати заново.")
        return

    chosen_pl = query.data.split(":", 1)[1]
    correct = chosen_pl == word["pl"]
    record_answer(user_id, level, word["pl"], correct)

    if correct:
        feedback = f"✅ Правильно! <b>{word['pl']}</b> — {word['ua']}"
    else:
        feedback = f"❌ Неправильно. <b>{word['pl']}</b> означає «{word['ua']}»"

    feedback += f"\n\n<i>Приклад:</i>\n{word['ex_pl']}\n{word['ex_ua']}"

    keyboard = [[InlineKeyboardButton("➡️ Наступне слово", callback_data="next")]]
    await query.edit_message_text(
        feedback, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML
    )


async def next_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = update.effective_user.id
    level = get_user_level(user_id)
    await send_question(update.effective_chat.id, user_id, level, context)


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    stats = get_stats(user_id)
    lines = ["📊 <b>Твій прогрес</b>\n"]
    for level in LEVELS:
        learned, total, c_total, w_total = stats[level]
        pct = round(100 * learned / total) if total else 0
        lines.append(
            f"{LEVEL_NAMES[level]}: {learned}/{total} слів вивчено ({pct}%) "
            f"| ✅{c_total} ❌{w_total}"
        )
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError(
            "Не знайдено TELEGRAM_BOT_TOKEN. Додай його у змінні середовища (Railway Variables)."
        )

    init_db()

    application = Application.builder().token(token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_cmd))
    application.add_handler(CommandHandler("level", level_cmd))
    application.add_handler(CommandHandler("quiz", quiz))
    application.add_handler(CommandHandler("stats", stats_cmd))

    application.add_handler(CallbackQueryHandler(set_level_callback, pattern=r"^setlevel:"))
    application.add_handler(CallbackQueryHandler(answer_callback, pattern=r"^answer:"))
    application.add_handler(CallbackQueryHandler(next_callback, pattern=r"^next$"))

    logger.info("Бот запускається (polling)...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
