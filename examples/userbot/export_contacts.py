import json
from maxrubika import Messenger

SESSION = "mySession" # نام سشن اکانت خود را اینجا وارد کنید.
OUTPUT = "contacts" # نام دلخواه برای فایل را اینجا وارد کنید.

with Messenger(SESSION, as_dict=True) as app:
    contacts = app.get_contacts(show_user_guids=True, show_phone_numbers=True)

    total = contacts["total"]

    with open(f"{OUTPUT}.json", "w", encoding="utf-8") as f:
        json.dump(contacts, f, ensure_ascii=False, indent=4)

    print(f"مخاطبین با موفقیت در فایل {OUTPUT}.json ذخیره شدند.\nتعداد مخاطبین ذخیره شده در اکانت شما: {total}")