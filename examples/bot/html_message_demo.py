from maxrubika import Bot

TOKEN = "Token"  # توکن بات خود را اینجا وارد کنید

bot = Bot(TOKEN)

@bot.on_command("start")
async def send_html_message(bot, event):
    await event.reply(
        "<b>درود، به کتابخانه‌ی <i>MAXRubika</i> خوش آمدید!</b>\n\n"
        "<blockquote>کاملترین، ساده‌ترین و قدرتمندترین کتابخانه برای تعامل با "
        "<tg-spoiler>پیام‌رسان‌های <s>روبیکا</s> و <s>شاد</s></tg-spoiler></blockquote>\n\n"
        "<b>برای نصب، دستور زیر را وارد کنید:</b>\n"
        "<code>pip install maxrubika</code>\n\n"
        "برای مشاهده مستندات، روی این "
        "<a href=\"https://MEH2RAB.GitHub.io/maxrubika\">کلمه</a> کلیک کنید.",
        parse_mode="html"
    )

bot.run()