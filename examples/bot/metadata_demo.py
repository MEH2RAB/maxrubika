from maxrubika import Bot

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید

bot = Bot(TOKEN)

@bot.on_command("start")
async def send_metadata(bot, event):
    await event.reply("**درود، به کتابخانه‌ی __MAXRubika__ خوش آمدید!**\n\n>کاملترین، ساده‌ترین و قدرتمندترین کتابخانه برای تعامل با ||پیام‌رسان‌های --روبیکا-- و --شاد--||\n\n**برای نصب، دستور زیر را وارد کنید:**\n`pip install maxrubika`\n\nبرای مشاهده مستندات، روی این [کلمه](https://MEH2RAB.GitHub.io/maxrubika) کلیک کنید.")

bot.run()