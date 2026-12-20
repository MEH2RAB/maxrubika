import asyncio, pytz
from datetime import datetime, timedelta
from maxrubika import Messenger

SESSION = "mySession" # نام سشن اکانت خود اینجا وارد شود
CHAT_LINK = "" # لینک گروه خود اینجا وارد شود

SHOW_SECONDS = True # اگر می‌خواهید ثانیه نمایش داده نشود، False وارد کنید

IRAN_TZ = pytz.timezone("Asia/Tehran")

def now_iran() -> datetime:
    return datetime.now(IRAN_TZ)

async def main():
    async with Messenger(SESSION) as app:
        chat_guid = await app.get_guid(CHAT_LINK)

        info = await app.get_group_info(chat_guid)
        name = info.group_title

        try:
            await app.edit_group_info(chat_guid, event_messages=False)
            print("✅ پیام‌های شیشه‌ای غیرفعال شد.")
        except Exception as e:
            print(f"⚠️ خطا در غیرفعال کردن پیام شیشه‌ای: {e}")

        print(f"⏳ ساعت زنده روی اسم گروه '{name}' فعال شد...")

        while True:
            current_time = now_iran()

            if SHOW_SECONDS:
                time_str = current_time.strftime("%H:%M:%S")
                new_title = f"{name} | {time_str}"
                try:
                    await app.edit_group_title(chat_guid, new_title)
                except Exception as e:
                    print(f"❌ خطا در تغییر نام گروه: {e}")
                await asyncio.sleep(1)

            else:
                time_str = current_time.strftime("%H:%M")
                new_title = f"{name} | {time_str}"
                try:
                    await app.edit_group_title(chat_guid, new_title)
                except Exception as e:
                    print(f"❌ خطا در تغییر نام گروه: {e}")

                next_minute = (current_time + timedelta(minutes=1)).replace(second=0, microsecond=0)
                await asyncio.sleep((next_minute - current_time).total_seconds())

asyncio.run(main())