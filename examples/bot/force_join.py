from maxrubika import Bot
from maxrubika.bot.filters import IsUser
from maxrubika.bot.exceptions import NotChatMember

TOKEN = "Token" # توکن بات خود اینجا وارد شود
channel_id = "" # چت آیدی کانال اینجا وارد شود
username = "" # یوزرنیم کانال اینجا وارد شود

bot = Bot(TOKEN)
info = bot.get_chat_info(channel_id)

@bot.on_command("start", IsUser())
async def start(bot, event):
    try:
        await bot.get_chat_member(channel_id, event.sender_id)
    except NotChatMember:
        await event.reply(f"‼ **ابتدا در کانال {username} عضو شوید و سپس مجدد بات را استارت کنید.**")
        return

    await event.reply(f"✅ **عضویت شما در کانال {info.title} تایید شد.**")

bot.run()