"""Message saving system using RAM or SQLite (mutually exclusive)."""
from ..hybrid import wrap_methods

import asyncio
import json
import time
import aiosqlite

from ..data import Data

SCHEMA_VERSION = 2

_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS messages (
    chat_id TEXT, message_id TEXT, author_id TEXT,
    text TEXT, update_type TEXT, timestamp REAL, message_time TEXT,
    is_edited INTEGER, is_reply INTEGER, reply_to_message_id TEXT,
    file_id TEXT, file_name TEXT, file_size INTEGER, file_type TEXT,
    is_sticker INTEGER, sticker_id TEXT, is_poll INTEGER, poll_options TEXT, poll_question TEXT,
    is_location INTEGER, sender_type TEXT, is_command INTEGER, command TEXT,
    is_forwarded INTEGER, is_forwarded_from_user INTEGER, is_forwarded_from_channel INTEGER,
    is_forwarded_from_bot INTEGER, is_forwarded_no_link INTEGER,
    forward_type TEXT, forward_sender_id TEXT, forward_chat_id TEXT,
    forward_message_id TEXT, forward_title TEXT,
    metadata TEXT, metadata_types TEXT,
    is_text INTEGER, is_image INTEGER, is_video INTEGER,
    is_voice INTEGER, is_music INTEGER,
    edit_count INTEGER DEFAULT 0,
    PRIMARY KEY (chat_id, message_id)
)
"""
_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_messages_chat_ts ON messages (chat_id, timestamp)",
    "CREATE INDEX IF NOT EXISTS idx_messages_chat_author_ts ON messages (chat_id, author_id, timestamp)",
)

_EDITS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS message_edits (
    chat_id TEXT, message_id TEXT, author_id TEXT,
    text TEXT, edit_index INTEGER, reply_to_message_id TEXT,
    metadata TEXT, metadata_types TEXT,
    timestamp REAL,
    PRIMARY KEY (chat_id, message_id, edit_index)
)
"""
_EDITS_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_edits_chat_msg ON message_edits (chat_id, message_id, edit_index)",
)

_DELETED_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS deleted_messages (
    chat_id TEXT, message_id TEXT, author_id TEXT,
    text TEXT, update_type TEXT, timestamp REAL, message_time TEXT,
    is_edited INTEGER, is_reply INTEGER, reply_to_message_id TEXT,
    file_id TEXT, file_name TEXT, file_size INTEGER, file_type TEXT,
    is_sticker INTEGER, sticker_id TEXT, is_poll INTEGER, poll_options TEXT, poll_question TEXT,
    is_location INTEGER, sender_type TEXT, is_command INTEGER, command TEXT,
    is_forwarded INTEGER, is_forwarded_from_user INTEGER, is_forwarded_from_channel INTEGER,
    is_forwarded_from_bot INTEGER, is_forwarded_no_link INTEGER,
    forward_type TEXT, forward_sender_id TEXT, forward_chat_id TEXT,
    forward_message_id TEXT, forward_title TEXT,
    metadata TEXT, metadata_types TEXT,
    is_text INTEGER, is_image INTEGER, is_video INTEGER,
    is_voice INTEGER, is_music INTEGER,
    edit_count INTEGER DEFAULT 0,
    deleted_at REAL,
    PRIMARY KEY (chat_id, message_id)
)
"""
_DELETED_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_deleted_chat_time ON deleted_messages (chat_id, deleted_at)",
    "CREATE INDEX IF NOT EXISTS idx_deleted_chat_author ON deleted_messages (chat_id, author_id)",
)

_WARNINGS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS warnings (
    chat_id TEXT, author_id TEXT,
    reason TEXT, warned_by TEXT, timestamp REAL,
    PRIMARY KEY (chat_id, author_id, timestamp)
)
"""
_WARNINGS_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_warnings_chat_author ON warnings (chat_id, author_id)",
    "CREATE INDEX IF NOT EXISTS idx_warnings_chat_ts ON warnings (chat_id, timestamp)",
)

