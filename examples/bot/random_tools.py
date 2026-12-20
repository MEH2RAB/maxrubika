from maxrubika import Bot
from maxrubika.bot.filters import Text
import random

bot = Bot("Token") # توکن بات خود را اینجا وارد کنید

@bot.on_message(Text("^تاس"))
async def roll_dice(bot, event):
    dice = ["⚀", "⚁", "⚂", "⚃", "⚄", "⚅"]
    result = random.choice(dice)
    await event.reply(result)

@bot.on_message(Text("^سکه"))
async def coin(bot, event):
    result = random.choice(["🪙 شیر", "🪙 خط"])
    await event.reply(result)

@bot.on_message(Text("^عدد"))
async def random_number(bot, event):
    num = random.randint(1, 100)
    await event.reply(f"🔢 {num}")

bot.run()