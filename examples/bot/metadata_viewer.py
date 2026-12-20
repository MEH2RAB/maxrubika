from maxrubika import Bot
from maxrubika.bot.filters import HasMetadata

TOKEN = "TOKEN" # توکن بات خود را اینجا وارد کنید

METADATA_FA = {
    "Bold": "برجسته",
    "Italic": "کج",
    "Strike": "خط‌خورده",
    "Underline": "زیرخط‌دار",
    "Quote": "نقل‌قول",
    "Mono": "تکی (مونو)",
    "Spoiler": "اسپویلر",
    "Pre": "کپی کد",
    "Link": "هایپرلینک",
    "MentionText": "منشن"
}

bot = Bot(TOKEN)

@bot.on_new_message(HasMetadata())
async def md(bot, event):
    types = "\n".join(f"• {METADATA_FA.get(m, m)}" for m in event.metadata_types)
    await event.reply(f"متادیتاهای استفاده‌شده در متن ارسالی:\n{types}")

bot.run()