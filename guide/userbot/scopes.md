# Scopes

The `scopes` parameter, added in version **1.23.0** to the `Messenger` and `Shad` classes, lets you define a restriction boundary for your script so that your bot can only access the scopes you explicitly allow.

When a method outside the allowed scopes is called, a `PermissionError` is raised. This is especially useful for scripts that might misbehave and call methods outside their intended boundaries.

## Usage

```python
from maxrubika import Messenger
from maxrubika.client.enums import Scope

with Messenger("mySession", scopes=[Scope.manage_user]) as app:
    print(app.get_user_info("@Online_User"))
```

In the example above, only user-related methods are allowed. Calling methods such as `get_chats` or `get_group_info` within this scope raises a `PermissionError`.

## Scope Enums

| Enum | Description |
|------|-------------|
| `manage_group` | Group-related methods |
| `manage_channel` | Channel-related methods |
| `manage_user` | User-related methods |
| `manage_call` | Call-related methods |
| `manage_bot` | Bot-related methods |
| `chat_information` | Methods for retrieving chat information |
| `chat_management` | Chat management methods |
| `chat_members` | Chat members and admins methods |
| `chat_settings` | Chat settings methods |
| `chat_utilities` | Chat utility methods |
| `message_send` | Message sending methods |
| `message_fetch` | Message fetching methods |
| `message_actions` | Message action methods |
| `message_utilities` | Message utility methods |
| `account_settings` | Account settings methods |
| `general_settings` | General settings methods |
| `privacy_settings` | Privacy settings methods |
| `security_settings` | Security settings methods |
| `folder_settings` | Folder settings methods |
| `manage_sticker` | Sticker-related methods |
| `manage_gif` | GIF-related methods |
| `manage_live` | Live stream-related methods |
| `manage_voice_chat` | Voice chat-related methods |
| `manage_extra` | Miscellaneous methods |
| `upload_file` | File upload method |
| `download_file` | File download method |
| `manual_login` | Manual login methods |

## Methods per Scope

