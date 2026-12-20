from maxrubika import Messenger

SESSION = "mySession" # نام دلخواه خود را برای ساخت سشن، اینجا وارد کنید

PLATFORM = "pwa" # پلتفرم مورد نظر خود را اینجا وارد کنید

with Messenger(SESSION, platform=PLATFORM) as app:
    pass