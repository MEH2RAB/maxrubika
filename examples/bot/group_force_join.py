import asyncio
import time
from maxrubika import Bot
from maxrubika.bot.filters import IsGroup, IsJoined, FromChat

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید

CHANNEL_LINK = ["@TheMAXRubika", "@TheProgrammer"] # نام کاربری کانال‌های مورد نظر را اینجا وارد کنید

GROUP_ID = "g0..." # چت آیدی گروه خود را اینجا وارد کنید

bot = Bot(TOKEN)
info = bot.get_chat_info(GROUP_ID)
channels = "\n".join(f"👉 {link}" for link in CHANNEL_LINK)
sleep = 100
warned_users = {}

@bot.on_new_message(IsGroup() & ~IsJoined(CHANNEL_LINK) & FromChat(GROUP_ID))
async def not_joined(bot, event):
    chat_id = event.chat_id
    author_id = event.author_id
    now = time.time()

    last_warn = warned_users.get(chat_id, {}).get(author_id, 0)

    if now - last_warn < sleep:
        await event.delete()
        return

    warned_users.setdefault(chat_id, {})[author_id] = now

    await event.delete()

    warn = await bot.send_message(
        chat_id,
        f"⚠ **[کاربر گرامی]({author_id})**\n\n"
        f"برای ارسال پیام در گروه {info.title} ابتدا در کانال‌های زیر عضو شوید:\n\n"
        f"{channels}"
    )

    asyncio.create_task(bot.auto_delete_message(event.chat_id, warn.message_id, 60))

bot.run()