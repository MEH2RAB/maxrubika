from maxrubika import Bot
from maxrubika.bot.filters import IsUser

TOKEN = "Token"  # در اینجا توکن بات خود را قرار دهید

selection_button = {
    "id": "menu",
    "type": "Selection",
    "button_text": "منوی آشنایی و ارتباط",
    "button_selection": {
        "selection_id": "branch_list_1",
        "search_type": "Local",
        "get_type": "Local",
        "is_multi_selection": False,
        "columns_count": "1",
        "title": "لطفاً یکی از گزینه‌های زیر را انتخاب کنید:",
        "items": [
            {
                "text": "مستندات کتابخانه MAXRubika",
                "image_url": "https://raw.githubusercontent.com/MEH2RAB/maxrubika/main/assets/MAXRubika%20Logo.png",
                "type": "TextImgBig"
            },
            {
                "text": "گروه کامپیوتری ها",
                "image_url": "https://i.imgur.com/5OFjAzd.png",
                "type": "TextImgBig"
            },
            {
                "text": "گروه کُد یاران | محفل برنامه‌نویسان </>",
                "image_url": "https://i.imgur.com/uWZziE6.png",
                "type": "TextImgBig"
            }
        ]
    }
}

bot = Bot(TOKEN)
@bot.on_command("start", IsUser())
async def start(bot, event):
    await event.reply(
        "سلام! به ربات ما خوش آمدید. 👋\n"
        "برای آشنایی بیشتر و دسترسی سریع، روی دکمه زیر بزنید. 👇",
        chat_keypad=[selection_button]
    )

@bot.on_new_message(IsUser())
async def ii(bot, event):
    if event.button_id == "menu" and event.text == "مستندات کتابخانه MAXRubika":
        await event.reply(
            "**کتابخانه‌ی MAXRubika - کامل‌ترین، ساده‌ترین و قدرتمند ترین کتابخانه‌ی پایتونی برای پلتفرم‌های روبیکا و شاد**\n\n"
            ">**GitHub:** https://github.com/MEH2RAB/maxrubika\n\n"
            ">**Pypi:** https://pypi.org/project/maxrubika\n\n"
            ">**مستندات:** https://MEH2RAB.github.io/maxrubika\n\n"
            ">**کانال:** https://Rubika.ir/TheMAXRubika\n\n"
            ">**سازنده:** @Online_User\n\n"
            ">**توسعه‌دهنده:** @YaserDev"
        )
    elif event.button_id == "menu" and event.text == "گروه کامپیوتری ها":
        await event.reply(
            "**لینک کانال:**\n"
            "https://rubika.ir/TheComputeriha\n\n"
            "**لینک گروه:**\n"
            "https://rubika.ir/joing/JJDIBEIJ0EZKTLLVYEQLNOXWHFICZHPS\n\n"
            "**لینک گروه در تلگرام:**\n"
            "https://t.me/TheComputeriha"
        )
    elif event.button_id == "menu" and event.text == "گروه کُد یاران | محفل برنامه‌نویسان </>":
        await event.reply(
            "**لینک کانال:**\n"
            "https://rubika.ir/CodeYaran\n\n"
            "**لینک گروه:**\n"
            "https://rubika.ir/joing/IJEJFDJB0PHSNOSZOFHKNRSUPOHEYGWU"
        )

bot.run()