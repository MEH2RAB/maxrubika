from maxrubika import Bot
from maxrubika.bot.filters import IsJoined, IsUser

TOKEN = "Token"  # توکن بات خود را اینجا وارد کنید

chat_ids = [  # چت آیدی گفتگو های مورد نظر را اینجا وارد کنید
    "c0....",
    "g0....",
]

usernames = ["@Channel1", "@Channel2"]  # نام کاربری یا لینک گفتگوهای مورد نظر خود را اینجا وارد کنید

bot = Bot(TOKEN)
@bot.on_command("start", ~IsJoined(chat_ids), IsUser())
async def not_joined(bot, event):
    links = "\n".join(f"👉 {link}" for link in usernames)
    await event.reply(f"‼ **ابتدا در کانال‌های زیر عضو شوید و سپس مجدد بات را استارت کنید.**\n{links}")

@bot.on_command("start", IsJoined(chat_ids), IsUser())
async def joined(bot, event):
    await event.reply("✅ **عضویت شما تایید شد.**")

bot.run()