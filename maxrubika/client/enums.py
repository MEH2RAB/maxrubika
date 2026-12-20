class ReportType(int):
    other = 100
    violence = 101
    spam = 102
    pornography = 103
    child_abuse = 104
    copyright = 105
    phishing = 106

class ChatAction(str):
    typing = "Typing"
    uploading = "Uploading"
    recording = "Recording"

class VoiceChatState(str):
    mute = "Mute"
    unmute = "Unmute"
    request_speak = "RequestSpeak"
    cancel_request_speak = "CancelRequestSpeak"

class GroupAdminAccess(str):
    set_admin = "SetAdmin"
    ban_member = "BanMember"
    change_info = "ChangeInfo"
    pin_message = "PinMessages"
    set_join_link = "SetJoinLink"
    set_member_access = "SetMemberAccess"
    delete_message = "DeleteGlobalAllMessages"
    delete_global_all_messages = "DeleteGlobalAllMessages"

class ChannelAdminAccess(str):
    set_admin = "SetAdmin"
    add_member = "AddMember"
    view_admins = "ViewAdmins"
    change_info = "ChangeInfo"
    pin_message = "PinMessages"
    view_members = "ViewMembers"
    set_join_link = "SetJoinLink"
    send_message = "SendMessages"
    edit_message = "EditAllMessages"
    delete_message = "DeleteGlobalAllMessages"
    delete_global_all_messages = "DeleteGlobalAllMessages"

class GroupDefaultAccess(str):
    add_member = "AddMember"
    view_admins = "ViewAdmins"
    view_members = "ViewMembers"
    send_message = "SendMessages"

class MessageType(str):
    me = "me"
    gif = "gif"
    self = "me"
    poll = "poll"
    file = "file"
    text = "text"
    live = "live"
    myself = "me"
    bots = "bots"
    users = "users"
    event = "event"
    voice = "voice"
    image = "image"
    photo = "image"
    video = "video"
    music = "music"
    edited = "edited"
    sticker = "sticker"
    contact = "contact"
    location = "location"
    forwarded = "forwarded"

class CallDiscardReason(str):
    missed = "Missed"
    disconnect = "Disconnect"

class AskSpamType(str):
    cancel = "Cancel"
    block_user = "BlockUser"
    add_to_contact = "AddToContact"
    report_and_leave = "ReportAndLeave"

class DeleteMessageType(str):
    local = "Local"
    globall = "Global"
    scheduled = "Scheduled"

class FilterMessageType(str):
    gif = "Gif"
    file = "File"
    link = "Link"
    voice = "Voice"
    music = "Music"
    media = "Media"

class Scope(str):
    manage_group = "manage_group"
    manage_channel = "manage_channel"
    manage_user = "manage_user"
    manage_call = "manage_call"
    manage_bot = "manage_bot"

    chat_information = "chat_information"
    chat_management = "chat_management"
    chat_members = "chat_members"
    chat_settings = "chat_settings"
    chat_utilities = "chat_utilities"

    message_send = "message_send"
    message_fetch = "message_fetch"
    message_actions = "message_actions"
    message_utilities = "message_utilities"

    account_settings = "account_settings"
    general_settings = "general_settings"
    privacy_settings = "privacy_settings"
    security_settings = "security_settings"
    folder_settings = "folder_settings"

    manage_sticker = "manage_sticker"
    manage_gif = "manage_gif"
    manage_live = "manage_live"
    manage_voice_chat = "manage_voice_chat"
    manage_extra = "manage_extra"

    upload_file = "upload_file"
    download_file = "download_file"

    manual_login = "manual_login"