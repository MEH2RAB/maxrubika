from .connect import Connect
from .disconnect import Disconnect
from .download_file import DownloadFile
from .get_string_session import GetStringSession
from .get_updates import GetUpdates
from .manual_login import ManualLogin
from .request import Request
from .run import Run
from .send_code import SendCode
from .sign_in import SignIn
from .start import Start
from .upload_file import UploadFile

class Base(
    Connect,
    Disconnect,
    DownloadFile,
    GetStringSession,
    GetUpdates,
    ManualLogin,
    Request,
    Run,
    SendCode,
    SignIn,
    Start,
    UploadFile
):
    pass