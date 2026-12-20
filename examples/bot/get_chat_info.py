from maxrubika import Bot
from maxrubika.bot.filters import ChatType

TOKEN = "" # توکن بات خود را اینجا وارد کنید

bot = Bot(TOKEN)

@bot.on_command("start", ChatType("user"))
async def start(bot, event):
    info = await event.get_chat_info()

    first_name = getattr(info, 'first_name', '-')
    last_name = getattr(info, 'last_name', '-')
    username = getattr(info, 'username', '-')

    if username != '-':
        username = f"@{username}"

    await event.reply(f"""🔹 **نام:** {first_name}

🔸 **نام خانوادگی:** {last_name}

🔹 **نام‌کاربری:** {username}

🔸 **چت آیدی:**
`{event.chat_id}`

 🔷 **سندر آیدی:**
 `{event.author_id}`""")

@bot.on_command("start", ChatType(["group", "channel"]))
async def start_group(bot, event):
    r = await bot.get_chat_info(event.chat_id)
    await event.reply(f"🏷 **نام:** {r.title}\n\n🆔 **چت آیدی:**\n`{event.chat_id}`")

bot.run()