_MUTES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS muted_users (
    chat_id TEXT, author_id TEXT,
    muted_by TEXT, reason TEXT,
    muted_at REAL, until REAL,
    PRIMARY KEY (chat_id, author_id)
)
"""
_MUTES_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_mutes_chat ON muted_users (chat_id)",
    "CREATE INDEX IF NOT EXISTS idx_mutes_chat_author ON muted_users (chat_id, author_id)",
    "CREATE INDEX IF NOT EXISTS idx_mutes_until ON muted_users (until)",
)

_BOOL_FIELDS = (
    "is_edited", "is_reply", "is_sticker", "is_poll", "is_location", "is_command",
    "is_forwarded", "is_forwarded_from_user", "is_forwarded_from_channel",
    "is_forwarded_from_bot", "is_forwarded_no_link",
    "is_text", "is_image", "is_video", "is_voice", "is_music",
)

_PLAIN_FIELDS = (
    "text", "update_type", "message_time", "reply_to_message_id",
    "file_id", "file_name", "file_size", "sticker_id", "sender_type", "command",
    "forward_type", "forward_sender_id", "forward_chat_id", "forward_message_id",
    "forward_title", "poll_question",
)

_JSON_FIELDS = ("poll_options", "metadata", "metadata_types")

_STAT_FLAGS = {
    "text_messages": "is_text", "image_messages": "is_image",
    "video_messages": "is_video", "voice_messages": "is_voice",
    "music_messages": "is_music", "sticker_messages": "is_sticker",
    "forwarded_messages": "is_forwarded",
    "forwarded_from_user_messages": "is_forwarded_from_user",
    "forwarded_from_channel_messages": "is_forwarded_from_channel",
    "forwarded_from_bot_messages": "is_forwarded_from_bot",
    "edited_messages": "is_edited",
    "poll_messages": "is_poll",
    "location_messages": "is_location",
    "reply_messages": "is_reply",
}

def _missing(*values) -> bool:
    return any(v is None or v == "" for v in values)

def _ts(info: dict) -> float:
    try:
        return float(info.get("timestamp") or 0)
    except (TypeError, ValueError):
        return 0.0

class MessageSaver:
    def __init__(self, session_name: str, persistent: bool = True, bot=None,
                 max_ram_per_chat: int = 1000):
        self.persistent = persistent
        self._bot = bot
        self.ram_cache = {}
        self.deleted_cache = {}
        self.warnings_cache = {}
        self.mutes_cache = {}
        self.max_ram_per_chat = max_ram_per_chat
        self._closed = False
        self.conn = None
        self._lock = asyncio.Lock()
        self._ready = False
        self.db_path = f"{session_name}_saver.db" if persistent else None

    async def init(self):
        if not self.persistent or self._ready or self._closed:
            return
        async with self._lock:
            if self._ready or self._closed:
                return
            try:
                self.conn = await aiosqlite.connect(self.db_path)
                await self.conn.execute("PRAGMA journal_mode=WAL")
                await self.conn.execute("PRAGMA synchronous=NORMAL")
                await self.conn.execute("PRAGMA wal_autocheckpoint=100")
                await self._init_schema()
                self._ready = True
            except Exception as e:
                self._log(f"MessageSaver init error: {e}")
                if self.conn is not None:
                    try:
                        await self.conn.close()
                    except Exception:
                        pass
                    self.conn = None
                raise

    async def _init_schema(self):
        await self.conn.execute(_TABLE_SQL)
        await self.conn.execute(_EDITS_TABLE_SQL)
        await self.conn.execute(_DELETED_TABLE_SQL)
        await self.conn.execute(_WARNINGS_TABLE_SQL)
        await self.conn.execute(_MUTES_TABLE_SQL)
        for sql in (_INDEX_SQL + _EDITS_INDEX_SQL + _DELETED_INDEX_SQL
                    + _WARNINGS_INDEX_SQL + _MUTES_INDEX_SQL):
            await self.conn.execute(sql)
        await self.conn.execute(f"PRAGMA user_version = {int(SCHEMA_VERSION)}")
        await self.conn.commit()

    def _log(self, msg: str):
        if self._bot and getattr(self._bot, "logger", None):
            self._bot.logger.error(msg)

    async def _ensure(self) -> bool:
        try:
            await self.init()
        except Exception as e:
            self._log(f"MessageSaver init failed: {e}")
            return False
        return self.conn is not None

    async def _execute(self, sql: str, params: tuple = ()):
        if not self.persistent:
            return None
        if self._closed:
            self._log("MessageSaver._execute called after close()")
            return None
        if not await self._ensure():
            return None
        async with self._lock:
            try:
                async with self.conn.execute(sql, params) as cur:
                    rowcount = cur.rowcount
                await self.conn.commit()
                return rowcount
            except aiosqlite.Error as e:
                self._log(f"MessageSaver DB error: {e} | SQL={sql[:80]!r}")
                try:
                    await self.conn.rollback()
                except aiosqlite.Error:
                    pass
                return None

    async def _fetchone(self, sql: str, params: tuple = ()):
        if not self.persistent or self._closed:
            return None
        if not await self._ensure():
            return None
        async with self._lock:
            try:
                async with self.conn.execute(sql, params) as cur:
                    return await cur.fetchone()
            except aiosqlite.Error as e:
                self._log(f"MessageSaver DB fetch error: {e} | SQL={sql[:80]!r}")
                return None

    async def _fetchall(self, sql: str, params: tuple = ()):
        if not self.persistent or self._closed:
            return [], []
        if not await self._ensure():
            return [], []
        async with self._lock:
            try:
                async with self.conn.execute(sql, params) as cur:
                    rows = await cur.fetchall()
                    cols = [c[0] for c in cur.description]
                    return rows, cols
            except aiosqlite.Error as e:
                self._log(f"MessageSaver DB fetch error: {e} | SQL={sql[:80]!r}")
                return [], []

    def _convert_bools(self, info: dict) -> dict:
        if not info:
            return info
        for field in _BOOL_FIELDS:
            if field in info:
                info[field] = bool(info[field])
        return info

    def _format_result(self, info: dict):
        if not info:
            return None
        info = dict(info)
        for json_field in _JSON_FIELDS:
            if info.get(json_field) and isinstance(info[json_field], str):
                try:
                    info[json_field] = json.loads(info[json_field])
                except (json.JSONDecodeError, TypeError):
                    pass
        info = self._convert_bools(info)
        if self._bot and getattr(self._bot, "as_dict", False):
            return info
        return Data(info)

    def _format_list(self, items: list):
        formatted = [self._format_result(r) for r in items]
        if self._bot and getattr(self._bot, "as_dict", False):
            return formatted
        return Data(formatted)

    async def _query_messages(self, where: str, params: tuple, order: str = "DESC", limit: int = 10) -> list:
        if not self.persistent:
            return []
        order = "ASC" if str(order).upper() == "ASC" else "DESC"
        rows, cols = await self._fetchall(
            f"SELECT * FROM messages WHERE {where} ORDER BY timestamp {order} LIMIT ?",
            params + (int(limit),),
        )
        return [dict(zip(cols, row)) for row in rows]

    @staticmethod
    def _norm_ts(raw_ts) -> float:
        try:
            return float(raw_ts) if raw_ts is not None else time.time()
        except (TypeError, ValueError):
            return time.time()

    @staticmethod
    def _escape_like(text: str) -> str:
        return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @staticmethod
    def _chat_type(chat_id: str):
        cid = str(chat_id)
        if cid.startswith("c0"):
            return "channel"
        if cid.startswith("g0"):
            return "group"
        if cid.startswith("b0"):
            return "user"

    async def save(self, chat_id: str, message_id: str, author_id: str, **extra_data):
        if _missing(chat_id, message_id, author_id):
            return
        chat_id, message_id = str(chat_id), str(message_id)

        def dump_json(data):
            if data is None:
                return None
            if isinstance(data, Data):
                data = data.to_dict()
            if isinstance(data, (dict, list)):
                return json.dumps(data, ensure_ascii=False)
            return data

        info = {
            "chat_id": chat_id, "message_id": message_id, "author_id": author_id,
            "timestamp": self._norm_ts(extra_data.get("timestamp")),
            "file_type": "sticker" if extra_data.get("is_sticker") else extra_data.get("file_type"),
        }
        for f in _PLAIN_FIELDS:
            info[f] = extra_data.get(f)
        for f in _BOOL_FIELDS:
            info[f] = 1 if extra_data.get(f) else 0
        for f in _JSON_FIELDS:
            info[f] = dump_json(extra_data.get(f))

        edited = 1 if extra_data.get("is_edited") else 0

        if self.persistent:
            if edited:
                row = await self._fetchone(
                    "SELECT 1 FROM message_edits WHERE chat_id=? AND message_id=? AND edit_index=0",
                    (chat_id, message_id),
                )
                if not row:
                    prev = await self._fetchone(
                        "SELECT text, timestamp, metadata, metadata_types FROM messages "
                        "WHERE chat_id=? AND message_id=?",
                        (chat_id, message_id),
                    )
                    if prev:
                        await self._execute(
                            "INSERT OR IGNORE INTO message_edits "
                            "(chat_id, message_id, author_id, text, edit_index, reply_to_message_id, metadata, metadata_types, timestamp) "
                            "VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?)",
                            (chat_id, message_id, info.get("author_id"), prev[0],
                             info.get("reply_to_message_id"),
                             prev[2], prev[3], prev[1]),
                        )
                await self._execute(
                    "INSERT INTO message_edits "
                    "(chat_id, message_id, author_id, text, edit_index, reply_to_message_id, metadata, metadata_types, timestamp) "
                    "SELECT ?, ?, ?, ?, COALESCE(MAX(edit_index), -1) + 1, ?, ?, ?, ? "
                    "FROM message_edits WHERE chat_id = ? AND message_id = ?",
                    (chat_id, message_id, info.get("author_id"), info.get("text"),
                     info.get("reply_to_message_id"),
                     info.get("metadata"), info.get("metadata_types"),
                     info.get("timestamp") or time.time(),
                     chat_id, message_id),
                )

            info["edit_count"] = edited
            columns = ", ".join(info.keys())
            placeholders = ", ".join(["?"] * len(info))
            updates = ", ".join(
                f"{c} = excluded.{c}" for c in info
                if c not in ("chat_id", "message_id", "edit_count")
            )
            await self._execute(
                f"INSERT INTO messages ({columns}) VALUES ({placeholders}) "
                f"ON CONFLICT (chat_id, message_id) DO UPDATE SET {updates}, "
                f"edit_count = COALESCE(messages.edit_count, 0) + excluded.edit_count",
                tuple(info.values()),
            )
        else:
            chat = self.ram_cache.setdefault(chat_id, {})
            previous = chat.pop(message_id, None)
            hist = list((previous or {}).get("edit_history") or [])
            if edited:
                if not hist and previous:
                    hist.append({
                        "chat_id": chat_id,
                        "message_id": message_id,
                        "author_id": previous.get("author_id"),
                        "text": previous.get("text"),
                        "edit_index": 0,
                        "reply_to_message_id": previous.get("reply_to_message_id"),
                        "metadata": previous.get("metadata"),
                        "metadata_types": previous.get("metadata_types"),
                        "timestamp": previous.get("timestamp"),
                    })
                hist.append({
                    "chat_id": chat_id,
                    "message_id": message_id,
                    "author_id": info.get("author_id"),
                    "text": info.get("text"),
                    "edit_index": hist[-1]["edit_index"] + 1 if hist else 0,
                    "reply_to_message_id": info.get("reply_to_message_id"),
                    "metadata": info.get("metadata"),
                    "metadata_types": info.get("metadata_types"),
                    "timestamp": info.get("timestamp"),
                })
            info["edit_history"] = hist
            info["edit_count"] = int((previous or {}).get("edit_count") or 0) + edited
            chat[message_id] = info
            while len(chat) > self.max_ram_per_chat:
                chat.pop(next(iter(chat)))

    async def get_author(self, chat_id: str, message_id: str):
        if _missing(chat_id, message_id):
            return None
        chat_id, message_id = str(chat_id), str(message_id)

        if self.persistent:
            row = await self._fetchone(
                "SELECT author_id FROM messages WHERE chat_id = ? AND message_id = ?",
                (chat_id, message_id),
            )
            return row[0] if row else None

        return self.ram_cache.get(chat_id, {}).get(message_id, {}).get("author_id")

    async def get_message_info(self, chat_id: str, message_id: str):
        if _missing(chat_id, message_id):
            return None
        chat_id, message_id = str(chat_id), str(message_id)

        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT * FROM messages WHERE chat_id = ? AND message_id = ?",
                (chat_id, message_id),
            )
            return self._format_result(dict(zip(cols, rows[0]))) if rows else None

        info = self.ram_cache.get(chat_id, {}).get(message_id)
        return self._format_result(info) if info else None

    async def get_edit_history(self, chat_id: str, message_id: str, limit: int = None):
        if _missing(chat_id, message_id):
            return self._format_list([])
        chat_id, message_id = str(chat_id), str(message_id)

        if self.persistent:
            sql = ("SELECT * FROM message_edits WHERE chat_id=? AND message_id=? "
                   "ORDER BY edit_index ASC")
            params = (chat_id, message_id)
            if limit is not None:
                sql += " LIMIT ?"
                params += (int(limit),)
            rows, cols = await self._fetchall(sql, params)
            return self._format_list([dict(zip(cols, r)) for r in rows])

        info = self.ram_cache.get(chat_id, {}).get(message_id)
        hist = (info or {}).get("edit_history") or []
        return self._format_list(hist[:limit] if limit is not None else hist)

    async def get_edited_messages(self, chat_id: str, limit: int = 50):
        if _missing(chat_id):
            return self._format_list([])
        chat_id = str(chat_id)

        if self.persistent:
            rows = await self._query_messages("chat_id = ? AND is_edited = 1", (chat_id,), limit=limit)
            return self._format_list(rows)

        msgs = [m for m in self.ram_cache.get(chat_id, {}).values() if m.get("is_edited")]
        msgs.sort(key=_ts, reverse=True)
        return self._format_list(msgs[:limit])

    async def get_deleted_messages(self, chat_id: str, limit: int = 50):
        if _missing(chat_id):
            return self._format_list([])
        chat_id = str(chat_id)

        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT * FROM deleted_messages WHERE chat_id = ? "
                "ORDER BY deleted_at DESC LIMIT ?",
                (chat_id, int(limit)),
            )
            return self._format_list([dict(zip(cols, r)) for r in rows])

        msgs = list(self.deleted_cache.get(chat_id, {}).values())
        msgs.sort(key=lambda m: float(m.get("deleted_at") or 0), reverse=True)
        return self._format_list(msgs[:limit])

    async def get_deleted_message(self, chat_id: str, message_id: str):
        if _missing(chat_id, message_id):
            return None
        chat_id, message_id = str(chat_id), str(message_id)

        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT * FROM deleted_messages WHERE chat_id = ? AND message_id = ?",
                (chat_id, message_id),
            )
            return self._format_result(dict(zip(cols, rows[0]))) if rows else None

        info = self.deleted_cache.get(chat_id, {}).get(message_id)
        return self._format_result(info) if info else None

    async def count_deleted(self, chat_id: str = None, author_id: str = None) -> int:
        if self.persistent:
            query = "SELECT COUNT(*) FROM deleted_messages WHERE 1=1"
            params = []
            if chat_id is not None:
                query += " AND chat_id = ?"
                params.append(str(chat_id))
            if author_id is not None:
                query += " AND author_id = ?"
                params.append(str(author_id))
            row = await self._fetchone(query, tuple(params))
            return row[0] if row else 0

        if chat_id is not None:
            bucket = self.deleted_cache.get(str(chat_id), {})
            if author_id is not None:
                return sum(1 for m in bucket.values()
                           if m.get("author_id") == str(author_id))
            return len(bucket)

        total = 0
        for bucket in self.deleted_cache.values():
            if author_id is not None:
                total += sum(1 for m in bucket.values()
                             if m.get("author_id") == str(author_id))
            else:
                total += len(bucket)
        return total

    async def get_user_messages(self, chat_id: str, author_id: str, limit: int = 50):
        if _missing(chat_id, author_id):
            return self._format_list([])
        chat_id, author_id = str(chat_id), str(author_id)

        if self.persistent:
            rows = await self._query_messages(
                "chat_id = ? AND author_id = ?", (chat_id, author_id), limit=limit
            )
            return self._format_list(rows)

        msgs = [m for m in self.ram_cache.get(chat_id, {}).values() if m.get("author_id") == author_id]
        msgs.sort(key=_ts, reverse=True)
        return self._format_list(msgs[:limit])

    async def get_chat_history(self, chat_id: str, limit: int = 50):
        if _missing(chat_id):
            return self._format_list([])
        chat_id = str(chat_id)

        if self.persistent:
            rows = await self._query_messages("chat_id = ?", (chat_id,), limit=limit)
            return self._format_list(rows)

        msgs = list(self.ram_cache.get(chat_id, {}).values())
        msgs.sort(key=_ts, reverse=True)
        return self._format_list(msgs[:limit])

    async def count_messages(self, chat_id: str = None, author_id: str = None) -> int:
        if self.persistent:
            query = "SELECT COUNT(*) FROM messages WHERE 1=1"
            params = []
            if chat_id is not None:
                query += " AND chat_id = ?"
                params.append(str(chat_id))
            if author_id is not None:
                query += " AND author_id = ?"
                params.append(str(author_id))
            row = await self._fetchone(query, tuple(params))
            return row[0] if row else 0

        count = 0
        for cid, msgs in self.ram_cache.items():
            if chat_id is not None and cid != str(chat_id):
                continue
            for m in msgs.values():
                if author_id is not None and m.get("author_id") != str(author_id):
                    continue
                count += 1
        return count

    async def search_messages(self, chat_id: str, query: str, limit: int = 10):
        if _missing(chat_id, query):
            return self._format_list([])
        chat_id, query = str(chat_id), str(query)

        if self.persistent:
            rows = await self._query_messages(
                "chat_id = ? AND text LIKE ? ESCAPE '\\'",
                (chat_id, f"%{self._escape_like(query)}%"),
                limit=limit,
            )
            return self._format_list(rows)

        q = query.lower()
        results = [
            m for m in self.ram_cache.get(chat_id, {}).values()
            if m.get("text") and q in m["text"].lower()
        ]
        results.sort(key=_ts, reverse=True)
        return self._format_list(results[:limit])

    async def search_deleted(self, chat_id: str, query: str, limit: int = 10):
        if _missing(chat_id, query):
            return self._format_list([])
        chat_id, query = str(chat_id), str(query)

        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT * FROM deleted_messages WHERE chat_id = ? "
                "AND text LIKE ? ESCAPE '\\' ORDER BY deleted_at DESC LIMIT ?",
                (chat_id, f"%{self._escape_like(query)}%", int(limit)),
            )
            return self._format_list([dict(zip(cols, r)) for r in rows])

        q = query.lower()
        results = [
            m for m in self.deleted_cache.get(chat_id, {}).values()
            if m.get("text") and q in m["text"].lower()
        ]
        results.sort(key=lambda m: float(m.get("deleted_at") or 0), reverse=True)
        return self._format_list(results[:limit])

    async def search_edited(self, chat_id: str, query: str, limit: int = 10):
        if _missing(chat_id, query):
            return self._format_list([])
        chat_id, query = str(chat_id), str(query)

        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT * FROM message_edits WHERE chat_id = ? "
                "AND text LIKE ? ESCAPE '\\' ORDER BY timestamp DESC LIMIT ?",
                (chat_id, f"%{self._escape_like(query)}%", int(limit)),
            )
            return self._format_list([dict(zip(cols, r)) for r in rows])

        q = query.lower()
        results = []
        for m in self.ram_cache.get(chat_id, {}).values():
            for h in (m.get("edit_history") or []):
                if h.get("text") and q in h["text"].lower():
                    item = dict(h)
                    item["message_id"] = m.get("message_id")
                    results.append(item)
        results.sort(key=lambda x: float(x.get("timestamp") or 0), reverse=True)
        return self._format_list(results[:limit])

    async def _edge_message(self, chat_id, author_id, order: str):
        if _missing(chat_id):
            return None
        chat_id = str(chat_id)
        author_id = str(author_id) if author_id is not None else None

        if self.persistent:
            if author_id:
                rows = await self._query_messages(
                    "chat_id = ? AND author_id = ?", (chat_id, author_id), order=order, limit=1
                )
            else:
                rows = await self._query_messages("chat_id = ?", (chat_id,), order=order, limit=1)
            return self._format_result(rows[0]) if rows else None

        msgs = list(self.ram_cache.get(chat_id, {}).values())
        if author_id:
            msgs = [m for m in msgs if m.get("author_id") == author_id]
        if not msgs:
            return None
        msgs.sort(key=_ts, reverse=(order == "DESC"))
        return self._format_result(msgs[0])

    async def get_last_message(self, chat_id: str, author_id: str = None):
        return await self._edge_message(chat_id, author_id, "DESC")

    async def get_first_message(self, chat_id: str, author_id: str = None):
        return await self._edge_message(chat_id, author_id, "ASC")

    async def clear_chat_history(self, chat_id: str) -> int:
        if _missing(chat_id):
            return 0
        chat_id = str(chat_id)

        if self.persistent:
            count = await self._execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
            await self._execute("DELETE FROM message_edits WHERE chat_id = ?", (chat_id,))
            await self._execute("DELETE FROM deleted_messages WHERE chat_id = ?", (chat_id,))
            await self._execute("DELETE FROM warnings WHERE chat_id = ?", (chat_id,))
            await self._execute("DELETE FROM muted_users WHERE chat_id = ?", (chat_id,))
            return count or 0

        self.deleted_cache.pop(chat_id, None)
        self.warnings_cache.pop(chat_id, None)
        self.mutes_cache.pop(chat_id, None)
        return len(self.ram_cache.pop(chat_id, {}))

    async def get_stats(self, chat_id: str = None, author_id: str = None):
        stats = {"total_messages": 0, **{key: 0 for key in _STAT_FLAGS},
                 "total_edits": 0, "deleted_count": 0,
                 "warnings_count": 0, "muted_count": 0}

        if self.persistent:
            sums = ", ".join(f"SUM({col})" for col in _STAT_FLAGS.values())
            query = f"SELECT COUNT(*), {sums}, SUM(edit_count) FROM messages"
            conditions, params = [], []
            if chat_id is not None:
                conditions.append("chat_id = ?")
                params.append(str(chat_id))
            if author_id is not None:
                conditions.append("author_id = ?")
                params.append(str(author_id))
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
            row = await self._fetchone(query, tuple(params))
            if row and row[0]:
                stats["total_messages"] = row[0]
                for i, key in enumerate(_STAT_FLAGS, start=1):
                    stats[key] = row[i] or 0
                stats["total_edits"] = row[len(_STAT_FLAGS) + 1] or 0
            stats["deleted_count"] = await self.count_deleted(chat_id, author_id)
            stats["warnings_count"] = await self.count_warnings(chat_id, author_id)
            stats["muted_count"] = await self.count_muted(chat_id)
            return self._format_result(stats)

        targets = [str(chat_id)] if chat_id is not None else list(self.ram_cache.keys())
        for cid in targets:
            for m in self.ram_cache.get(cid, {}).values():
                if author_id is not None and m.get("author_id") != str(author_id):
                    continue
                stats["total_messages"] += 1
                stats["total_edits"] += int(m.get("edit_count") or 0)
                for key, col in _STAT_FLAGS.items():
                    if m.get(col):
                        stats[key] += 1
        stats["deleted_count"] = await self.count_deleted(chat_id, author_id)
        stats["warnings_count"] = await self.count_warnings(chat_id, author_id)
        stats["muted_count"] = await self.count_muted(chat_id)
        return self._format_result(stats)

    async def get_active_users(self, chat_id: str, limit: int = 10):
        """Return the most active users in a chat as [{author_id, count}, ...]."""
        if _missing(chat_id):
            return self._format_list([])
        chat_id = str(chat_id)

        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT author_id, COUNT(*) AS count FROM messages "
                "WHERE chat_id = ? AND author_id IS NOT NULL "
                "GROUP BY author_id ORDER BY count DESC LIMIT ?",
                (chat_id, int(limit)),
            )
            items = [dict(zip(cols, r)) for r in rows]
        else:
            counts = {}
            for m in self.ram_cache.get(chat_id, {}).values():
                aid = m.get("author_id")
                if aid:
                    counts[aid] = counts.get(aid, 0) + 1
            ordered = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:limit]
            items = [{"author_id": aid, "count": cnt} for aid, cnt in ordered]

        return self._format_list(items)

    async def get_chats(self):
        """Return distinct chat_ids that have stored messages."""
        if not self.persistent:
            return self._format_list([
                {"chat_id": cid, "chat_type": self._chat_type(cid)}
                for cid in self.ram_cache.keys()
            ])

        if not await self._ensure():
            return self._format_list([])
        async with self._lock:
            try:
                async with self.conn.execute(
                    "SELECT DISTINCT chat_id FROM messages"
                ) as cur:
                    rows = await cur.fetchall()
                    return self._format_list([
                        {"chat_id": r[0], "chat_type": self._chat_type(r[0])}
                        for r in rows
                    ])
            except aiosqlite.Error as e:
                self._log(f"MessageSaver get_chats error: {e}")
                return self._format_list([])

    async def get_group_members(self, chat_id: str):
        """Return a group's distinct author_ids as a list. Only for groups."""
        if _missing(chat_id):
            return self._format_result(None)
        chat_id = str(chat_id)

        if not chat_id.startswith("g0"):
            return self._format_result(None)

        if self.persistent:
            rows, _ = await self._fetchall(
                "SELECT DISTINCT author_id FROM messages "
                "WHERE chat_id = ? AND author_id IS NOT NULL",
                (chat_id,),
            )
            author_ids = [r[0] for r in rows]
        else:
            author_ids = list({
                m.get("author_id")
                for m in self.ram_cache.get(chat_id, {}).values()
                if m.get("author_id")
            })

        return self._format_result({
            "chat_id": chat_id,
            "author_ids": author_ids,
        })

    async def get_top_chats(self, limit: int = 10):
        """Return chat_ids ordered by stored message count (descending)."""
        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT chat_id, COUNT(*) AS count FROM messages "
                "GROUP BY chat_id ORDER BY count DESC LIMIT ?",
                (int(limit),),
            )
            items = [dict(zip(cols, r)) for r in rows]
        else:
            ordered = sorted(
                ((cid, len(msgs)) for cid, msgs in self.ram_cache.items() if msgs),
                key=lambda x: x[1],
                reverse=True,
            )[:limit]
            items = [{"chat_id": cid, "count": cnt} for cid, cnt in ordered]

        return self._format_list(items)

    async def delete_message(self, chat_id: str, message_id: str, event_data: dict = None):
        if _missing(chat_id, message_id):
            return
        chat_id, message_id = str(chat_id), str(message_id)

        if self.persistent:
            await self._execute(
                """INSERT OR REPLACE INTO deleted_messages
                   SELECT *, ? FROM messages WHERE chat_id = ? AND message_id = ?""",
                (time.time(), chat_id, message_id),
            )
            await self._execute(
                """INSERT OR IGNORE INTO deleted_messages
                   (chat_id, message_id, deleted_at) VALUES (?, ?, ?)""",
                (chat_id, message_id, time.time()),
            )
            await self._execute(
                "DELETE FROM messages WHERE chat_id = ? AND message_id = ?",
                (chat_id, message_id),
            )
            await self._execute(
                "DELETE FROM message_edits WHERE chat_id = ? AND message_id = ?",
                (chat_id, message_id),
            )
        else:
            chat = self.ram_cache.get(chat_id)
            info = chat.pop(message_id, None) if chat else None
            if not info:
                info = {"chat_id": chat_id, "message_id": message_id}
            snapshot = dict(info)
            snapshot["deleted_at"] = time.time()
            deleted = self.deleted_cache.setdefault(chat_id, {})
            deleted[message_id] = snapshot
            while len(deleted) > self.max_ram_per_chat:
                deleted.pop(next(iter(deleted)))

    async def clean(self, keep_last: int = None, max_age_days: int = None) -> int:
        deleted = 0

        if self.persistent:
            if keep_last is not None and keep_last > 0:
                count = await self._execute(
                    """DELETE FROM messages WHERE rowid IN (
                           SELECT rowid FROM (
                               SELECT rowid,
                                      ROW_NUMBER() OVER (
                                          PARTITION BY chat_id ORDER BY timestamp DESC
                                      ) AS rn
                               FROM messages
                           ) WHERE rn > ?
                       )""",
                    (int(keep_last),),
                )
                deleted += count or 0

            if max_age_days is not None and max_age_days > 0:
                cutoff = time.time() - (max_age_days * 86400)
                count = await self._execute("DELETE FROM messages WHERE timestamp < ?", (cutoff,))
                deleted += count or 0

            await self._execute(
                """DELETE FROM message_edits WHERE NOT EXISTS (
                       SELECT 1 FROM messages m
                       WHERE m.chat_id = message_edits.chat_id
                         AND m.message_id = message_edits.message_id
                   )"""
            )

            return deleted

        if keep_last is not None and keep_last > 0:
            for cid in list(self.ram_cache.keys()):
                msgs = sorted(self.ram_cache[cid].items(), key=lambda x: _ts(x[1]), reverse=True)
                for mid, _ in msgs[keep_last:]:
                    del self.ram_cache[cid][mid]
                    deleted += 1

        if max_age_days is not None and max_age_days > 0:
            cutoff = time.time() - (max_age_days * 86400)
            for cid in list(self.ram_cache.keys()):
                for mid in list(self.ram_cache[cid].keys()):
                    ts = _ts(self.ram_cache[cid][mid])
                    if ts and ts < cutoff:
                        del self.ram_cache[cid][mid]
                        deleted += 1

        return deleted

    async def clean_deleted(self, chat_id: str = None, keep_last: int = None,
                            max_age_days: int = None) -> int:
        """Delete old/extra rows from deleted_messages."""
        deleted = 0

        if self.persistent:
            conditions, params = [], []
            if chat_id is not None:
                conditions.append("chat_id = ?")
                params.append(str(chat_id))

            if keep_last is not None and keep_last > 0:
                where = (" AND " + " AND ".join(conditions)) if conditions else ""
                count = await self._execute(
                    f"""DELETE FROM deleted_messages WHERE rowid IN (
                            SELECT rowid FROM (
                                SELECT rowid,
                                       ROW_NUMBER() OVER (
                                           PARTITION BY chat_id ORDER BY deleted_at DESC
                                       ) AS rn
                                FROM deleted_messages
                                WHERE 1=1{where}
                            ) WHERE rn > ?
                        )""",
                    tuple(params) + (int(keep_last),),
                )
                deleted += count or 0

            if max_age_days is not None and max_age_days > 0:
                cutoff = time.time() - (max_age_days * 86400)
                query = "DELETE FROM deleted_messages WHERE deleted_at < ?"
                p = [cutoff]
                if chat_id is not None:
                    query += " AND chat_id = ?"
                    p.append(str(chat_id))
                count = await self._execute(query, tuple(p))
                deleted += count or 0

            return deleted

        targets = [str(chat_id)] if chat_id is not None else list(self.deleted_cache.keys())
        for cid in targets:
            bucket = self.deleted_cache.get(cid)
            if not bucket:
                continue
            if keep_last is not None and keep_last > 0:
                ordered = sorted(bucket.items(),
                                 key=lambda x: float(x[1].get("deleted_at") or 0),
                                 reverse=True)
                for mid, _ in ordered[keep_last:]:
                    del bucket[mid]
                    deleted += 1
            if max_age_days is not None and max_age_days > 0:
                cutoff = time.time() - (max_age_days * 86400)
                for mid in list(bucket.keys()):
                    ts = float(bucket[mid].get("deleted_at") or 0)
                    if ts and ts < cutoff:
                        del bucket[mid]
                        deleted += 1
            if not bucket:
                self.deleted_cache.pop(cid, None)

        return deleted

    async def add_warning(self, chat_id: str, author_id: str,
                          reason: str = None, warned_by: str = None):
        if _missing(chat_id, author_id):
            return
        chat_id, author_id = str(chat_id), str(author_id)
        ts = time.time()

        if self.persistent:
            await self._execute(
                "INSERT OR REPLACE INTO warnings "
                "(chat_id, author_id, reason, warned_by, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                (chat_id, author_id, reason, warned_by, ts),
            )
        else:
            bucket = self.warnings_cache.setdefault(chat_id, {}).setdefault(author_id, [])
            bucket.append({
                "chat_id": chat_id, "author_id": author_id,
                "reason": reason, "warned_by": warned_by, "timestamp": ts,
            })
            while len(bucket) > self.max_ram_per_chat:
                bucket.pop(0)

    async def get_warnings(self, chat_id: str, author_id: str = None, limit: int = None):
        if _missing(chat_id):
            return self._format_list([])
        chat_id = str(chat_id)

        if self.persistent:
            sql = "SELECT * FROM warnings WHERE chat_id = ?"
            params = [chat_id]
            if author_id is not None:
                sql += " AND author_id = ?"
                params.append(str(author_id))
            sql += " ORDER BY timestamp DESC"
            if limit is not None:
                sql += " LIMIT ?"
                params.append(int(limit))
            rows, cols = await self._fetchall(sql, tuple(params))
            return self._format_list([dict(zip(cols, r)) for r in rows])

        bucket = self.warnings_cache.get(chat_id, {})
        if author_id is not None:
            items = list(bucket.get(str(author_id), []))
        else:
            items = [w for lst in bucket.values() for w in lst]
        items.sort(key=lambda x: float(x.get("timestamp") or 0), reverse=True)
        if limit is not None:
            items = items[:int(limit)]
        return self._format_list(items)

    async def count_warnings(self, chat_id: str = None, author_id: str = None) -> int:
        if self.persistent:
            query = "SELECT COUNT(*) FROM warnings WHERE 1=1"
            params = []
            if chat_id is not None:
                query += " AND chat_id = ?"
                params.append(str(chat_id))
            if author_id is not None:
                query += " AND author_id = ?"
                params.append(str(author_id))
            row = await self._fetchone(query, tuple(params))
            return row[0] if row else 0

        count = 0
        targets = [str(chat_id)] if chat_id is not None else list(self.warnings_cache.keys())
        for cid in targets:
            bucket = self.warnings_cache.get(cid, {})
            if author_id is not None:
                count += len(bucket.get(str(author_id), []))
            else:
                count += sum(len(lst) for lst in bucket.values())
        return count

    async def remove_warning(self, chat_id: str, author_id: str) -> int:
        """Remove the most recent warning of a user in a chat."""
        if _missing(chat_id, author_id):
            return 0
        chat_id, author_id = str(chat_id), str(author_id)

        if self.persistent:
            row = await self._fetchone(
                "SELECT rowid FROM warnings "
                "WHERE chat_id = ? AND author_id = ? "
                "ORDER BY timestamp DESC LIMIT 1",
                (chat_id, author_id),
            )
            if not row:
                return 0
            count = await self._execute("DELETE FROM warnings WHERE rowid = ?", (row[0],))
            return count or 0

        bucket = self.warnings_cache.get(chat_id, {}).get(author_id)
        if not bucket:
            return 0
        bucket.sort(key=lambda w: float(w.get("timestamp") or 0))
        bucket.pop()
        if not bucket:
            self.warnings_cache[chat_id].pop(author_id, None)
        if not self.warnings_cache.get(chat_id):
            self.warnings_cache.pop(chat_id, None)
        return 1

    async def clear_warnings(self, chat_id: str, author_id: str = None) -> int:
        if _missing(chat_id):
            return 0
        chat_id = str(chat_id)

        if self.persistent:
            if author_id is None:
                count = await self._execute(
                    "DELETE FROM warnings WHERE chat_id = ?", (chat_id,)
                )
            else:
                count = await self._execute(
                    "DELETE FROM warnings WHERE chat_id = ? AND author_id = ?",
                    (chat_id, str(author_id)),
                )
            return count or 0

        if author_id is None:
            removed = sum(len(lst) for lst in self.warnings_cache.get(chat_id, {}).values())
            self.warnings_cache.pop(chat_id, None)
            return removed
        bucket = self.warnings_cache.get(chat_id, {}).pop(str(author_id), [])
        if not self.warnings_cache.get(chat_id):
            self.warnings_cache.pop(chat_id, None)
        return len(bucket)

    async def clean_warnings(self, chat_id: str = None, keep_last: int = None,
                             max_age_days: int = None) -> int:
        deleted = 0

        if self.persistent:
            conditions, params = [], []
            if chat_id is not None:
                conditions.append("chat_id = ?")
                params.append(str(chat_id))

            if keep_last is not None and keep_last > 0:
                where = (" AND " + " AND ".join(conditions)) if conditions else ""
                count = await self._execute(
                    f"""DELETE FROM warnings WHERE rowid IN (
                            SELECT rowid FROM (
                                SELECT rowid,
                                       ROW_NUMBER() OVER (
                                           PARTITION BY chat_id, author_id ORDER BY timestamp DESC
                                       ) AS rn
                                FROM warnings
                                WHERE 1=1{where}
                            ) WHERE rn > ?
                        )""",
                    tuple(params) + (int(keep_last),),
                )
                deleted += count or 0

            if max_age_days is not None and max_age_days > 0:
                cutoff = time.time() - (max_age_days * 86400)
                query = "DELETE FROM warnings WHERE timestamp < ?"
                p = [cutoff]
                if chat_id is not None:
                    query += " AND chat_id = ?"
                    p.append(str(chat_id))
                count = await self._execute(query, tuple(p))
                deleted += count or 0

            return deleted

        targets = [str(chat_id)] if chat_id is not None else list(self.warnings_cache.keys())
        for cid in targets:
            bucket = self.warnings_cache.get(cid)
            if not bucket:
                continue
            for aid in list(bucket.keys()):
                lst = bucket[aid]
                if keep_last is not None and keep_last > 0:
                    ordered = sorted(lst, key=lambda x: float(x.get("timestamp") or 0), reverse=True)
                    if len(ordered) > keep_last:
                        deleted += len(ordered) - keep_last
                        lst = ordered[:keep_last]
                if max_age_days is not None and max_age_days > 0:
                    cutoff = time.time() - (max_age_days * 86400)
                    before = len(lst)
                    lst = [w for w in lst if float(w.get("timestamp") or 0) >= cutoff]
                    deleted += before - len(lst)
                if lst:
                    bucket[aid] = lst
                else:
                    bucket.pop(aid, None)
            if not bucket:
                self.warnings_cache.pop(cid, None)

        return deleted

    async def get_top_warned(self, chat_id: str, limit: int = 10):
        """Return users with the most warnings in a chat."""
        if _missing(chat_id):
            return self._format_list([])
        chat_id = str(chat_id)

        if self.persistent:
            rows, cols = await self._fetchall(
                "SELECT author_id, COUNT(*) AS count FROM warnings "
                "WHERE chat_id = ? AND author_id IS NOT NULL "
                "GROUP BY author_id ORDER BY count DESC LIMIT ?",
                (chat_id, int(limit)),
            )
            items = [dict(zip(cols, r)) for r in rows]
        else:
            counts = {}
            for lst in self.warnings_cache.get(chat_id, {}).values():
                for w in lst:
                    aid = w.get("author_id")
                    if aid:
                        counts[aid] = counts.get(aid, 0) + 1
            ordered = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:limit]
            items = [{"author_id": aid, "count": cnt} for aid, cnt in ordered]

        return self._format_list(items)

    async def mute_user(self, chat_id: str, author_id: str,
                        until: float = None, muted_by: str = None,
                        reason: str = None) -> bool:
        if _missing(chat_id, author_id):
            return False
        chat_id, author_id = str(chat_id), str(author_id)
        now = time.time()

        if self.persistent:
            rc = await self._execute(
                "INSERT OR REPLACE INTO muted_users "
                "(chat_id, author_id, muted_by, reason, muted_at, until) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (chat_id, author_id, muted_by, reason, now, until),
            )
            return rc is not None

        self.mutes_cache.setdefault(chat_id, {})[author_id] = {
            "chat_id": chat_id, "author_id": author_id,
            "muted_by": muted_by, "reason": reason,
            "muted_at": now, "until": until,
        }
        return True

    async def unmute_user(self, chat_id: str, author_id: str) -> int:
        if _missing(chat_id, author_id):
            return 0
        chat_id, author_id = str(chat_id), str(author_id)

        if self.persistent:
            count = await self._execute(
                "DELETE FROM muted_users WHERE chat_id = ? AND author_id = ?",
                (chat_id, author_id),
            )
            return count or 0

        bucket = self.mutes_cache.get(chat_id, {})
        if author_id in bucket:
            bucket.pop(author_id, None)
            if not bucket:
                self.mutes_cache.pop(chat_id, None)
            return 1
        return 0

    async def get_muted_users(self, chat_id: str, limit: int = None,
                              include_expired: bool = False):
        if _missing(chat_id):
            return self._format_list([])
        chat_id = str(chat_id)
        now = time.time()

        if self.persistent:
            sql = "SELECT * FROM muted_users WHERE chat_id = ?"
            params = [chat_id]
            if not include_expired:
                sql += " AND (until IS NULL OR until > ?)"
                params.append(now)
            sql += " ORDER BY muted_at DESC"
            if limit is not None:
                sql += " LIMIT ?"
                params.append(int(limit))
            rows, cols = await self._fetchall(sql, tuple(params))
            return self._format_list([dict(zip(cols, r)) for r in rows])

        items = [
            m for m in self.mutes_cache.get(chat_id, {}).values()
            if include_expired or m.get("until") is None or float(m["until"]) > now
        ]
        items.sort(key=lambda x: float(x.get("muted_at") or 0), reverse=True)
        if limit is not None:
            items = items[:int(limit)]
        return self._format_list(items)

    async def is_muted(self, chat_id: str, author_id: str) -> bool:
        if _missing(chat_id, author_id):
            return False
        chat_id, author_id = str(chat_id), str(author_id)
        now = time.time()

        if self.persistent:
            row = await self._fetchone(
                "SELECT until FROM muted_users WHERE chat_id = ? AND author_id = ?",
                (chat_id, author_id),
            )
            if not row:
                return False
            until = row[0]
            return until is None or float(until) > now

        info = self.mutes_cache.get(chat_id, {}).get(author_id)
        if not info:
            return False
        until = info.get("until")
        return until is None or float(until) > now

    async def count_muted(self, chat_id: str = None) -> int:
        now = time.time()
        if self.persistent:
            query = "SELECT COUNT(*) FROM muted_users WHERE (until IS NULL OR until > ?)"
            params = [now]
            if chat_id is not None:
                query += " AND chat_id = ?"
                params.append(str(chat_id))
            row = await self._fetchone(query, tuple(params))
            return row[0] if row else 0

        targets = [str(chat_id)] if chat_id is not None else list(self.mutes_cache.keys())
        count = 0
        for cid in targets:
            for info in self.mutes_cache.get(cid, {}).values():
                until = info.get("until")
                if until is None or float(until) > now:
                    count += 1
        return count

    async def clean_mutes(self, chat_id: str = None, expired_only: bool = True) -> int:
        deleted = 0
        now = time.time()

        if self.persistent:
            if expired_only:
                query = "DELETE FROM muted_users WHERE until IS NOT NULL AND until <= ?"
                params = [now]
            else:
                query = "DELETE FROM muted_users WHERE 1=1"
                params = []
            if chat_id is not None:
                query += " AND chat_id = ?"
                params.append(str(chat_id))
            count = await self._execute(query, tuple(params))
            return count or 0

        targets = [str(chat_id)] if chat_id is not None else list(self.mutes_cache.keys())
        for cid in targets:
            bucket = self.mutes_cache.get(cid)
            if not bucket:
                continue
            for aid in list(bucket.keys()):
                until = bucket[aid].get("until")
                if not expired_only or (until is not None and float(until) <= now):
                    bucket.pop(aid, None)
                    deleted += 1
            if not bucket:
                self.mutes_cache.pop(cid, None)
        return deleted

    async def vacuum(self) -> bool:
        """Compact the SQLite file (no-op in RAM mode)."""
        if not self.persistent or self._closed:
            return False
        if not await self._ensure():
            return False
        async with self._lock:
            try:
                await self.conn.execute("VACUUM")
                await self.conn.commit()
                return True
            except aiosqlite.Error as e:
                self._log(f"MessageSaver vacuum error: {e}")
                return False

    async def close(self):
        if self._closed:
            return
        self._closed = True
        if self.conn is not None:
            async with self._lock:
                try:
                    await self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                    await self.conn.close()
                except aiosqlite.Error as e:
                    self._log(f"MessageSaver close error: {e}")
                finally:
                    self.conn = None

    async def __aenter__(self):
        await self.init()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()
        return False

wrap_methods(MessageSaver)