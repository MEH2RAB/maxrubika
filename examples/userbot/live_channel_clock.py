import asyncio, pytz
from datetime import datetime, timedelta
from maxrubika import Messenger

SESSION = "mySession" # نام سشن اکانت خود اینجا وارد شود
CHAT_LINK = "" # لینک کانال خود اینجا وارد شود

IRAN_TZ = pytz.timezone("Asia/Tehran")

def now_iran() -> datetime:
    return datetime.now(IRAN_TZ)

async def main():
    async with Messenger(SESSION) as app:
        chat_guid = await app.get_guid(CHAT_LINK)

        info = await app.get_channel_info(chat_guid)
        name = info.channel.channel_title

        print(f"⏳ ساعت زنده روی اسم کانال '{name}' فعال شد...")

        while True:
            current_time = now_iran()
            time_str = current_time.strftime("%H:%M")
            new_title = f"{name} | {time_str}"

            try:
                result = await app.edit_channel_title(chat_guid, new_title)
                msg_id = result.message_id
                await app.delete_messages(chat_guid, [msg_id])

            except Exception as e:
                print(f"❌ خطا در تغییر نام کانال: {e}")

            next_minute = (current_time + timedelta(minutes=1)).replace(second=0, microsecond=0)
            await asyncio.sleep((next_minute - current_time).total_seconds())

asyncio.run(main())