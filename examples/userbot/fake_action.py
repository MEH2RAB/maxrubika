from maxrubika import Messenger
from maxrubika.client.filters import IsMe

SESSION = "mySession" # نام سشن اکانت خود را اینجا وارد کنید

ACTIVITY = "Typing" # نوع فعالیت را اینجا وارد کنید، می‌توانید کلمه Recording برای ضبط پیام صوتی یا Uploading را برای ارسال فایل، وارد کنید

app = Messenger(SESSION)

@app.on_new_message(~IsMe())
async def i(event):
    await event.send_activity(ACTIVITY)

app.run()