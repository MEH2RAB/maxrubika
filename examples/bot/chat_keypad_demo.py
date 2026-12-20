from maxrubika import Bot
from maxrubika.bot.filters import ButtonID, IsUser

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید

MAIN_KEYPAD = [
    [("📚 مستندات", "docs")],
    [("🧩 افزونه‌ها", "plugins"), ("🔗 لینک‌ها", "links")],
    [("❌ بستن منو", "close")],
]

DOCS_KEYPAD = [
    [("📘 شروع سریع", "quick_start")],
    [("🛠 راهنمای توابع", "api_guide")],
    [("🔙 بازگشت", "back")],
]

bot = Bot(TOKEN)

@bot.on_command("start", IsUser())
async def start(bot, event):
    await event.reply(
        "**به ربات مستندات MAXRubika خوش آمدید.**\n\nبرای مشاهده هر بخش، یکی از دکمه‌های زیر را انتخاب کنید:",
        chat_keypad=MAIN_KEYPAD,
    )

@bot.on_chat_keypad(ButtonID("docs"))
async def show_docs(bot, event):
    await event.reply("یکی از گزینه‌های زیر را انتخاب کنید:", chat_keypad=DOCS_KEYPAD)

@bot.on_chat_keypad(ButtonID("quick_start"))
async def quick_start(bot, event):
    await event.reply(
        "**شروع سریع**\n\n"
        "برای نصب کتابخانه دستور زیر را اجرا کنید:\n"
        ">`pip install maxrubika`\n\n"
        "سپس یک ربات ساده بسازید:\n"
        r"""```from maxrubika import Bot

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید.

bot = Bot(TOKEN)
@bot.on_command("start")
async def start(bot, event):
    await event.reply("سلام، پیام شما دریافت شد.")

bot.run()```""",
    )

@bot.on_chat_keypad(ButtonID("api_guide"))
async def api_guide(bot, event):
    await event.reply(
        "**راهنمای توابع**\n\n"
        "برای مشاهده مستندات کامل به سایت زیر مراجعه کنید:\n"
        "https://MAXRubika.MAX-Server.ir",
    )

@bot.on_chat_keypad(ButtonID("plugins"))
async def plugins(bot, event):
    await event.reply("**افزونه‌ها**\n\nاین بخش به‌زودی تکمیل می‌شود.")

@bot.on_chat_keypad(ButtonID("links"))
async def links(bot, event):
    await event.reply(
        "**لینک‌های مفید**\n\n"
        "• گیت‌هاب:\nhttps://github.com/MEH2RAB/maxrubika\n\n"
        "• کانال:\nhttps://Rubika.ir/TheMAXRubika\n\n"
        "• مستندات:\nhttps://MAXRubika.MAX-Server.ir\n\n"
        "• گروه‌ها:\nhttps://rubika.ir/joing/IJEJFDJB0PHSNOSZOFHKNRSUPOHEYGWU\nhttps://rubika.ir/joing/+BCAJJIFFE0OGUZNPCENLSBKFMIYYKCMY"
    )

@bot.on_chat_keypad(ButtonID("close"))
async def close_menu(bot, event):
    await bot.remove_chat_keypad(event.chat_id)
    await event.reply("منو بسته شد. برای باز کردن دوباره، دستور /start را بفرستید.")

@bot.on_chat_keypad(ButtonID("back"))
async def back_to_menu(bot, event):
    await event.reply("یکی از گزینه‌های زیر را انتخاب کنید:", chat_keypad=MAIN_KEYPAD)

bot.run()