| Scope | Methods |
|-------|---------|
| `manage_group` | `create_group`, `delete_group`, `edit_group_info`, `edit_group_timer`, `edit_group_title`, `edit_slow_mode`, `get_group_admin_access`, `get_group_admins`, `get_group_default_access`, `get_group_info`, `get_group_link`, `get_group_members`, `get_group_mention_list`, `get_group_message_read_participants`, `get_group_online_count`, `get_unread_mentions`, `join_group`, `leave_group`, `lock_group`, `set_group_default_access`, `set_group_link`, `unlock_group`, `delete_no_access_group_chat` |
| `manage_channel` | `check_channel_username`, `check_channels_with_username`, `create_channel`, `delete_channel`, `edit_channel_info`, `edit_channel_title`, `get_channel_admin_access`, `get_channel_admins`, `get_channel_info`, `get_channel_link`, `get_channel_members`, `get_channel_post_by_link`, `get_channel_seen_count`, `get_channel_statistics`, `get_post_by_ask_link`, `join_channel`, `leave_channel`, `seen_channel_messages`, `set_channel_link`, `set_channel_type`, `update_channel_username` |
| `manage_user` | `add_contact`, `block_user`, `check_user_username`, `delete_contact`, `get_blocked_users`, `get_common_groups`, `get_contacts`, `get_contacts_last_online`, `get_contacts_stories`, `get_contacts_updates`, `get_last_online`, `get_me`, `get_top_users`, `get_user_info`, `import_contacts`, `remove_from_top_users`, `reset_contacts`, `unblock_all_users`, `unblock_user`, `clear_black_list`, `delete_user_chat` |
| `manage_call` | `accept_call`, `call_started`, `discard_call`, `get_call_config`, `get_call_signaling_data`, `get_calls`, `rate_call`, `received_call`, `request_video_call`, `request_voice_call`, `send_call_signaling_data` |
| `manage_bot` | `delete_bot_chat`, `delete_service_chat`, `get_bot_info`, `get_inline_bots`, `get_service_info`, `start_bot`, `stop_bot` |
| `chat_information` | `check_rubino_username`, `get_abs_chats`, `get_chats_info`, `get_chats`, `get_info_by_link`, `get_info_by_username`, `get_profile_link_items`, `get_related_chats`, `search_global_chats` |
| `chat_management` | `accept_all_join_requests`, `accept_join_request`, `check_join`, `create_join_link`, `delete_revoked_join_link`, `delete_revoked_join_links`, `edit_join_link`, `get_join_link_user_joined`, `get_join_links`, `get_join_requests`, `join_chat`, `leave_chat`, `reject_join_request`, `revoke_join_link` |
| `chat_members` | `accept_ownership_request`, `add_member`, `add_members`, `ban_member`, `ban_members`, `cancel_change_owner`, `change_owner`, `get_banned_members`, `get_pending_owner`, `member_is_admin`, `member_is_joined`, `member_is_owner`, `reject_ownership_request`, `set_admin`, `unban_all_members`, `unban_member`, `unban_members`, `unset_admin` |
| `chat_settings` | `archive_chat`, `delete_all_avatars`, `delete_avatar`, `delete_chat_history`, `get_avatars`, `mute_chat`, `pin_chat`, `pin_chat_in_folder`, `set_ask_spam`, `set_avatar_as_main`, `set_chat_auto_delete`, `set_chat_protected_content`, `unarchive_chat`, `unmute_chat`, `unpin_chat`, `unpin_chat_in_folder`, `upload_avatar` |
| `chat_utilities` | `clear_all_drafts`, `clear_chat_draft`, `click_chat_ads`, `click_keypad_button`, `dont_show_chat_ads`, `download_avatars`, `download_profile_picture`, `get_all_drafts`, `get_chat_ads`, `report_chat`, `report_chat_ads`, `seen_chats`, `send_chat_activity`, `set_chat_use_time`, `view_chat_ads` |
| `message_send` | `save_message_draft`, `send_contact`, `send_file`, `send_gif`, `send_image`, `send_live_location`, `send_location`, `send_message`, `send_message_api_call`, `send_music`, `send_now_scheduled_message`, `send_poll`, `send_quiz`, `send_rubino_post`, `send_rubino_product`, `send_rubino_story`, `send_sticker`, `send_video`, `send_video_message`, `send_voice`, `send_wallet_transfer_message` |
| `message_fetch` | `get_all_messages`, `get_chat_messages`, `get_first_message`, `get_first_messages`, `get_last_message`, `get_last_messages`, `get_message_info`, `get_message_url`, `get_messages`, `get_messages_by_id`, `get_messages_interval`, `get_messages_reactions`, `get_messages_updates`, `get_pinned_messages`, `get_scheduled_messages`, `get_wallet_transfer_message`, `search_chat_messages`, `search_global_messages`, `search_messages` |
| `message_actions` | `add_reaction`, `auto_delete_message`, `click_inline_button`, `click_message_url`, `delete_all_messages`, `delete_message`, `delete_messages`, `delete_my_messages`, `edit_message`, `forward_message`, `forward_messages`, `mark_as_read`, `mark_as_seen`, `pin_message`, `remove_reaction`, `report_message`, `unpin_all_messages`, `unpin_message` |
| `message_utilities` | `get_poll_option_voters`, `get_poll_status`, `request_send_file`, `retract_poll`, `stop_poll`, `transcribe_voice`, `vote_poll` |
| `account_settings` | `auto_delete_account`, `delete_account`, `get_user_setting`, `request_change_phone_number`, `update_my_bio`, `update_my_birthday`, `update_my_name`, `update_my_profile`, `update_my_username`, `verify_change_phone_number` |
| `general_settings` | `add_saved_music_playlist`, `add_saved_music_track`, `delete_saved_music_playlist`, `get_appearance_setting`, `get_data_setting`, `get_device_setting`, `get_notification_setting`, `get_saved_music_playlist`, `logout`, `set_appearance_setting`, `set_data_setting`, `set_notification`, `set_notification_setting`, `set_quick_reaction`, `set_saved_music_playlist`, `set_theme`, `set_theme_background`, `upload_wallpaper` |
| `privacy_settings` | `edit_can_called_by`, `edit_can_join_chat_by`, `edit_show_birthday`, `edit_show_last_online`, `edit_show_phone_number`, `edit_show_profile_photo`, `get_privacy_setting`, `set_privacy_setting`, `set_setting` |
| `security_settings` | `abort_set_recovery_email`, `abort_two_step_setup`, `change_password`, `check_two_step_passcode`, `confirm_unconfirmed_session`, `deny_unconfirmed_session`, `disable_two_step_by_forget_password`, `get_my_sessions`, `get_string_session`, `get_two_passcode_status`, `get_unconfirmed_sessions`, `login_disable_two_step`, `login_two_step_forget_password`, `register_device`, `request_forget_password`, `request_recovery_email`, `resend_code_recovery_email`, `set_two_step_verification`, `terminate_other_sessions`, `terminate_session`, `turn_off_two_step`, `upgrade_to_api6`, `verify_recovery_email` |
| `folder_settings` | `add_folder`, `delete_folder`, `edit_folder`, `get_folders`, `get_suggested_folders`, `reorder_folder` |
| `manage_sticker` | `add_sticker_set`, `archive_sticker_set`, `delete_sticker_set`, `get_my_archived_sticker_sets`, `get_my_sticker_sets`, `get_sticker_set_by_id`, `get_sticker_setting`, `get_stickers_by_emoji`, `get_stickers_by_set_ids`, `get_trend_sticker_sets`, `reorder_sticker_sets`, `search_stickers` |
| `manage_gif` | `add_to_my_gif_set`, `delete_all_my_gif_set`, `delete_my_gif_set`, `get_my_gif_set` |
| `manage_live` | `add_live_comment`, `get_current_live_location`, `get_live_comments`, `get_live_play_url`, `get_live_replay_viewers`, `get_live_report`, `get_live_status`, `get_live_viewers`, `live_player`, `report_live`, `send_live`, `set_current_live_location`, `set_live_setting`, `stop_live`, `stop_live_location` |
| `manage_voice_chat` | `check_voice_chat_participants`, `discard_voice_chat`, `get_chat_voice_chat`, `get_voice_chat_participants`, `get_voice_chat_updates`, `invite_to_voice_chat`, `join_voice_chat`, `leave_voice_chat`, `play_voice_chat`, `send_voice_chat_activity`, `set_voice_chat_setting`, `set_voice_chat_state`, `start_voice_chat`, `voice_chat_player` |
| `upload_file` | `upload_file` |
| `download_file` | `download_file` |
| `manage_extra` | `feedback_voice_transcription`, `get_available_reactions`, `get_link_from_app_url`, `get_location_view`, `get_time`, `get_themes`, `get_wallet_transaction_message`, `get_wallpapers`, `reset_wallpapers` |
| `manual_login` | `request_login`, `verify_login` |

## Always Allowed Methods

The following methods are **always exempt** from scope restrictions and will never raise `PermissionError`:

`start`, `connect`, `disconnect`, `close`, `stop`, `run`, `request`, `sign_in`, `send_code`, `get_my_guid`, `get_guid`, `get_chat_info`, `add_handler`, `remove_handler`, `get_updates`, `get_chat_updates`, `get_chats_updates`, `heartbeat`, `logger`