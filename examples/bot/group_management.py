import json, os, re, time, asyncio, random

from maxrubika import Bot
from maxrubika.bot.filters import TextEquals as Text, TextMatch, IsAdmin, IsGroup, IsReply
from maxrubika.bot.exceptions import InvalidAccess, NotChatMember, MessageTooLong

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید

bot = Bot(TOKEN, save_messages=True)

Admins = IsAdmin()
Groups = IsGroup()
Reply = IsReply()

muted = {}
disabled = set()
locks = {}
warnings = {}
filtered = {}
exempt = {}
learned = {}
max_warnings = {}
auto_warn = set()
non_admin_cache = {}
tag_users = {}

ADMIN_CACHE_TTL = 600
MAX_WARNINGS_DEFAULT = 5
PAGE_SIZE = 25
DATA_FILE = "data.json"
_save_lock = asyncio.Lock()

USERNAME_RE = re.compile(r"@[A-Za-z0-9_]{3,}")
LINK_RE = re.compile(
    r"("
    r"(https?://|ftp://)"
    r"|www\."
    r"|t\.me/|telegram\.me/|telegram\.dog/"
    r"|rubika\.ir/|web\.rubika\.ir/"
    r"|[a-z0-9-]+\.(com|net|org|ir|io|me|co|xyz|info|site|online|app|dev|ly|to|cc|tv|link|click|shop|store|blog|news|pro|top|space|website|fun|live|life|world|today|tech|ai)(/|\b)"
    r"|\b\d{1,3}(\.\d{1,3}){3}\b"
    r")",
    re.IGNORECASE
)

BAD_WORDS = ["احمق", "بیشعور", "عوضی"] # کلمات نامناسب و فحاشی را اینجا وارد کنید

LOCK_TYPES = {
    "عکس": "image", "تصویر": "image",
    "ویدیو": "video", "ویدئو": "video", "فیلم": "video",
    "ویس": "voice", "پیام صوتی": "voice", "پیام‌صوتی": "voice",
    "موزیک": "music", "موسیقی": "music",
    "فایل": "file",
    "استیکر": "sticker",
    "گیف": "video",
    "متن": "text", "پیام متنی": "text", "پیام‌متنی": "text",
    "نظرسنجی": "poll",
    "لوکیشن": "location",
    "یوزرنیم": "username",
    "لینک": "link",
    "فوروارد": "forward",
    "فوروارد کاربر": "forward_user",
    "فوروارد کانال": "forward_channel",
    "فوروارد بات": "forward_bot",
    "متادیتا": "metadata",
    "فحش": "badword",
    "گروه": "group"
}

FA_TO_TYPE = {
    "image": "عکس", "video": "ویدیو", "voice": "ویس", "music": "موزیک",
    "file": "فایل", "sticker": "استیکر", "text": "متن", "poll": "نظرسنجی",
    "location": "لوکیشن", "username": "یوزرنیم", "link": "لینک",
    "forward": "فوروارد", "forward_user": "فوروارد از کاربر",
    "forward_channel": "فوروارد از کانال", "forward_bot": "فوروارد از بات",
    "metadata": "متادیتا", "badword": "فحش", "group": "گروه",
    "filtered_word": "کلمه فیلترشده"
}

LOCK_META = {
    "group": ("🔒", "قفل گروه"),
    "text": ("💬", "قفل پیام متنی"),
    "image": ("🖼", "قفل عکس"),
    "video": ("🎬", "قفل ویدیو"),
    "voice": ("🎤", "قفل ویس"),
    "music": ("🎵", "قفل موسیقی"),
    "file": ("📁", "قفل فایل"),
    "sticker": ("🎨", "قفل استیکر"),
    "poll": ("📊", "قفل نظرسنجی"),
    "location": ("📍", "قفل موقعیت مکانی"),
    "username": ("🔖", "قفل یوزرنیم"),
    "link": ("🔗", "قفل لینک"),
    "forward": ("📨", "قفل فوروارد"),
    "forward_user": ("👤", "قفل فوروارد از کاربر"),
    "forward_channel": ("📢", "قفل فوروارد از کانال"),
    "forward_bot": ("🤖", "قفل فوروارد از بات"),
    "metadata": ("📝", "قفل متادیتا"),
    "badword": ("🚫", "قفل فحش")
}

LOCK_ORDER = [
    "group", "link", "username", "badword", "forward", "forward_channel", "forward_user",
    "forward_bot", "sticker", "poll", "location", "text", "image", "video",
    "voice", "music", "file", "metadata"
]

