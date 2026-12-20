from maxrubika import Messenger

SESSION = "mySession" # نام دلخواه خود را برای ساخت سشن، اینجا وارد کنید

with Messenger(SESSION) as app:
    chats = app.get_chats()
    print(chats)