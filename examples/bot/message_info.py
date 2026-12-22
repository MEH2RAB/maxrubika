from maxrubika import Bot
from maxrubika.bot.filters import IsReply, IsGroup, TextEquals

TOKEN = "Token" # توکن بات خود را اینجا وارد کنید

bot = Bot(TOKEN, save_messages=True)

def get_message_type(info):

    if info.is_poll: return "نظرسنجی"
    if info.is_location: return "موقعیت مکانی"
    if info.is_sticker: return "استیکر"
    if info.is_image: return "تصویر"
    if info.is_video: return "ویدیو"
    if info.is_voice: return "پیام صوتی"
    if info.is_music: return "موسیقی"
    if info.is_text: return "پیام متنی"

@bot.on_new_message(TextEquals("اطلاعات پیام") & IsGroup() & IsReply())
async def message_info(bot, event):
    reply_id = event.reply_to_message_id

    info = await bot.saver.get_message_info(event.chat_id, reply_id)

    if not info:
        await event.reply("پیام مورد نظر یافت نشد.")
        return

    text = info.text or "-"
    if len(text) > 3000:
        text = text[:3000] + "..."

    reply_status = f"بله (به پیام `{info.reply_to_message_id}`)" if info.is_reply else "خیر"

    edit_status = f"بله (تعداد ویرایش‌ها: {info.edit_count})" if info.is_edited else "خیر"

    forward_status = "بله" if info.is_forwarded else "خیر"

    msg_type = get_message_type(info)

    await event.reply(
        f"**📋 اطلاعات پیام:**\n\n"
        f"👤 **فرستنده:** `{info.author_id}`\n"
        f"🆔 **آیدی پیام:** `{info.message_id}`\n"
        f"📝 **نوع پیام:** {msg_type}\n"
        f"↩️ **ریپلای شده:** {reply_status}\n"
        f"✏️ **ویرایش شده:** {edit_status}\n"
        f"🔄 **فوروارد شده:** {forward_status}\n"
        f"💬 **متن پیام:**\n{text}"
    )

bot.run()