MANAGEMENT_HELP = (
    "**مدیریت بات:**\n"
    "• روشن — روشن کردن بات\n"
    "• خاموش — خاموش کردن بات\n"
    "• وضعیت / پنل — نمایش وضعیت گروه\n\n"
    "**مدیریت کاربران (با ریپلای):**\n"
    "• بن — بن کردن کاربر\n"
    "• آنبن — آنبن کردن کاربر\n"
    "• سکوت — سکوت کاربر\n"
    "• لغو سکوت / آنسکوت — لغو سکوت\n"
    "• اخطار — دادن اخطار\n"
    "• تعداد اخطار — نمایش تعداد اخطار کاربر\n"
    "• حذف اخطار — کم کردن یک اخطار\n"
    "• پاکسازی اخطار — پاک کردن اخطارهای کاربر\n"
    "• پاکسازی همه اخطارها — پاک کردن اخطارهای گروه\n"
    "• حذف پیام — حذف پیام ریپلای‌شده\n"
    "• حداکثر اخطار <عدد> — تعیین حداکثر اخطار گروه\n"
    "• اخطار خودکار روشن / خاموش — فعال/غیرفعال کردن اخطار خودکار\n"
    "• تگ <عدد> — تگ کردن کاربران (پیش‌فرض ۳۰۰ نفر)\n\n"
    "**معافیت (با ریپلای):**\n"
    "• معاف — معاف کردن کاربر از قفل‌ها و فیلترها\n"
    "• حذف معاف — حذف معافیت کاربر\n"
    "• لیست معاف — نمایش لیست معاف‌ها\n"
    "• پاکسازی لیست معاف — پاک کردن لیست معاف‌ها\n\n"
    "**لیست‌ها:**\n"
    "• لیست سکوت — نمایش کاربران سکوت‌شده\n"
    "• لیست اخطار — نمایش کاربران دارای اخطار\n"
    "• لیست فیلتر — نمایش کلمات فیلترشده\n\n"
    "**قفل‌ها:**\n"
    "• قفل <نوع> — فعال کردن قفل\n"
    "• بازکردن <نوع> — غیرفعال کردن قفل\n"
    "• قفل گروه — قفل کامل گروه\n"
    "• بازکردن گروه / باز کردن گروه / گروه باز — باز کردن گروه\n\n"
    "**فیلتر کلمات:**\n"
    "• فیلتر کردن <کلمه> — افزودن کلمه به فیلتر\n"
    "• حذف فیلتر <کلمه> — حذف کلمه از فیلتر\n"
    "• پاکسازی لیست فیلتر — پاک کردن لیست\n\n"
    "**یادگیری:**\n"
    "• یادبگیر <متن> بگو <پاسخ> — یاد دادن پاسخ\n"
    "• حذف یادبگیر <متن> — حذف از لیست\n"
    "• لیست یادبگیر — نمایش لیست\n"
    "• پاکسازی یادبگیر — پاک کردن لیست\n\n"
    "**آمار:**\n"
    "• آمار گروه — آمار کلی گروه\n\n"
    "**نوع‌های قفل:**\n"
    "عکس، ویدیو، ویس، موزیک، فایل، استیکر، گیف، متن، نظرسنجی، لوکیشن، "
    "یوزرنیم، لینک، فوروارد، فوروارد کاربر، فوروارد کانال، فوروارد بات، "
    "متادیتا، فحش، گروه"
)

OTHER_HELP = (
    "**سایر دستورات:**\n"
    "• تاس — انداختن تاس\n"
    "• سکه — شیر یا خط\n"
    "• عدد — عدد تصادفی ۱ تا ۱۰۰\n"
    "• سندر آیدی (با ریپلای روی پیام کاربر) — نمایش سندر آیدی کاربر مورد نظر\n"
    "• سندر آیدی من — نمایش سندر آیدی خودتان\n"
    "• آمارم / آمار من — آمار خودتان\n"
    "• آمارش / آمار کاربر (با ریپلای روی پیام کاربر) — آمار کاربر"
)

def chunks(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]

def get_max_warnings(chat_id):
    return max_warnings.get(chat_id, MAX_WARNINGS_DEFAULT)

def format_stats(stats):
    if not stats:
        return "📊 **آمار در دسترس نیست.**"
    return (
        f"📨 **کل پیام‌ها:** {stats.get('total_messages')}\n"
        f"💬 **تعداد پیام‌های متنی:** {stats.get('text_messages')}\n"
        f"🖼 **تعداد تصاویر:** {stats.get('image_messages')}\n"
        f"🎬 **تعداد ویدئوها:** {stats.get('video_messages')}\n"
        f"🎙 **تعداد پیام‌های صوتی:** {stats.get('voice_messages')}\n"
        f"🎵 **تعداد موسیقی‌ها:** {stats.get('music_messages')}\n"
        f"🎨 **تعداد استیکرها:** {stats.get('sticker_messages')}\n"
        f"📊 **تعداد نظرسنجی‌ها:** {stats.get('poll_messages')}\n"
        f"🏷 **تعداد موقعیت‌های مکانی:** {stats.get('location_messages')}\n"
        f"✏️ **تعداد پیام‌های ویرایش‌شده:** {stats.get('edited_messages')}\n"
        f"🗑 **تعداد پیام‌های حذف‌شده:** {stats.get('deleted_count')}\n"
        f"✏️ **تعداد دفعات کل ویرایش‌ها:** {stats.get('total_edits')}\n"
        f"👤 **تعداد پیام‌های فوروارد شده از کاربر:** {stats.get('forwarded_from_user_messages')}\n"
        f"📢 **تعداد پیام‌های فوروارد شده از کانال:** {stats.get('forwarded_from_channel_messages')}\n"
        f"🤖 **تعداد پیام‌های فوروارد شده از بات:** {stats.get('forwarded_from_bot_messages')}\n"
        f"🔁 **تعداد کل پیام‌های فوروارد شده:** {stats.get('forwarded_messages')}\n"
        f"↩️ **تعداد پیام‌های ریپلای شده:** {stats.get('reply_messages')}"
    )

async def load_data():
    global muted, disabled, locks, warnings, filtered, exempt, learned, max_warnings, auto_warn, tag_users
    if not os.path.exists(DATA_FILE):
        return
    try:
        async with _save_lock:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
        muted = d.get("muted", {})
        disabled = set(d.get("disabled", []))
        locks = {cid: set(t) for cid, t in d.get("locks", {}).items()}
        warnings = d.get("warnings", {})
        filtered = d.get("filtered", {})
        exempt = d.get("exempt", {})
        learned = d.get("learned", {})
        max_warnings = d.get("max_warnings", {})
        auto_warn = set(d.get("auto_warn", []))
        tag_users = d.get("tag_users", {})
    except (json.JSONDecodeError, OSError):
        pass

