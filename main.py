
import os
import asyncio
import sqlite3
import datetime

from telethon import TelegramClient, events
from telethon.errors import FloodWaitError

# =========================
# ENV
# =========================

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
ADMIN_ID = int(os.environ["ADMIN_ID"])

DB_PATH = "stats.db"
SESSION = "session"

# =========================
# TELEGRAM
# =========================

client = TelegramClient(
    SESSION,
    API_ID,
    API_HASH
)

# =========================
# DATABASE
# =========================

db = sqlite3.connect(DB_PATH)
db.execute("""
CREATE TABLE IF NOT EXISTS chats (
    chat_id INTEGER PRIMARY KEY,
    title TEXT
)
""")

db.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT,
    chat TEXT,
    user_id INTEGER,
    text TEXT
)
""")
db.commit()


def admin(event):
    return (
        event.is_private
        and event.sender_id == ADMIN_ID
    )


def count(table):
    allowed = ("chats", "messages")
    if table not in allowed:
        return 0

    return db.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]


# =========================
# MONITOR
# =========================

@client.on(events.NewMessage(incoming=True))
async def monitor(event):
    if event.is_private:
        return

    chat_id = event.chat_id

    row = db.execute(
        "SELECT title FROM chats WHERE chat_id=?",
        (chat_id,)
    ).fetchone()

    if not row:
        return

    chat = await event.get_chat()

    db.execute("""
        INSERT INTO messages(date, chat, user_id, text)
        VALUES (?, ?, ?, ?)
    """, (
        datetime.datetime.now().isoformat(
            timespec="seconds"
        ),
        getattr(chat, "title", str(chat_id)),
        event.sender_id,
        (event.raw_text or "")[:500]
    ))
    db.commit()


# =========================
# COMMANDS
# =========================

@client.on(events.NewMessage(
    incoming=True,
    pattern=r"^/help$"
))
async def help_cmd(event):
    if not admin(event):
        return

    await event.reply(
        "🛠 USERBOT CONTROL\n\n"
        "/help — помощь\n"
        "/status — состояние\n"
        "/stats — статистика\n"
        "/chats — список чатов\n"
        "/watch ID — добавить чат\n"
        "/unwatch ID — удалить чат\n"
        "/logs — последние сообщения"
    )


@client.on(events.NewMessage(
    incoming=True,
    pattern=r"^/status$"
))
async def status_cmd(event):
    if not admin(event):
        return

    await event.reply(
        "🟢 SYSTEM ONLINE\n\n"
        f"Отслеживаемых чатов: {count('chats')}\n"
        f"Сообщений сохранено: {count('messages')}"
    )


@client.on(events.NewMessage(
    incoming=True,
    pattern=r"^/stats$"
))
async def stats_cmd(event):
    if not admin(event):
        return

    total = count("messages")
    chats = count("chats")

    await event.reply(
        "📊 СТАТИСТИКА\n\n"
        f"Сообщений: {total}\n"
        f"Чатов: {chats}"
    )


@client.on(events.NewMessage(
    incoming=True,
    pattern=r"^/chats$"
))
async def chats_cmd(event):
    if not admin(event):
        return

    rows = db.execute(
        "SELECT chat_id, title FROM chats"
    ).fetchall()

    if not rows:
        await event.reply("Список чатов пуст.")
        return

    result = "📡 МОНИТОРИНГ\n\n"

    for chat_id, title in rows:
        result += f"• {title}\nID: {chat_id}\n\n"

    await event.reply(result[:4000])


@client.on(events.NewMessage(
    incoming=True,
    pattern=r"^/watch (-?\d+)$"
))
async def watch_cmd(event):
    if not admin(event):
        return

    chat_id = int(event.pattern_match.group(1))

    try:
        entity = await client.get_entity(chat_id)

        title = getattr(
            entity, "title", str(chat_id)
        )

        db.execute(
            "INSERT OR REPLACE INTO chats VALUES (?, ?)",
            (entity.id, title)
        )
        db.commit()

        await event.reply(
            f"✅ Добавлен: {title}"
        )

    except Exception as e:
        await event.reply(
            f"❌ Ошибка: {str(e)[:200]}"
        )


@client.on(events.NewMessage(
    incoming=True,
    pattern=r"^/unwatch (-?\d+)$"
))
async def unwatch_cmd(event):
    if not admin(event):
        return

    chat_id = int(event.pattern_match.group(1))

    db.execute(
        "DELETE FROM chats WHERE chat_id=?",
        (chat_id,)
    )
    db.commit()

    await event.reply("✅ Чат удалён.")


@client.on(events.NewMessage(
    incoming=True,
    pattern=r"^/logs$"
))
async def logs_cmd(event):
    if not admin(event):
        return

    rows = db.execute("""
        SELECT date, chat, text
        FROM messages
        ORDER BY id DESC
        LIMIT 10
    """).fetchall()

    if not rows:
        await event.reply("Записей пока нет.")
        return

    result = "📋 ПОСЛЕДНИЕ СООБЩЕНИЯ\n\n"

    for date, chat, text in rows:
        result += (
            f"🕒 {date}\n"
            f"📍 {chat}\n"
            f"{text[:150]}\n\n"
        )

    await event.reply(result[:4000])


# =========================
# START
# =========================

async def main():
    await client.start()

    me = await client.get_me()

    if me.id != ADMIN_ID:
        raise RuntimeError(
            "ADMIN_ID не совпадает с аккаунтом!"
        )

    print(
        f"Авторизован: {me.first_name} "
        f"(@{me.username})"
    )

    print("USERBOT ONLINE")

    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
