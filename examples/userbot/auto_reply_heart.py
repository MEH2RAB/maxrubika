import asyncio, time
from maxrubika import Messenger
from maxrubika.client.filters import IsMe, TextEquals

SESSION = "mySession" # نام دلخواه خود را برای ساخت سشن، اینجا وارد کنید

app = Messenger(SESSION)
last_reply = {}
sleep = 90

@app.on_new_message(TextEquals(["سلام", "درود"]) & ~IsMe())
async def i(event):
    user_guid = event.author_guid

    now = time.time()
    if user_guid in last_reply:
        if now - last_reply[user_guid] < sleep:
            return
        else:
            del last_reply[user_guid]

    last_reply[user_guid] = now

    send = await event.reply("درود! ❤")

    hearts = ["🩵", "💙", "💖", "🩶", "💚", "💛", "💜", "🖤", "🤍", "🤎"]
    delay = 0.5
    total_time = 30
    steps = int(total_time / delay)

    for i in range(steps):
        heart = hearts[i % len(hearts)]
        try:
            await send.edit(f"درود! {heart}")
        except Exception:
            break
        await asyncio.sleep(delay)

app.run()