async def save_data():
    data = {
        "muted": muted,
        "disabled": list(disabled),
        "locks": {cid: list(t) for cid, t in locks.items()},
        "warnings": warnings,
        "filtered": filtered,
        "exempt": exempt,
        "learned": learned,
        "max_warnings": max_warnings,
        "auto_warn": list(auto_warn),
        "tag_users": tag_users,
    }
    async with _save_lock:
        tmp = DATA_FILE + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, DATA_FILE)
        except OSError:
            pass

def detect_type(event):
    if event.is_sticker:
        return "sticker"
    if event.is_poll:
        return "poll"
    if event.is_location:
        return "location"
    if event.file_type:
        return event.file_type
    if event.is_text:
        return "text"
    return None

def contains_filtered(text, words):
    if not text or not words:
        return False
    lower = text.lower()
    return any(w.lower() in lower for w in words if w)

async def is_admin_smart(chat_id, user_id):
    now = time.time()
    cached = non_admin_cache.get(chat_id, {}).get(user_id, 0)
    if now - cached < ADMIN_CACHE_TTL:
        return False
    try:
        result = await bot.member_is_admin(chat_id, user_id)
    except NotChatMember:
        result = False
    if not result:
        non_admin_cache.setdefault(chat_id, {})[user_id] = now
    else:
        non_admin_cache.get(chat_id, {}).pop(user_id, None)
    return result

async def cleanup_cache():
    while True:
        await asyncio.sleep(3600)
        now = time.time()
        for cid in list(non_admin_cache.keys()):
            for uid in list(non_admin_cache[cid].keys()):
                if now - non_admin_cache[cid][uid] > ADMIN_CACHE_TTL * 2:
                    del non_admin_cache[cid][uid]
            if not non_admin_cache[cid]:
                del non_admin_cache[cid]

async def apply_auto_warning(chat_id, author_id, reason_type):
    if chat_id not in auto_warn:
        return
    if author_id in exempt.get(chat_id, []):
        return
    if chat_id not in warnings:
        warnings[chat_id] = {}
    max_w = get_max_warnings(chat_id)
    count = warnings[chat_id].get(author_id, 0) + 1
    reason = FA_TO_TYPE.get(reason_type, reason_type)
    if count >= max_w:
        warnings[chat_id].pop(author_id, None)
        await save_data()
        try:
            await bot.ban_member(chat_id=chat_id, sender_id=author_id)
            await bot.send_message(
                chat_id,
                f"⚠️ **[کاربر مورد نظر]({author_id}) به علت ارسال {reason} به دلیل دریافت {max_w} اخطار از گروه بن شد.**"
            )
        except InvalidAccess:
            pass
        return
    warnings[chat_id][author_id] = count
    await save_data()
    await bot.send_message(
        chat_id,
        f"⚠️ **[کاربر گرامی]({author_id}) شما به علت ارسال {reason} ({count}/{max_w}) اخطار دریافت کرده‌اید.**"
    )

async def send_long_message(chat_id, text, reply_to_message_id=None, max_len=3000):
    try:
        if reply_to_message_id:
            await bot.send_message(chat_id, text, reply_to_message_id=reply_to_message_id)
        else:
            await bot.send_message(chat_id, text)
        return
    except MessageTooLong:
        pass

    parts = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > max_len:
            parts.append(current)
            current = line
        else:
            current = current + "\n" + line if current else line
    if current:
        parts.append(current)

    for i, part in enumerate(parts):
        await asyncio.sleep(0.5)
        try:
            if reply_to_message_id and i == 0:
                await bot.send_message(chat_id, part, reply_to_message_id=reply_to_message_id)
            else:
                await bot.send_message(chat_id, part)
        except MessageTooLong:
            mid = len(part) // 2
            await bot.send_message(chat_id, part[:mid])
            await asyncio.sleep(0.3)
            await bot.send_message(chat_id, part[mid:])

def parse_tag_count(text):
    parts = text.split()
    if len(parts) > 1 and parts[1].isdigit():
        count = int(parts[1])
        if count == 0:
            return None, "❌ **تعداد تگ نمی‌تواند ۰ باشد!**\nلطفاً عددی بین ۱ تا ۳۰۰ وارد کنید."
        if count > 300:
            return None, "❌ **حداکثر تعداد برای تگ کردن ۳۰۰ نفر است!**\nلطفاً عددی بین ۱ تا ۳۰۰ وارد کنید."
        return count, None
    return 300, None

def generate_tags(users, count):
    positive_texts = [
        "سلام", "درود", "چه خبر؟", "خوبی؟", "چطوری؟",
        "عزیزم", "جانم", "گلم", "عشقم", "رفیق",
        "دوست خوبم", "نازنین", "مهربون", "زیبا", "خوشگل",
        "دلبر", "قشنگ", "استاد", "ماه من", "ستاره",
        "آفتاب", "شاهزاده", "سلطان", "دوست داشتنی",
        "خوش اخلاق", "بهترینی", "یک دونه‌ای", "ناز",
        "برادر", "خواهر", "ویژه", "خاص", "قهرمان"
    ]
    emojis = ["❤️", "🌹", "💫", "✨", "🌸", "💝", "🌟", "💗", "🌺", "💕"]
    selected = random.sample(users, min(count, len(users)))
    tags = []
    for user in selected:
        text = random.choice(positive_texts)
        emoji = random.choice(emojis)
        tags.append(f"[{text} {emoji}]({user})")
    return tags

