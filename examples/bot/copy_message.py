from maxrubika import Bot
from maxrubika.bot.filters import *

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید
SENDER_ID = "" # سندر آیدی اکانت خود را اینجا وارد کنید

bot = Bot(TOKEN)

@bot.on_message(ChatType("group") & FromUser(SENDER_ID) & IsForwarded())
async def l(bot, event):
   await event.forward()
   await event.delete()

@bot.on_message(ChatType("group") & FromUser(SENDER_ID))
async def i(bot, event):
   await event.copy()
   await event.delete()

bot.run()