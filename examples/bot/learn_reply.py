from maxrubika import Bot
from maxrubika.bot.filters import Text, TextEquals, TextMatch, IsAdmin, IsGroup

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید.

bot = Bot(TOKEN, run_all_handlers=False)

learned_pairs = {}

def get_chat_pairs(chat_id):
    if chat_id not in learned_pairs:
        learned_pairs[chat_id] = {}
    return learned_pairs[chat_id]

@bot.on_new_message(TextMatch(r"^یاد ?بگیر (.+?) بگو (.+)$") & IsAdmin() & IsGroup())
async def learn(bot, event):
    x = event.pattern_match.group(1).strip()
    y = event.pattern_match.group(2).strip()
    get_chat_pairs(event.chat_id)[x] = y
    await event.reply(f"یاد گرفتم: «{x}» ← «{y}»")

@bot.on_new_message(TextEquals(["لیست یادبگیر", "لیست یاد بگیر"]) & IsAdmin() & IsGroup())
async def list_pairs(bot, event):
    pairs = get_chat_pairs(event.chat_id)
    if not pairs:
        await event.reply("چیزی یاد نگرفتم.")
        return
    await event.reply("\n".join(f"«{k}» ← «{v}»" for k, v in pairs.items()))

@bot.on_new_message(TextEquals(["پاکسازی یادبگیر", "پاکسازی یاد بگیر"]) & IsAdmin() & IsGroup())
async def clear_pairs(bot, event):
    get_chat_pairs(event.chat_id).clear()
    await event.reply("همه را فراموش کردم.")

@bot.on_new_message(TextMatch(r"^حذف یاد ?بگیر (.+)$") & IsAdmin() & IsGroup())
async def delete_pair(bot, event):
    key = event.pattern_match.group(1).strip()
    pairs = get_chat_pairs(event.chat_id)
    if key in pairs:
        del pairs[key]
        await event.reply(f"«{key}» فراموش شد.")
    else:
        await event.reply(f"«{key}» پیدا نشد.")

@bot.on_new_message(Text(r".+") & IsGroup())
async def auto_reply(bot, event):
    text = event.text.strip()
    pairs = get_chat_pairs(event.chat_id)
    for key in sorted(pairs, key=len, reverse=True):
        if key in text:
            await event.reply(pairs[key])
            return

bot.run()