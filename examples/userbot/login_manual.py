from maxrubika import Messenger

NAME = "mySession" # نام دلخواه خود را برای ساخت سشن، اینجا وارد کنید

NUMBER = "09111111111" # شماره تلفن همراه خود را وارد کنید

PASSWORD = None # درصورت فعال بودنِ تایید دومرحله‌ای اکانت خود، اینجا را با پسورد تکمیل کنید

PLATFORM = "android" # پلتفرم مورد نظر خود را اینجا وارد کنید

with Messenger(platform=PLATFORM, login_mode="manual") as client:

    result = client.request_login(NUMBER, PASSWORD)

    code = input("Enter code: ")
    client.verify_login(code, login_result=result, session_name=NAME)