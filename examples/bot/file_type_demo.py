from maxrubika import Bot
from maxrubika.bot.filters import IsFile, IsSticker

TOKEN = "Token"  # توکن بات خود را اینجا وارد کنید

FILE_TYPE_FA = {
    "file": "فایل",
    "image": "تصویر",
    "video": "ویدئو",
    "music": "موسیقی",
    "voice": "پیام صوتی",
    "sticker": "استیکر"
}

bot = Bot(TOKEN)

@bot.on_new_message(IsFile() | IsSticker())
async def file_type(bot, event):
    raw = event.file_type
    fa = FILE_TYPE_FA.get(raw, raw)
    await event.reply(f"نوع این پیام، {fa} است.")

bot.run()