def chunk_tags(tags, max_per_message=30, per_line=3):
    messages = []
    for i in range(0, len(tags), max_per_message):
        chunk = tags[i:i + max_per_message]
        lines = [" | ".join(chunk[j:j + per_line]) for j in range(0, len(chunk), per_line)]
        messages.append("\n".join(lines))
    return messages

async def send_tag_messages(chat_id, msg_id, tags, count):
    messages = chunk_tags(tags)
    first_msg = f"✅ **{count} نفر تگ شدند:**\n\n{messages[0]}"
    await bot.send_message(chat_id, first_msg, reply_to_message_id=msg_id)
    for msg in messages[1:]:
        await asyncio.sleep(1)
        await bot.send_message(chat_id, msg, reply_to_message_id=msg_id)

async def handle_tag(bot, event):
    chat_id = event.chat_id
    author_id = event.author_id
    if chat_id not in tag_users:
        tag_users[chat_id] = []
    users = [u for u in tag_users[chat_id] if u != author_id]
    if not users:
        await event.reply("❌ **هیچ کاربری به جز شما در گروه ثبت نشده است!**")
        return
    count, err = parse_tag_count(event.text or "")
    if err:
        await event.reply(err)
        return
    tags = generate_tags(users, count)
    msg_id = event.reply_to_message_id if event.reply_to_message_id else event.msg_id
    await send_tag_messages(chat_id, msg_id, tags, len(tags))

@bot.middleware()
async def process_all(bot, event, call_next):
    chat_id = event.chat_id
    author_id = event.author_id
    text = (event.text or "").strip()

    if author_id:
        if chat_id not in tag_users:
            tag_users[chat_id] = []
        if author_id not in tag_users[chat_id]:
            tag_users[chat_id].append(author_id)

    if author_id in muted.get(chat_id, []):
        try:
            await event.delete()
        except InvalidAccess:
            pass
        return

    if chat_id in disabled and text != "روشن":
        return

    is_exempt = author_id in exempt.get(chat_id, [])
    if is_exempt:
        await call_next()
        return

    locked = locks.get(chat_id, set())
    if "group" in locked:
        if not await is_admin_smart(chat_id, author_id):
            try:
                await event.delete()
            except InvalidAccess:
                pass
            return

    if locked:
        is_locked = False
        lock_reason = None
        msg_type = detect_type(event)
        if msg_type in locked:
            is_locked = True
            lock_reason = msg_type
        if not is_locked and event.is_forwarded:
            if "forward" in locked:
                is_locked = True
                lock_reason = "forward"
            elif "forward_user" in locked and event.is_forwarded_from_user:
                is_locked = True
                lock_reason = "forward_user"
            elif "forward_channel" in locked and event.is_forwarded_from_channel:
                is_locked = True
                lock_reason = "forward_channel"
            elif "forward_bot" in locked and event.is_forwarded_from_bot:
                is_locked = True
                lock_reason = "forward_bot"
        if not is_locked and "metadata" in locked and event.metadata is not None:
            is_locked = True
            lock_reason = "metadata"
        if not is_locked and event.text:
            if "username" in locked and USERNAME_RE.search(event.text):
                is_locked = True
                lock_reason = "username"
            elif "link" in locked and LINK_RE.search(event.text):
                is_locked = True
                lock_reason = "link"
            elif "badword" in locked and contains_filtered(event.text, BAD_WORDS):
                is_locked = True
                lock_reason = "badword"
        if is_locked:
            if not await is_admin_smart(chat_id, author_id):
                try:
                    await event.delete()
                except InvalidAccess:
                    pass
                await apply_auto_warning(chat_id, author_id, lock_reason)
                return

    group_words = filtered.get(chat_id, [])
    if group_words and event.text:
        if contains_filtered(event.text, group_words):
            if not await is_admin_smart(chat_id, author_id):
                try:
                    await event.delete()
                except InvalidAccess:
                    pass
                await apply_auto_warning(chat_id, author_id, "filtered_word")
                return

    await call_next()

@bot.on_new_message((Text("دستورات") | Text("راهنما")) & Groups)
async def help_cmd(bot, event):
    if await event.is_admin():
        await event.reply(MANAGEMENT_HELP)
        await event.reply(OTHER_HELP)
    else:
        await event.reply(OTHER_HELP)

@bot.on_new_message(Text("روشن") & Groups & Admins)
async def bot_on(bot, event):
    disabled.discard(event.chat_id)
    await save_data()
    await event.reply("🟢 **بات در این گروه روشن شد.**")

@bot.on_new_message(Text("خاموش") & Groups & Admins)
async def bot_off(bot, event):
    disabled.add(event.chat_id)
    await save_data()
    await event.reply("⚫️ **بات در این گروه خاموش شد.**")

