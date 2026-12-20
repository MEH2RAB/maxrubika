from maxrubika import Messenger

SESSION = "mySession" # نام دلخواه خود را برای ساخت سشن، اینجا وارد کنید

with Messenger(SESSION) as app:
    chats = app.get_chats(show_chat_guids=True)
    guids = chats.chat_guids

    print("تعداد کل گفتگوهای شما:", chats.total)
    print("تعداد کانال‌ها:", sum(g.startswith("c0") for g in guids))
    print("تعداد گروه‌ها:", sum(g.startswith("g0") for g in guids))
    print("تعداد کاربران:", sum(g.startswith("u0") for g in guids))
    print("تعداد بات‌ها:", sum(g.startswith("b0") for g in guids))
    print("تعداد سرویس‌ها:", sum(g.startswith("s0") for g in guids))