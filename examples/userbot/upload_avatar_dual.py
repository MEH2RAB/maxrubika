from maxrubika import Messenger

SESSION = "mySession" # نام سشن اکانت خود را اینجا وارد کنید

with Messenger(SESSION) as app:

    image1 = "IMG_20260711_083318_110.jpg"  # عکس دور
    image2 = "IMG_20260711_000458.jpg"  # عکس نزدیک

    target = "me"  # برای گروه یا کانال، لینک یا شناسه آن را وارد کنید

    result = app.upload_avatar(target, image2, image1)
    print(result)