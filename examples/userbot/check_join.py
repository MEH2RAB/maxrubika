from maxrubika import Messenger

with Messenger("mySession") as app:

    target = "Link"  # شناسه، لینک یا آیدی کانال/گروه
    member = "@Online_User"  # شناسه یا نام‌کاربری کاربر

    result = app.check_join(target, member)
    print(result)