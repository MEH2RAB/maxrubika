from maxrubika import Bot

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید.

bot = Bot(TOKEN)
@bot.on_command("start")
async def start(bot, event):
    await event.reply("سلام، پیام شما دریافت شد.")

bot.run()