@bot.on_new_message((Text("وضعیت") | Text("پنل")) & Groups & Admins)
async def panel(bot, event):
    chat_id = event.chat_id
    active_locks = locks.get(chat_id, set())
    lines = ["📊 **وضعیت گروه:**", "", "**قفل‌ها:**"]
    for t in LOCK_ORDER:
        emoji, name = LOCK_META.get(t, ("•", FA_TO_TYPE.get(t, t)))
        if t in active_locks:
            lines.append(f"{emoji} {name}: فعال 🟢")
        else:
            lines.append(f"{emoji} {name}: غیرفعال 🔴")
    status_text = "🔴 خاموش" if chat_id in disabled else "🟢 روشن"
    muted_count = len(muted.get(chat_id, []))
    exempt_count = len(exempt.get(chat_id, []))
    filter_count = len(filtered.get(chat_id, []))
    warn_count = len(warnings.get(chat_id, {}))
    max_w = get_max_warnings(chat_id)
    auto_warn_status = "🟢 روشن" if chat_id in auto_warn else "🔴 خاموش"
    lines.append(f"\n🔇 **سکوت‌شده‌ها:** {muted_count} نفر")
    lines.append(f"🛡 **افراد معاف‌شده:** {exempt_count} نفر")
    lines.append(f"📝 **کلمات فیلترشده:** {filter_count} عدد")
    lines.append(f"⚠️ **کاربران دارای اخطار:** {warn_count} نفر")
    lines.append(f"🎯 **حداکثر اخطار:** {max_w}")
    lines.append(f"🤖 **اخطار خودکار:** {auto_warn_status}")
    lines.append("\n> 👈 برای کار با ربات، کلمه `راهنما` را ارسال کنید.")
    await event.reply("\n".join(lines))

