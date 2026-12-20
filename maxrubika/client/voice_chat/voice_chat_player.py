from __future__ import annotations

import maxrubika
import asyncio
import contextlib
import functools
import json
import logging
import math
import os
import pathlib
import tempfile
import time
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Sequence, Union

from ..exceptions import InvalidAccess, InvalidInput, ServerError
from ...data import Data

try:
    from aiortc import RTCPeerConnection, RTCSessionDescription
    from aiortc.mediastreams import MediaStreamError
    import aiortc
except ImportError:
    aiortc = None
    RTCPeerConnection = None
    RTCSessionDescription = None

    class MediaStreamError(Exception):
        pass

try:
    from pyee.asyncio import AsyncIOEventEmitter
except ImportError:
    AsyncIOEventEmitter = object

try:
    import av
except ImportError:
    av = None

from .queue_manager import QueueManager
from .player_stream_track import PlayerStreamTrack
from .media import MediaPlayer
from .enums import PlayConflictPolicy, PlayerEvents, PlayerState, RepeatMode

logger = logging.getLogger("PlayVoiceChat")

OPUS_BIT_RATE: Optional[int] = 32000

def _patch_opus_encoder() -> None:
    if OPUS_BIT_RATE is None or aiortc is None:
        return
    try:
        from aiortc.codecs import opus as aiortc_opus
    except Exception:
        return
    cls = aiortc_opus.OpusEncoder
    if getattr(cls, "_maxrubika_patched", False):
        return
    original_init = cls.__init__

    def patched_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        try:
            self.codec.bit_rate = OPUS_BIT_RATE
            self.codec.options = {"application": "audio"}
        except Exception:
            logger.debug("Could not apply Opus encoder settings", exc_info=True)

    cls.__init__ = patched_init
    cls._maxrubika_patched = True

_patch_opus_encoder()

def _same_media(first: Union[str, pathlib.Path], second: Union[str, pathlib.Path]) -> bool:
    return os.path.abspath(str(first)) == os.path.abspath(str(second))

@dataclass
class VoiceChatInfo:
    chat_guid: str
    voice_chat_id: str
    connection_state: str
    ice_state: str
    state: PlayerState
    volume: float
    speed: float
    position: Optional[float]
    duration: Optional[float]
    queue_length: int

