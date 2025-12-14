
import asyncio, json, time, sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton

config = json.load(open("config.json", encoding="utf-8"))
ranks = json.load(open("ranks.json", encoding="utf-8"))

bot = Bot(token=config["BOT_TOKEN"])
dp = Dispatcher()

db = sqlite3.connect("database.db")
cur = db.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER,
    chat_id INTEGER,
    xp INTEGER,
    last_xp INTEGER,
    last_motivation INTEGER,
    PRIMARY KEY (user_id, chat_id)
)
""")
db.commit()

def get_rank(xp):
    for r in ranks:
        if r["min_xp"] <= xp < r["max_xp"]:
            return r
    return ranks[-1]

async def is_subscribed(user_id: int):
    try:
        member = await bot.get_chat_member(config["REQUIRED_CHAT"], user_id)
        return member.status != "left"
    except:
        return False

@dp.message(CommandStart())
async def start(msg: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📘 Инструкция", callback_data="guide")],
        [InlineKeyboardButton(text="🆘 Поддержка", url=config["SUPPORT_URL"])]
    ])
    await msg.answer("🔥 Rank Bot\nСистема рангов по активности.", reply_markup=kb)

@dp.callback_query(F.data == "guide")
async def guide(cb):
    await cb.message.answer(
        "1️⃣ Добавь бота в чат\n"
        "2️⃣ Дай ему права администратора\n"
        "3️⃣ Пользователи должны быть подписаны на основной канал\n\n"
        "Команды в чате:\n"
        "/rank — твой ранг\n"
        "/top — топ чата"
    )

@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def track(msg: Message):
    if not msg.text:
        return
    if not await is_subscribed(msg.from_user.id):
        return

    now = int(time.time())
    cur.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?)",
                (msg.from_user.id, msg.chat.id, 0, 0, 0))
    cur.execute("SELECT xp, last_xp FROM users WHERE user_id=? AND chat_id=?",
                (msg.from_user.id, msg.chat.id))
    xp, last_xp = cur.fetchone()

    if now - last_xp >= config["XP_COOLDOWN_SECONDS"]:
        xp += config["XP_PER_MESSAGE"]
        cur.execute("UPDATE users SET xp=?, last_xp=? WHERE user_id=? AND chat_id=?",
                    (xp, now, msg.from_user.id, msg.chat.id))
        db.commit()

@dp.message(Command("rank"))
async def rank_cmd(msg: Message):
    cur.execute("SELECT xp FROM users WHERE user_id=? AND chat_id=?",
                (msg.from_user.id, msg.chat.id))
    row = cur.fetchone()
    if not row:
        await msg.reply("Нет данных.")
        return
    xp = row[0]
    r = get_rank(xp)
    await msg.reply(f"🏅 {r['name']}\nУровень: {r['level']}\nXP: {xp}")

@dp.message(Command("top"))
async def top_cmd(msg: Message):
    cur.execute("SELECT xp FROM users WHERE chat_id=? ORDER BY xp DESC LIMIT 10",
                (msg.chat.id,))
    rows = cur.fetchall()
    text = "🏆 Топ активности:\n"
    for i, (xp,) in enumerate(rows, 1):
        text += f"{i}. {xp} XP\n"
    await msg.reply(text)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