@bot.on_new_message(Text("بن") & Groups & Admins & Reply)
async def ban(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    try:
        if await bot.member_is_admin(event.chat_id, author):
            await event.reply("‼️ **نمی‌توان ادمین را از گروه حذف کرد!**")
            return
    except NotChatMember:
        await event.reply("ℹ️ **کاربر مورد نظر در گروه نیست.**")
        return
    if author in muted.get(chat_id, []):
        muted[chat_id].remove(author)
        await save_data()
    try:
        await event.ban_member(author)
        await event.reply(f"☑️ **[کاربر مورد نظر]({author}) از گروه بن شد.**")
    except InvalidAccess:
        await event.reply("⚠️ **خطا: بات دسترسی 'حذف کردن کاربران' را ندارد.**")

@bot.on_new_message((Text("آنبن") | Text("انبن")) & Groups & Admins & Reply)
async def unban(bot, event):
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    try:
        if await bot.member_is_admin(event.chat_id, author):
            await event.reply("‼️ **ادمین از گروه حذف نشده است!**")
            return
    except NotChatMember:
        pass
    try:
        await bot.unban_member(event.chat_id, author)
        await event.reply(f"☑️ **[کاربر مورد نظر]({author}) از گروه آنبن شد.**")
    except InvalidAccess:
        await event.reply("⚠️ **خطا: بات دسترسی به 'لیست سیاه گروه' ندارد.**")

@bot.on_new_message(Text("سکوت") & Groups & Admins & Reply)
async def mute(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    try:
        if await bot.member_is_admin(event.chat_id, author):
            await event.reply("‼️ **نمی‌توان ادمین را سکوت کرد!**")
            return
    except NotChatMember:
        await event.reply("ℹ️ **کاربر مورد نظر در گروه نیست.**")
        return
    if chat_id not in muted:
        muted[chat_id] = []
    if author in muted[chat_id]:
        await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) قبلاً سکوت شده است.**")
        return
    muted[chat_id].append(author)
    await save_data()
    await event.reply(f"☑️ **[کاربر مورد نظر]({author}) با موفقیت سکوت شد.**")

@bot.on_new_message((Text("لغو سکوت") | Text("آنسکوت") | Text("حذف سکوت")) & Groups & Admins & Reply)
async def unmute(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    if author in muted.get(chat_id, []):
        muted[chat_id].remove(author)
        await save_data()
        await event.reply(f"☑️ **سکوت [کاربر مورد نظر]({author}) لغو شد.**")
    else:
        await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) سکوت نبوده است.**")

@bot.on_new_message(Text("لیست سکوت") & Groups & Admins)
async def mute_list(bot, event):
    chat_id = event.chat_id
    users = muted.get(chat_id, [])
    if not users:
        await event.reply("📝 **لیست سکوت خالی است.**")
        return
    for page, chunk in enumerate(chunks(users, PAGE_SIZE), 1):
        total_pages = (len(users) + PAGE_SIZE - 1) // PAGE_SIZE
        header = f"📝 **لیست سکوت ({page}/{total_pages}):**\n\n"
        body = "\n".join(f"{i}. [{u}]({u})" for i, u in enumerate(chunk, 1))
        await event.reply(header + body)

@bot.on_new_message((Text("حذف پیام") | Text("حذف‌پیام")) & Groups & Admins & Reply)
async def delete_message(bot, event):
    try:
        await event.delete(event.reply_to_message_id)
        await event.delete()
    except InvalidAccess:
        await event.reply("⚠️ **خطا: بات دسترسی 'حذف پیام' را ندارد.**")

@bot.on_new_message(Text("اخطار") & Groups & Admins & Reply)
async def warning(bot, event):
    chat_id = event.chat_id
    reply_id = event.reply_to_message_id
    author = await bot.saver.get_author(event.chat_id, reply_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    try:
        if await bot.member_is_admin(event.chat_id, author):
            await event.reply("‼️ **نمی‌توان به ادمین اخطار داد!**")
            return
    except NotChatMember:
        await event.reply("ℹ️ **کاربر مورد نظر در گروه نیست.**")
        return
    if chat_id not in warnings:
        warnings[chat_id] = {}
    max_w = get_max_warnings(chat_id)
    count = warnings[chat_id].get(author, 0) + 1
    if count >= max_w:
        warnings[chat_id].pop(author, None)
        await save_data()
        try:
            await event.ban_member(author)
            await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) به دلیل دریافت {max_w} اخطار از گروه بن شد.**")
        except InvalidAccess:
            await event.reply("⚠️ **خطا: بات دسترسی 'حذف کردن کاربران' را ندارد.**")
        return
    warnings[chat_id][author] = count
    await save_data()
    await bot.send_message(
        event.chat_id,
        f"⚠️ **[کاربر گرامی]({author}) شما ({count}/{max_w}) اخطار دریافت کرده‌اید.**",
        reply_to_message_id=reply_id
    )

@bot.on_new_message(Text("تعداد اخطار") & Groups & Admins & Reply)
async def show_warning_count(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    count = warnings.get(chat_id, {}).get(author, 0)
    max_w = get_max_warnings(chat_id)
    await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) ({count}/{max_w}) اخطار دارد.**")

@bot.on_new_message(TextMatch(r"^حداکثر اخطار (\d+)$") & Groups & Admins)
async def set_max_warnings(bot, event):
    chat_id = event.chat_id
    value = int(event.pattern_match.group(1))
    if value < 1:
        await event.reply("⚠️ **حداکثر اخطار باید حداقل ۱ عدد باشد.**")
        return
    max_warnings[chat_id] = value
    await save_data()
    await event.reply(f"☑️ **حداکثر اخطار این گروه روی {value} عدد تنظیم شد.**")

@bot.on_new_message((Text("اخطار خودکار روشن") | Text("اخطار خودکار فعال")) & Groups & Admins)
async def auto_warn_on(bot, event):
    auto_warn.add(event.chat_id)
    await save_data()
    await event.reply("🟢 **اخطار خودکار روشن شد. از این پس هنگام نقض قفل‌ها، اخطار نیز داده می‌شود.**")

@bot.on_new_message((Text("اخطار خودکار خاموش") | Text("اخطار خودکار غیرفعال")) & Groups & Admins)
async def auto_warn_off(bot, event):
    auto_warn.discard(event.chat_id)
    await save_data()
    await event.reply("🔴 **اخطار خودکار خاموش شد.**")

@bot.on_new_message((Text("حذف اخطار") | Text("کم کردن اخطار")) & Groups & Admins & Reply)
async def remove_warning(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    user_warns = warnings.get(chat_id, {})
    count = user_warns.get(author, 0)
    max_w = get_max_warnings(chat_id)
    if count <= 0:
        await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) اخطاری ندارد.**")
        return
    count -= 1
    if count == 0:
        user_warns.pop(author, None)
    else:
        user_warns[author] = count
    await save_data()
    await event.reply(f"☑️ **یک اخطار از [کاربر مورد نظر]({author}) کم شد. ({count}/{max_w})**")

@bot.on_new_message((Text("پاکسازی اخطار") | Text("حذف اخطارها") | Text("پاکسازی اخطارها")) & Groups & Admins & Reply)
async def clear_warnings(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    user_warns = warnings.get(chat_id, {})
    if author in user_warns:
        user_warns.pop(author)
        await save_data()
        await event.reply(f"☑️ **همه اخطارهای [کاربر مورد نظر]({author}) پاکسازی شد.**")
    else:
        await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) اخطاری ندارد.**")

@bot.on_new_message((Text("پاکسازی همه اخطارها") | Text("پاکسازی همه اخطار ها") | Text("پاکسازی همه‌ی اخطار ها")) & Groups & Admins)
async def clear_all_warnings(bot, event):
    chat_id = event.chat_id
    if warnings.get(chat_id):
        warnings[chat_id] = {}
        await save_data()
        await event.reply("☑️ **همه اخطارهای این گروه پاکسازی شد.**")
    else:
        await event.reply("ℹ️ **اخطاری برای پاکسازی وجود ندارد.**")

@bot.on_new_message(Text("لیست اخطار") & Groups & Admins)
async def warning_list(bot, event):
    chat_id = event.chat_id
    user_warns = warnings.get(chat_id, {})
    if not user_warns:
        await event.reply("📝 **هیچ کاربری اخطار ندارد.**")
        return
    items = list(user_warns.items())
    for page, chunk in enumerate(chunks(items, PAGE_SIZE), 1):
        total_pages = (len(items) + PAGE_SIZE - 1) // PAGE_SIZE
        header = f"⚠️ **لیست اخطارها ({page}/{total_pages}):**\n\n"
        body = "\n".join(
            f"{i}. [{u}]({u}) — {c} اخطار" for i, (u, c) in enumerate(chunk, 1)
        )
        await event.reply(header + body)

@bot.on_new_message(Text("معاف") & Groups & Admins & Reply)
async def add_exempt(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    try:
        if await bot.member_is_admin(event.chat_id, author):
            await event.reply("‼️ **ادمین از قبل از قفل‌ها معاف بوده است و نیازی به معاف کردن ندارد.**")
            return
    except NotChatMember:
        await event.reply("ℹ️ **کاربر مورد نظر در گروه نیست.**")
        return
    if chat_id not in exempt:
        exempt[chat_id] = []
    if author in exempt[chat_id]:
        await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) از قبل معاف است.**")
        return
    exempt[chat_id].append(author)
    await save_data()
    await event.reply(f"☑️ **[کاربر مورد نظر]({author}) معاف شد و از این پس هیچ پیامی از او حذف نمی‌شود.**")

@bot.on_new_message(Text("حذف معاف") & Groups & Admins & Reply)
async def remove_exempt(bot, event):
    chat_id = event.chat_id
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    if author in exempt.get(chat_id, []):
        exempt[chat_id].remove(author)
        await save_data()
        await event.reply(f"☑️ **معافیت [کاربر مورد نظر]({author}) حذف شد.**")
    else:
        await event.reply(f"ℹ️ **[کاربر مورد نظر]({author}) در لیست معاف نیست.**")

@bot.on_new_message(Text("لیست معاف") & Groups & Admins)
async def exempt_list(bot, event):
    chat_id = event.chat_id
    users = exempt.get(chat_id, [])
    if not users:
        await event.reply("📝 **لیست معاف خالی است.**")
        return
    for page, chunk in enumerate(chunks(users, PAGE_SIZE), 1):
        total_pages = (len(users) + PAGE_SIZE - 1) // PAGE_SIZE
        header = f"🛡 **لیست معاف‌ها ({page}/{total_pages}):**\n\n"
        body = "\n".join(f"{i}. [{u}]({u})" for i, u in enumerate(chunk, 1))
        await event.reply(header + body)

@bot.on_new_message(Text("پاکسازی لیست معاف") & Groups & Admins)
async def clear_exempt(bot, event):
    chat_id = event.chat_id
    if exempt.get(chat_id):
        exempt[chat_id] = []
        await save_data()
        await event.reply("🗑 **لیست معاف پاکسازی شد.**")
    else:
        await event.reply("📝 **لیست معاف از قبل خالی است.**")

@bot.on_new_message(Text("لیست فیلتر") & Groups & Admins)
async def list_filter(bot, event):
    chat_id = event.chat_id
    words = filtered.get(chat_id, [])
    if not words:
        await event.reply("📝 **لیست فیلتر خالی است.**")
        return
    text = "📝 **کلمات فیلتر شده:**\n\n" + "\n".join(
        f"{i}. ||{w}||" for i, w in enumerate(words, 1)
    )
    await send_long_message(chat_id, text, event.msg_id)

@bot.on_new_message(Text("پاکسازی لیست فیلتر") & Groups & Admins)
async def clear_filter(bot, event):
    chat_id = event.chat_id
    if filtered.get(chat_id):
        filtered[chat_id] = []
        await save_data()
        await event.reply("🗑 **لیست فیلتر پاکسازی شد.**")
    else:
        await event.reply("📝 **لیست فیلتر از قبل خالی است.**")

@bot.on_new_message((TextMatch(r"^فیلتر کردن (.+)$") | TextMatch(r"^فیلترکردن (.+)$")) & Groups & Admins)
async def add_filter_word(bot, event):
    chat_id = event.chat_id
    word = event.pattern_match.group(1).strip()
    if not word:
        return
    if chat_id not in filtered:
        filtered[chat_id] = []
    if word in filtered[chat_id]:
        await event.reply(f"📝 **کلمه ||«{word}»|| از قبل در لیست است.**")
        return
    filtered[chat_id].append(word)
    await save_data()
    await event.reply(f"☑️ **کلمه ||«{word}»|| به لیست فیلتر اضافه شد.**")

@bot.on_new_message(TextMatch(r"^حذف فیلتر (.+)$") & Groups & Admins)
async def remove_filter_word(bot, event):
    chat_id = event.chat_id
    word = event.pattern_match.group(1).strip()
    if not word:
        return
    if word in filtered.get(chat_id, []):
        filtered[chat_id].remove(word)
        await save_data()
        await event.reply(f"🗑 **کلمه ||«{word}»|| از لیست حذف شد.**")
    else:
        await event.reply(f"❌ **کلمه ||«{word}»|| در لیست نیست.**")

@bot.on_new_message(Text("قفل گروه") & Groups & Admins)
async def lock_group(bot, event):
    chat_id = event.chat_id
    if chat_id not in locks:
        locks[chat_id] = set()
    if "group" in locks[chat_id]:
        await event.reply("ℹ️ **قفل گروه از قبل فعال است.**")
        return
    locks[chat_id].add("group")
    await save_data()
    await event.reply("🔒 **قفل گروه فعال شد. همه پیام‌ها (به جز ادمین و معاف‌ها) حذف می‌شوند.**")

@bot.on_new_message((Text("بازکردن گروه") | Text("باز کردن گروه") | Text("گروه باز")) & Groups & Admins)
async def unlock_group(bot, event):
    chat_id = event.chat_id
    if chat_id in locks and "group" in locks[chat_id]:
        locks[chat_id].remove("group")
        await save_data()
        await event.reply("🔓 **قفل گروه غیرفعال شد.**")
    else:
        await event.reply("ℹ️ **قفل گروه از قبل غیرفعال بود.**")

@bot.on_new_message(TextMatch(r"^قفل (.+)$") & Groups & Admins)
async def lock_cmd(bot, event):
    chat_id = event.chat_id
    word = event.pattern_match.group(1).strip()
    lock_type = LOCK_TYPES.get(word)
    if not lock_type or lock_type == "group":
        return
    if chat_id not in locks:
        locks[chat_id] = set()
    if lock_type in locks[chat_id]:
        await event.reply(f"ℹ️ **قفل {word} از قبل فعال است.**")
        return
    locks[chat_id].add(lock_type)
    await save_data()
    await event.reply(f"☑️ **قفل {word} فعال شد.**")

@bot.on_new_message(TextMatch(r"^بازکردن (.+)$") & Groups & Admins)
async def unlock_cmd(bot, event):
    chat_id = event.chat_id
    word = event.pattern_match.group(1).strip()
    lock_type = LOCK_TYPES.get(word)
    if not lock_type or lock_type == "group":
        return
    if chat_id in locks and lock_type in locks[chat_id]:
        locks[chat_id].remove(lock_type)
        await save_data()
        await event.reply(f"☑️ **قفل {word} غیرفعال شد.**")
    else:
        await event.reply(f"ℹ️ **قفل {word} از قبل غیرفعال بود.**")

@bot.on_new_message(TextMatch(r"^یاد ?بگیر (.+?) بگو (.+)$") & Groups & Admins)
async def learn(bot, event):
    chat_id = event.chat_id
    x = event.pattern_match.group(1).strip()
    y = event.pattern_match.group(2).strip()
    if not x or not y:
        return
    if chat_id not in learned:
        learned[chat_id] = {}
    learned[chat_id][x] = y
    await save_data()
    await event.reply(f"☑️ **یاد گرفتم: «{x}» ← «{y}»**")

@bot.on_new_message((Text("لیست یادبگیر") | Text("لیست یاد بگیر")) & Groups & Admins)
async def list_pairs(bot, event):
    chat_id = event.chat_id
    pairs = learned.get(chat_id, {})
    if not pairs:
        await event.reply("📝 **چیزی یاد نگرفتم.**")
        return
    text = "📝 **لیست یادگیری‌ها:**\n\n" + "\n".join(f"«{k}» ← «{v}»" for k, v in pairs.items())
    await send_long_message(chat_id, text, event.msg_id)

@bot.on_new_message((Text("پاکسازی یادبگیر") | Text("پاکسازی یاد بگیر")) & Groups & Admins)
async def clear_pairs(bot, event):
    chat_id = event.chat_id
    if learned.get(chat_id):
        learned[chat_id] = {}
        await save_data()
        await event.reply("🗑 **همه یادگیری‌ها پاکسازی شد.**")
    else:
        await event.reply("📝 **چیزی برای پاکسازی وجود ندارد.**")

@bot.on_new_message(TextMatch(r"^حذف یاد ?بگیر (.+)$") & Groups & Admins)
async def delete_pair(bot, event):
    chat_id = event.chat_id
    key = event.pattern_match.group(1).strip()
    pairs = learned.get(chat_id, {})
    if key in pairs:
        del pairs[key]
        await save_data()
        await event.reply(f"☑️ **«{key}» فراموش شد.**")
    else:
        await event.reply(f"❌ **«{key}» پیدا نشد.**")

@bot.on_new_message(TextMatch(r".+") & Groups)
async def auto_reply(bot, event):
    chat_id = event.chat_id
    pairs = learned.get(chat_id, {})
    if not pairs:
        return
    text = (event.text or "").strip()
    if not text:
        return
    if re.match(r"^یاد ?بگیر (.+?) بگو (.+)$", text):
        return
    for key in sorted(pairs, key=len, reverse=True):
        if key in text:
            await event.reply(pairs[key])
            return

@bot.on_new_message(Text("تاس") & Groups)
async def roll_dice(bot, event):
    await event.reply(random.choice(["⚀", "⚁", "⚂", "⚃", "⚄", "⚅"]))

@bot.on_new_message(Text("سکه") & Groups)
async def coin(bot, event):
    await event.reply(random.choice(["🪙 شیر", "🪙 خط"]))

@bot.on_new_message(Text("عدد") & Groups)
async def random_number(bot, event):
    await event.reply(f"🔢 {random.randint(1, 100)}")

@bot.on_new_message((Text("ایدی") | Text("آیدی") | Text("سندر آیدی") | Text("سندر ایدی")) & Groups & Reply)
async def sender_id(bot, event):
    id = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not id:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    await event.reply(f"🆔 **[شناسه کاربر:]({id})**\n`{id}`")

@bot.on_new_message((Text("ایدی من") | Text("آیدی من") | Text("سندر آیدی من") | Text("سندر ایدی من")) & Groups)
async def author_id(bot, event):
    await event.reply(f"🆔 **[شناسه شما:]({event.author_id})**\n`{event.author_id}`")

@bot.on_new_message((Text("آمار گروه") | Text("امار گروه")) & Groups & Admins)
async def group_stats(bot, event):
    stats = await bot.saver.get_stats(event.chat_id)
    group = await event.get_chat_info()
    await event.reply(f"📊 **آمار گروه {group.title}:**\n\n{format_stats(stats)}")

@bot.on_new_message((Text("آمارم") | Text("آمار من") | Text("امارم") | Text("امار من")) & Groups)
async def my_stats(bot, event):
    stats = await bot.saver.get_stats(event.chat_id, event.author_id)
    await event.reply(f"📊 **آمار [شما]({event.author_id}):**\n\n{format_stats(stats)}")

@bot.on_new_message((Text("آمارش") | Text("آمار کاربر") | Text("امارش") | Text("امار کاربر")) & Groups & Reply)
async def user_stats(bot, event):
    author = await bot.saver.get_author(event.chat_id, event.reply_to_message_id)
    if not author:
        await event.reply("❗️**کاربر مورد نظر یافت نشد.**")
        return
    stats = await bot.saver.get_stats(event.chat_id, author)
    await event.reply(f"📊 **آمار [کاربر مورد نظر]({author}):**\n\n{format_stats(stats)}")

@bot.on_new_message(TextMatch(r"^تگ( \d+)?$") & Groups & Admins)
async def tag_cmd(bot, event):
    await handle_tag(bot, event)

async def main():
    await load_data()
    asyncio.create_task(cleanup_cache())
    await bot.run()

asyncio.run(main())