class PlayVoiceChat(AsyncIOEventEmitter):
    def __init__(
        self,
        client: "maxrubika.Client",
        chat_guid: str = None,
        voice_chat_id: str = None,
        repeat_mode: Optional[RepeatMode] = None,
        shuffle: Optional[bool] = None,
        play_list: Optional[Union[pathlib.Path, str, Sequence[Union[pathlib.Path, str]]]] = None,
        conflict_policy: PlayConflictPolicy = PlayConflictPolicy.STOP_AND_PLAY,
        leave_on_finish: bool = True,
    ):
        if aiortc is None:
            message = "The 'aiortc' library is not installed. Install it with: pip install aiortc"
            raise InvalidAccess(message)

        if AsyncIOEventEmitter is object:
            message = "The 'pyee' library is not installed. Install it with: pip install pyee"
            raise InvalidAccess(message)

        if av is None:
            message = "The 'av' library is not installed. Install it with: pip install av"
            raise InvalidAccess(message)

        super().__init__()
        self.chat_guid = chat_guid
        self.voice_chat_id = voice_chat_id
        self.client = client

        self.pc: Optional[RTCPeerConnection] = None
        self.track: Optional[PlayerStreamTrack] = None
        self.queue = QueueManager()
        self.queue.repeat_mode = repeat_mode or self.queue.repeat_mode
        self.conflict_policy = conflict_policy
        self.leave_on_finish = leave_on_finish

        self.active_connection: Optional[str] = None
        self._state: PlayerState = PlayerState.IDLE

        self.async_lock = asyncio.Lock()

        self._current_media: Optional[pathlib.Path] = None
        self.player: Optional[MediaPlayer] = None
        self._paused_at: Optional[float] = None
        self._closed = False
        self._volume = 1.0
        self._speed = 1.0

        self._speaking_task: Optional[asyncio.Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._background: set = set()
        self._on_closed: Optional[Callable[[], None]] = None

        if shuffle is not None:
            self.queue.set_shuffle(shuffle)

        if play_list is not None:
            self.queue.add(play_list)

    def _spawn_stop(self) -> None:
        task = asyncio.create_task(self.stop())
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _heartbeat(self) -> None:
        chat_guid, voice_chat_id = self.chat_guid, self.voice_chat_id
        while True:
            try:
                await self.client.get_voice_chat_updates(chat_guid, voice_chat_id)
                logger.debug("[Heartbeat] Update for %s / %s", chat_guid, voice_chat_id)
                await asyncio.sleep(10)
            except (InvalidAccess, InvalidInput):
                logger.warning("[Heartbeat] Stopped because of an authentication/input error.")
                break
            except asyncio.CancelledError:
                logger.info("[Heartbeat] Canceled.")
                break
            except Exception:
                logger.exception("[Heartbeat] Unexpected error.")
                await asyncio.sleep(5)

    async def _speaking(self) -> None:
        chat_guid, voice_chat_id = self.chat_guid, self.voice_chat_id
        while True:
            try:
                await self.client.send_voice_chat_activity(
                    chat_guid, voice_chat_id=voice_chat_id
                )
                logger.debug("[Speaking] Activity sent for %s", chat_guid)
                await asyncio.sleep(2)
            except (InvalidAccess, InvalidInput):
                logger.warning("[Speaking] Stopped because of an authentication/input error.")
                self._spawn_stop()
                break
            except asyncio.CancelledError:
                logger.info("[Speaking] Canceled.")
                break
            except Exception:
                logger.exception("[Speaking] Unexpected error.")
                await asyncio.sleep(2)

    async def _stop_tasks(self) -> None:
        tasks = (self._speaking_task, self._heartbeat_task)
        self._speaking_task = None
        self._heartbeat_task = None
        current = asyncio.current_task()
        others = [task for task in tasks if task is not None and task is not current]
        for task in others:
            if not task.done():
                task.cancel()
        if others:
            await asyncio.gather(*others, return_exceptions=True)

    @property
    def is_busy(self) -> bool:
        return self._state in (PlayerState.PLAYING, PlayerState.LOADING)

    @property
    def queue_length(self) -> int:
        return len(self.queue)

    async def __aenter__(self) -> "PlayVoiceChat":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.stop()

    def _enqueue(self, media: pathlib.Path) -> None:
        if not any(_same_media(item, media) for item in self.queue.items):
            self.queue.add(media)

    async def _ensure_voice_chat(self, chat_guid: str) -> None:
        chat_info = await self.client.get_chat_info(chat_guid)
        if isinstance(chat_info, dict):
            chat_info = Data(chat_info)
        voice_chat_id = chat_info.find_keys("group_voice_chat_id")

        if not voice_chat_id:
            chat_info = await self.client.start_voice_chat(chat_guid)
            if isinstance(chat_info, dict):
                chat_info = Data(chat_info)
            voice_chat_id = chat_info.find_keys("group_voice_chat_id")

        if not voice_chat_id:
            raise ServerError("Could not obtain voice_chat_id for this chat.")
        self.voice_chat_id = voice_chat_id
        self.active_connection = chat_guid

    async def play(
        self,
        media: Union[str, pathlib.Path],
        chat: str = None,
        *,
        force: Optional[PlayConflictPolicy] = None,
    ):
        media = pathlib.Path(media).expanduser()
        if not media.is_file():
            raise FileNotFoundError(media)
        policy = force or self.conflict_policy
        chat = chat or self.chat_guid
        if not chat:
            raise InvalidInput("chat or chat_guid is required")

        chat_guid = await self.client.get_guid(chat)
        if not isinstance(chat_guid, str) or not chat_guid.startswith(("g0", "c0")):

            message = f"'{chat}' does not point to a valid chat. Expected a chat GUID, chat link, or username."
            raise InvalidInput(message)

        async with self.async_lock:
            if self._state in (PlayerState.PLAYING, PlayerState.LOADING, PlayerState.PAUSED):
                if policy == PlayConflictPolicy.IGNORE:
                    return False
                if policy == PlayConflictPolicy.QUEUE:
                    if chat_guid != self.chat_guid:
                        raise InvalidInput("Cannot queue media for a different chat while playing.")
                    self._enqueue(media)
                    return True

            if self.active_connection and self.active_connection != chat_guid:
                await self._teardown(PlayerState.STOPPED)

            self.chat_guid = chat_guid
            self._enqueue(media)
            self.queue.select(media)
            return await self._start_locked(media)

    async def _start_locked(self, media: pathlib.Path) -> bool:
        if not self.chat_guid:
            raise InvalidInput("No chat is set for playback.")
        if not self.voice_chat_id or self.active_connection != self.chat_guid:
            await self._ensure_voice_chat(self.chat_guid)
        return await self._load_and_replace(pathlib.Path(media))

    async def _load_and_replace(self, media: pathlib.Path) -> bool:
        previous_state = self._state
        self._state = PlayerState.LOADING
        new_player = None
        new_track = None
        new_pc = None
        try:
            new_player = MediaPlayer(str(media), decode=True)
            new_track = new_player.audio
            if new_track is None:
                raise InvalidInput(f"No audio stream found in {media}")
            new_track.volume = self._volume
            new_track.speed = self._speed

            sender = None
            if self.pc is not None:
                sender = next(
                    (item for item in self.pc.getSenders()
                     if item.track is not None and item.track.kind == "audio"),
                    None
                )

            if sender is not None:
                old_track = self.track
                sender.replaceTrack(new_track)
                if old_track is not None:
                    old_track.supersede()
            else:
                await self._stop_tasks()
                new_pc = RTCPeerConnection()
                new_pc.addTrack(new_track)
                offer = await new_pc.createOffer()
                await new_pc.setLocalDescription(offer)
                connect = await self.client.join_voice_chat(
                    chat=self.chat_guid,
                    voice_chat_id=self.voice_chat_id,
                    sdp_offer_data=new_pc.localDescription.sdp,
                )
                if isinstance(connect, dict):
                    connect = Data(connect)
                sdp_answer = getattr(connect, "sdp_answer_data", None)
                if not sdp_answer:
                    raise ServerError("Voice chat server did not return an SDP answer.")
                await self.client.set_voice_chat_state(
                    chat=self.chat_guid, voice_chat_id=self.voice_chat_id
                )
                await new_pc.setRemoteDescription(
                    RTCSessionDescription(sdp_answer, "answer")
                )
                old_pc = self.pc
                self.pc = new_pc
                new_pc = None
                if old_pc is not None:
                    with contextlib.suppress(Exception):
                        await old_pc.close()
                self._heartbeat_task = asyncio.create_task(self._heartbeat())
                self._speaking_task = asyncio.create_task(self._speaking())

            self.track = new_track
            self.player = new_player
            self._current_media = media
            self._paused_at = None
            self._closed = False
            new_track.on_finished = functools.partial(self._schedule_auto_advance, new_track)
            self._state = PlayerState.PLAYING
            self.emit(PlayerEvents.on_start, media)
            return True
        except Exception as exc:
            if new_track is not None:
                with contextlib.suppress(Exception):
                    new_track.stop()
            elif new_player is not None:
                with contextlib.suppress(Exception):
                    new_player.close()
            if new_pc is not None:
                with contextlib.suppress(Exception):
                    await new_pc.close()
            still_playing = (
                self.track is not None
                and self.pc is not None
                and previous_state in (PlayerState.PLAYING, PlayerState.PAUSED)
            )
            self._state = previous_state if still_playing else PlayerState.ERROR
            logger.exception("[Play] Failed to load media %s", media)
            self.emit(PlayerEvents.on_error, exc)
            return False

    async def pause(self) -> None:
        async with self.async_lock:
            if self._state != PlayerState.PLAYING or self.track is None:
                return
            self.track.pause()
            self._paused_at = time.monotonic()
            self._state = PlayerState.PAUSED
            self.emit(PlayerEvents.on_pause, self._current_media)

    async def resume(self) -> None:
        async with self.async_lock:
            if self._state != PlayerState.PAUSED or self.track is None:
                return
            pause_duration = (
                time.monotonic() - self._paused_at if self._paused_at else 0.0
            )
            self.track.resume()
            self._state = PlayerState.PLAYING
            self.emit(PlayerEvents.on_resume, pause_duration)

    async def stop(self) -> None:
        async with self.async_lock:
            await self._teardown(PlayerState.STOPPED)
        self.emit(PlayerEvents.on_stop, self._current_media)

    async def _teardown(self, final_state: PlayerState) -> None:
        await self._stop_tasks()

        track, self.track = self.track, None
        if track is not None:
            with contextlib.suppress(Exception):
                track.stop()
        elif self.player is not None:
            with contextlib.suppress(Exception):
                self.player.close()
        pc, self.pc = self.pc, None
        if pc is not None:
            with contextlib.suppress(Exception):
                await pc.close()
        self.player = None
        self.voice_chat_id = None
        self.active_connection = None
        self._closed = True
        self._state = final_state
        if self._on_closed is not None:
            callback, self._on_closed = self._on_closed, None
            with contextlib.suppress(Exception):
                callback()

    async def seek(self, position: float) -> bool:
        async with self.async_lock:
            return await self._seek_locked(position)

    async def seek_relative(self, seconds: float) -> bool:
        async with self.async_lock:
            current = self.get_position()
            if current is None:
                raise RuntimeError("Current position is not known yet.")
            return await self._seek_locked(current + float(seconds))

    async def forward(self, seconds: float = 10.0) -> bool:
        return await self.seek_relative(abs(float(seconds)))

    async def rewind(self, seconds: float = 10.0) -> bool:
        return await self.seek_relative(-abs(float(seconds)))

    async def _seek_locked(self, position: float) -> bool:
        if (
            self._state not in (PlayerState.PLAYING, PlayerState.PAUSED)
            or self.track is None
            or self.pc is None
            or self._current_media is None
        ):
            raise RuntimeError("Nothing is playing.")
        position = float(position)
        if not math.isfinite(position):
            raise InvalidInput("Seek position must be a finite number.")

        target = max(0.0, position)
        duration = self.get_duration()
        if duration is not None:
            target = min(target, max(duration - 0.5, 0.0))

        media = self._current_media
        was_paused = self._state == PlayerState.PAUSED
        new_player = None
        new_track = None
        try:
            new_player = MediaPlayer(str(media), decode=True, start_time=target)
            new_track = new_player.audio
            if new_track is None:
                raise InvalidInput(f"No audio stream found in {media}")
            new_track.volume = self._volume
            new_track.speed = self._speed
            if was_paused:
                new_track.pause()
            sender = next(
                (item for item in self.pc.getSenders()
                 if item.track is not None and item.track.kind == "audio"),
                None,
            )
            if sender is None:
                raise RuntimeError("No active audio sender.")
        except Exception as exc:
            if new_track is not None:
                with contextlib.suppress(Exception):
                    new_track.stop()
            elif new_player is not None:
                with contextlib.suppress(Exception):
                    new_player.close()
            logger.exception("[Seek] Failed to seek %s to %.2fs", media, target)
            self.emit(PlayerEvents.on_error, exc)
            return False

        old_track = self.track
        sender.replaceTrack(new_track)
        self.track = new_track
        self.player = new_player
        new_track.on_finished = functools.partial(self._schedule_auto_advance, new_track)
        old_track.supersede()
        self.emit(PlayerEvents.on_seek, target)
        return True

    def save_playlist(self, path: Union[str, pathlib.Path]) -> pathlib.Path:
        items = self.queue.items
        if not items:
            raise InvalidInput("The queue is empty, nothing to save.")
        target = pathlib.Path(path).expanduser()
        if not target.suffix:
            target = target.with_suffix(".json")
        data = {
            "version": 1,
            "chat_guid": self.chat_guid,
            "repeat_mode": RepeatMode(self.queue.repeat_mode).value,
            "shuffle": self.queue.shuffle,
            "items": [os.path.abspath(item) for item in items],
        }
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
            os.replace(tmp_name, target)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp_name)
            raise
        return target

    @staticmethod
    def read_playlist(
        path: Union[str, pathlib.Path]
    ) -> tuple[list[pathlib.Path], list[str], Optional[RepeatMode], bool, Optional[str]]:
        source = pathlib.Path(path).expanduser()
        if not source.suffix and not source.exists():
            source = source.with_suffix(".json")
        if not source.is_file():
            raise FileNotFoundError(source)
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise InvalidInput(f"Invalid playlist file: {exc}") from exc
        raw_items = data.get("items") if isinstance(data, dict) else None
        if not isinstance(raw_items, list):
            raise InvalidInput("Invalid playlist file: missing 'items' list.")

        loaded: list[pathlib.Path] = []
        missing: list[str] = []
        for entry in raw_items:
            if not isinstance(entry, str) or not entry:
                continue
            candidate = pathlib.Path(entry).expanduser()
            if candidate.is_file():
                loaded.append(candidate)
            else:
                missing.append(entry)
        if not loaded:
            raise InvalidInput("The playlist has no playable files.")
        try:
            repeat_mode: Optional[RepeatMode] = RepeatMode(data.get("repeat_mode"))
        except ValueError:
            repeat_mode = None
        chat_guid = data.get("chat_guid")
        return loaded, missing, repeat_mode, bool(data.get("shuffle", False)), chat_guid

    def load_playlist(
        self, path: Union[str, pathlib.Path], *, append: bool = False
    ) -> tuple[list[pathlib.Path], list[str]]:
        loaded, missing, repeat_mode, shuffle, _chat_guid = self.read_playlist(path)
        if append:
            self.queue.add(loaded)
            return loaded, missing

        self.queue.set_shuffle(False)
        self.queue.clear()
        self.queue.add(loaded)
        if self._current_media is not None:
            self.queue.select(self._current_media)
        if repeat_mode is not None:
            self.queue.repeat_mode = repeat_mode
        self.queue.set_shuffle(shuffle)
        return loaded, missing

    async def set_volume(self, volume: float) -> None:
        ratio = float(volume) / 100.0
        if not math.isfinite(ratio) or not 0.0 <= ratio <= 3.0:
            raise InvalidInput("Volume must be between 0 and 300 percent.")
        self._volume = ratio
        if self.track is not None:
            self.track.volume = ratio

    def get_volume(self) -> float:
        ratio = self.track.volume if self.track is not None else self._volume
        return ratio * 100.0

    async def fade_in(self, duration: float = 2.0, target_volume: Optional[float] = None):
        if self.track is None:
            raise RuntimeError("Nothing is playing.")
        if duration <= 0:
            raise InvalidInput("duration must be > 0")
        target = target_volume if target_volume is not None else self._volume * 100.0
        start = self.get_volume()
        steps = max(1, int(duration * 20))
        for i in range(steps + 1):
            await self.set_volume(start + (target - start) * (i / steps))
            await asyncio.sleep(duration / steps)

    async def fade_out(self, duration: float = 2.0, restore: bool = True):
        if self.track is None:
            raise RuntimeError("Nothing is playing.")
        if duration <= 0:
            raise InvalidInput("duration must be > 0")
        original = self._volume * 100.0
        start = self.get_volume()
        steps = max(1, int(duration * 20))
        for i in range(steps + 1):
            await self.set_volume(start * (1 - i / steps))
            await asyncio.sleep(duration / steps)
        if restore:
            await self.set_volume(original)

    async def set_speed(self, speed: float) -> None:
        speed = float(speed)
        if not math.isfinite(speed) or not 0.5 <= speed <= 3.0:
            raise InvalidInput("Speed must be between 0.5 and 3.0")
        self._speed = speed
        if self.track is not None:
            self.track.speed = speed

    def get_speed(self) -> float:
        return self.track.speed if self.track is not None else self._speed

    def is_playing(self) -> bool:
        return self._state == PlayerState.PLAYING

    def get_duration(self) -> Optional[float]:
        return self.player.duration if self.player is not None else None

    def get_position(self) -> Optional[float]:
        return self.track.current_time if self.track is not None else None

    def get_remaining_time(self) -> Optional[float]:
        return self.track.time_left if self.track is not None else None

    def get_metadata(self):
        return self.player.metadata if self.player is not None else {}

    def add_to_queue(self, media: Union[str, pathlib.Path]) -> None:
        self.queue.add(pathlib.Path(media))

    def clear_queue(self) -> None:
        self.queue.clear()

    def remove_from_queue(self, index: int) -> Optional[pathlib.Path]:
        return self.queue.remove(index)

    def set_repeat_mode(self, mode: RepeatMode) -> None:
        self.queue.repeat_mode = mode

    def set_shuffle(self, enabled: bool) -> None:
        self.queue.set_shuffle(enabled)

    async def _advance_locked(self, step: Callable[[], Optional[pathlib.Path]]) -> bool:
        for _ in range(max(len(self.queue), 1)):
            candidate = step()
            if candidate is None:
                return False
            if await self._start_locked(candidate):
                return True
        return False

    def _finish(self) -> None:
        self._state = PlayerState.FINISHED
        self.emit(PlayerEvents.on_finish)
        if not self.leave_on_finish:
            return
        task = asyncio.create_task(self._leave_if_finished())
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _leave_if_finished(self) -> None:
        async with self.async_lock:
            if self._state == PlayerState.FINISHED:
                await self._teardown(PlayerState.FINISHED)

    async def next(self) -> bool:
        async with self.async_lock:
            advanced = await self._advance_locked(self.queue.advance)
        if not advanced:
            self._finish()
        return advanced

    async def previous(self) -> bool:
        async with self.async_lock:
            return await self._advance_locked(self.queue.previous)

    async def _schedule_auto_advance(self, source: Optional[PlayerStreamTrack] = None) -> None:
        if self._closed:
            raise MediaStreamError

        async with self.async_lock:
            if source is not None and source is not self.track:
                return
            advanced = await self._advance_locked(self.queue.advance)
        if advanced:
            return
        self._finish()
        raise MediaStreamError

    async def get_stats(self):
        if self.pc is None:
            raise RuntimeError("No active peer connection.")
        return await self.pc.getStats()

    def get_info(self) -> VoiceChatInfo:
        return VoiceChatInfo(
            self.chat_guid,
            self.voice_chat_id,
            self.pc.connectionState if self.pc else "closed",
            self.pc.iceConnectionState if self.pc else "closed",
            self._state,
            self.get_volume(),
            self.get_speed(),
            self.get_position(),
            self.get_duration(),
            self.queue_length
        )

class VoiceChatPlayer:
    async def voice_chat_player(
        self: "maxrubika.Messenger",
        chat_guid: str,
        media: Union[str, pathlib.Path],
        *,
        conflict_policy: PlayConflictPolicy = PlayConflictPolicy.STOP_AND_PLAY,
        singleton: bool = True,
    ) -> Optional[PlayVoiceChat]:
        resolved = await self.get_guid(chat_guid)
        if not isinstance(resolved, str) or not resolved.startswith(("g0", "c0")):
            raise InvalidInput(f"Invalid chat: {chat_guid!r}")

        registry: Dict[str, PlayVoiceChat] = self.__dict__.setdefault("_voice_chat_players", {})

        existing = registry.get(resolved) if singleton else None
        if existing is not None and not existing._closed:
            await existing.play(media, force=conflict_policy)
            return existing

        player = PlayVoiceChat(
            client=self,
            chat_guid=resolved,
            conflict_policy=conflict_policy,
        )
        await player.play(media)
        if player._state == PlayerState.ERROR:
            return None

        if singleton:
            registry[resolved] = player

            def unregister() -> None:
                if registry.get(resolved) is player:
                    registry.pop(resolved, None)

            player._on_closed = unregister
        return player