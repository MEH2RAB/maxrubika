import asyncio
from maxrubika import Bot
from maxrubika.bot.filters import IsGroup, IsAdmin, Text, MetadataType
from maxrubika.bot.exceptions import InvalidAccess

TOKEN = "Token"  # توکن بات خود را اینجا وارد کنید

LINK_PATTERN = (
    r"(?:^|\s)"
    r"(?:https?://)?"
    r"(?:www\.)?"
    r"(?:[a-z0-9-]+\.)+"
    r"(?:com|org|net|ir|io|me|co|info|xyz|site|online|app|dev|ai|tv)"
    r"(?:/[^\s]*)?"
    r"(?:\s|$)"
)

async def main():
    bot = Bot(TOKEN)

    @bot.on_message((Text(LINK_PATTERN) | MetadataType("Link")) & IsGroup() & ~IsAdmin())
    async def anti_link(bot, event):
        try:
            await event.delete()
        except InvalidAccess:
            print("بات دسترسی حذف پیام را ندارد.")

    await bot.run()

asyncio.run(main())