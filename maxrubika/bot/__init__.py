from ..hybrid import wrap_methods

from .auto_delete_message import AutoDeleteMessage
from .ban_member import BanMember
from .check_join import CheckJoin
from .delete_message import DeleteMessage
from .delete_messages import DeleteMessages
from .download_file import DownloadFile
from .edit_chat_keypad import EditChatKeypad
from .edit_inline_keypad import EditInlineKeypad
from .edit_message import EditMessage
from .forward_message import ForwardMessage
from .forward_messages import ForwardMessages
from .get_channel_info import GetChannelInfo
from .get_chat_info import GetChatInfo
from .get_chat_admin_access import GetChatAdminAccess
from .get_chat_member import GetChatMember
from .get_chat_member_access import GetChatMemberAccess
from .get_file import GetFile
from .get_group_info import GetGroupInfo
from .get_me import GetMe
from .get_token_string import GetTokenString
from .get_updates import GetUpdates
from .get_user_info import GetUserInfo
from .member_is_admin import MemberIsAdmin
from .member_is_joined import MemberIsJoined
from .member_is_owner import MemberIsOwner
from .register_all_endpoints import RegisterAllEndpoints
from .remove_chat_keypad import RemoveChatKeypad
from .remove_member import RemoveMember
from .request import Request
from .request_send_file import RequestSendFile
from .run import Run
from .send_contact import SendContact
from .send_file import SendFile
from .send_gif import SendGif
from .send_image import SendImage
from .send_location import SendLocation
from .send_message import SendMessage
from .send_music import SendMusic
from .send_poll import SendPoll
from .send_quiz import SendQuiz
from .send_video import SendVideo
from .send_voice import SendVoice
from .set_commands import SetCommands
from .set_webhook import SetWebhook
from .start import Start
from .unban_member import UnbanMember
from .update_bot_endpoints import UpdateBotEndpoints
from .upload_file import UploadFile

class Methods(
    AutoDeleteMessage,
    BanMember,
    CheckJoin,
    DeleteMessage,
    DeleteMessages,
    DownloadFile,
    EditChatKeypad,
    EditInlineKeypad,
    EditMessage,
    ForwardMessage,
    ForwardMessages,
    GetChannelInfo,
    GetChatAdminAccess,
    GetChatInfo,
    GetChatMember,
    GetChatMemberAccess,
    GetFile,
    GetGroupInfo,
    GetMe,
    GetTokenString,
    GetUpdates,
    GetUserInfo,
    MemberIsAdmin,
    MemberIsJoined,
    MemberIsOwner,
    RegisterAllEndpoints,
    RemoveChatKeypad,
    RemoveMember,
    Request,
    RequestSendFile,
    Run,
    SendContact,
    SendFile,
    SendGif,
    SendImage,
    SendLocation,
    SendMessage,
    SendMusic,
    SendPoll,
    SendQuiz,
    SendVideo,
    SendVoice,
    SetCommands,
    SetWebhook,
    Start,
    UnbanMember,
    UpdateBotEndpoints,
    UploadFile
):
    pass

wrap_methods(Methods)