# Changelog

## Version 1.23.0 — Released December 21, 2026

### 🏷️ License Change

- The license has been changed.

### 🏷️ New Features

**+ Added `LivePlayer` class for playing video in live streams**

**+ Added `VoiceChatPlayer` class for playing music in voice chats — complete and more powerful than the previous approach**

### 🏷️ New Features in the Bot Class

+ Added `on_chat_keypad` decorator for direct interaction with the keyboard below chat
+ Added `ButtonID` and `CallbackID` filters to retrieve chat keypad and inline keypad button IDs
+ Added `set_webhook` method as an alias for `register_all_endpoints`
+ Added a new error handler for better management of metadata count
+ Added `trim_metadata` parameter to message and media sending methods; if the number of metadata items exceeds the allowed limit, metadata is applied up to the allowed limit
+ Added `parse_mode` parameter to message and media sending methods to specify the metadata type (Markdown, HTML, or no metadata applied)
+ Added a tag to disable metadata application within a specified range
+ Added the following methods to the `MessageSaver` class (bot class database):
  - `get_group_members`
  - `add_warning`
  - `remove_warning`
  - `get_warnings`
  - `count_warnings`
  - `clear_warnings`
  - `clean_warnings`
  - `get_top_warned`
  - `mute_user`
  - `unmute_user`
  - `get_muted_users`
  - `is_muted`
  - `count_muted`
  - `clean_mutes`

Updated `MessageSaver` Methods:
- `get_chats`
- `get_stats`
- `clear_chat_history`

* All `MessageSaver` methods are now also compatible when used in synchronous mode.

### 🏷️ New Features in the Messenger and Shad Classes

+ Added `request_login` and `verify_login` methods for when the `login_mode` parameter is set to `manual`
+ Added `live_player` method for playing video in live streams
+ Added `voice_chat_player` method for professional music playback in voice chats, alongside the existing `play_voice_chat` method
+ Added `login_mode` parameter to specify the login type and session creation
+ Added `scopes` parameter to apply restrictions to the library — added at the request of one of the users
+ Added `trim_metadata` parameter to message and media sending methods; if the number of metadata items exceeds the allowed limit, metadata is applied up to the allowed limit
+ Added `parse_mode` parameter to message and media sending methods to specify the metadata type (Markdown, HTML, or no metadata applied)
+ Added a new error handler for better management of metadata count
+ Added new enums for using Scope (applying restrictions to methods)
+ Added a tag to disable metadata application within a specified range
+ Added a success message when the WebSocket connects

### 🏷️ New Features and Changes in the Rubino Class

+ Added `download_avatar` method for downloading a page's avatar
+ Added a new error handler class for when a user has no avatar
+ Improved and fixed a bug in the `download_post` method

### 🏷️ General New Feature Across the Entire Library

+ Added `verify_ssl` parameter to enable or disable SSL verification (enabled by default)

### 🏷️ Removed Feature from the Messenger and Shad Classes

- Removed displaying sensitive and personal information from the logger at the request of users