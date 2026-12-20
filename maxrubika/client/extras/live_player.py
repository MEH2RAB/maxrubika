import asyncio
import inspect
import logging
import math
import re
import shutil
import signal
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal, Optional, Sequence, Union, TYPE_CHECKING

if TYPE_CHECKING:
    import maxrubika

from ...data import Data
from ..exceptions import InvalidAccess, InvalidInput

logger = logging.getLogger("LivePlayer")

MIN_RUN_SECONDS = 1.0
RECONNECT_DELAY = 0.0

VideoInput = Union[str, Path, Sequence[Union[str, Path]]]

def _normalize_videos(video: VideoInput) -> List[str]:
    if isinstance(video, (str, Path)):
        items = [video]
    else:
        try:
            items = list(video)
        except TypeError as exc:
            raise InvalidInput("video must be a path/URL or a sequence of paths/URLs.") from exc

    if not items:
        raise InvalidInput("No video provided.")

    result = []
    for item in items:
        if not isinstance(item, (str, Path)):
            raise InvalidInput("Every video must be a string path/URL or pathlib.Path.")
        text = str(item).strip()
        if not text:
            raise InvalidInput("Video path/URL cannot be empty.")
        if "://" not in text and not Path(text).is_file():
            raise FileNotFoundError(f"Video file not found: {text}")
        result.append(text)
    return result


def _check_start_at(value: float, name: str = "start_at"):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidInput(f"{name} must be a number.")
    if not math.isfinite(value) or value < 0:
        raise InvalidInput(f"{name} must be a finite number >= 0")

async def _call(callback, *args):
    if callback is None:
        return
    try:
        result = callback(*args)
        if inspect.isawaitable(result):
            await result
    except Exception as e:
        logger.warning(f"Callback failed: {e}")

class LiveConnection:
    def __init__(
        self,
        ffmpeg: str,
        rtmp_url: str,
        stream_key: str,
        live_id: str,
        access_token: str,
        chat_guid: str,
        videos: List[str],
        width: int,
        height: int,
        bitrate: int,
        fps: int,
        loop: bool,
        silent_audio: bool,
        on_stop: Optional[Callable[[], Any]] = None,
        on_end: Optional[Callable[["LiveConnection"], Any]] = None,
        as_dict: bool = False,
    ):
        self.live_id = live_id
        self.access_token = access_token
        self.stream_url = rtmp_url
        self.chat_guid = chat_guid
        self.as_dict = as_dict
        self.proc = None
        self.end_reason: Optional[str] = None

        self._ffmpeg = ffmpeg
        self._stream_key = stream_key
        self._videos = list(videos)
        self._index = 0
        self._width = width
        self._height = height
        self._bitrate = bitrate
        self._fps = fps
        self._loop = loop
        self._silent_audio = silent_audio
        self._on_stop = on_stop
        self._on_end = on_end

        self._tail = deque(maxlen=20)
        self._lock = asyncio.Lock()
        self._done = asyncio.Event()
        self._gen = 0
        self._spawned_at = 0.0
        self._current_start_at = 0.0
        self._started_at: Optional[float] = None
        self._ended_at: Optional[float] = None
        self._paused_at: Optional[float] = None
        self._paused_total = 0.0
        self._proc_paused_total = 0.0
        self._durations: Dict[str, Optional[float]] = {}
        self._end_callback_called = False
        self._stderr_task: Optional[asyncio.Task] = None
        self._supervisor: Optional[asyncio.Task] = None
        self._stopped = False
        self._proc_looping = False

    @property
    def is_running(self) -> bool:
        return self.proc is not None and self.proc.returncode is None

    @property
    def is_paused(self) -> bool:
        return self._paused_at is not None and self.is_running

    @property
    def uptime(self) -> float:
        if self._started_at is None:
            return 0.0
        now = self._ended_at if self._ended_at is not None else time.monotonic()
        paused = self._paused_total
        if self._paused_at is not None:
            paused += now - self._paused_at
        return max(0.0, now - self._started_at - paused)

    @property
    def position(self) -> float:
        if self._started_at is None:
            return 0.0
        return self._current_position(self._durations.get(self._videos[self._index]))

    @property
    def playlist(self) -> List[str]:
        return list(self._videos)

    @property
    def index(self) -> int:
        return self._index

    @property
    def current_video(self) -> str:
        return self._videos[self._index]

    def get_live_info(self):
        info = {
            "live_id": self.live_id,
            "access_token": self.access_token,
            "stream_url": self.stream_url,
            "chat_guid": self.chat_guid,
            "is_running": self.is_running,
            "is_paused": self.is_paused,
            "uptime": self.uptime,
            "position": self.position,
            "current_video": self.current_video,
            "index": self._index,
            "playlist_size": len(self._videos),
            "end_reason": self.end_reason,
        }
        if self.as_dict:
            return Data.clean(info)
        return info

    async def wait(self) -> Optional[str]:
        await self._done.wait()
        return self.end_reason

    async def pause(self):
        if not hasattr(signal, "SIGSTOP"):
            raise NotImplementedError("pause() is not supported on this platform.")
        async with self._lock:
            self._require_running()
            if self._paused_at is not None:
                return
            self.proc.send_signal(signal.SIGSTOP)
            self._paused_at = time.monotonic()
        logger.info(f"Stream paused: {self.live_id}")

    async def resume(self):
        if not hasattr(signal, "SIGCONT"):
            raise NotImplementedError("resume() is not supported on this platform.")
        async with self._lock:
            self._require_running()
            if self._paused_at is None:
                return
            self.proc.send_signal(signal.SIGCONT)
            self._end_pause()
        logger.info(f"Stream resumed: {self.live_id}")

    async def skip(self) -> bool:
        async with self._lock:
            self._require_active()
            return await self._skip_locked()

    async def seek(self, seconds: float):
        _check_start_at(seconds, "seconds")
        async with self._lock:
            self._require_active()
            await self._restart(seconds)

    async def forward(self, seconds: float = 10.0):
        _check_start_at(seconds, "seconds")
        async with self._lock:
            self._require_active()
            duration = await self._get_duration(self._videos[self._index])
            target = self._current_position(duration) + seconds
            if duration is not None and target >= duration:
                if self._loop and len(self._videos) == 1:
                    target %= duration
                elif await self._skip_locked():
                    return
                else:
                    target = max(0.0, duration - 1.0)
            await self._restart(target)

    async def rewind(self, seconds: float = 10.0):
        _check_start_at(seconds, "seconds")
        async with self._lock:
            self._require_active()
            duration = await self._get_duration(self._videos[self._index])
            target = max(0.0, self._current_position(duration) - seconds)
            await self._restart(target)

    async def change_video(self, video: VideoInput, start_at: float = 0.0):
        videos = _normalize_videos(video)
        _check_start_at(start_at)
        async with self._lock:
            self._require_active()
            self._videos = videos
            self._index = 0
            await self._restart(start_at)

    def add_video(self, video: VideoInput) -> int:
        self._require_active()
        self._videos.extend(_normalize_videos(video))
        return len(self._videos)

    async def stop(self):
        try:
            async with self._lock:
                await self._shutdown("stopped")
        finally:
            task = self._supervisor
            if task is not None and task is not asyncio.current_task() and not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        await self._fire_end()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.stop()

    def _require_active(self):
        if self._stopped:
            raise RuntimeError("Stream is stopped.")

    def _require_running(self):
        self._require_active()
        if not self.is_running:
            raise RuntimeError("Stream is not running.")

    def _end_pause(self):
        if self._paused_at is not None:
            duration = max(0.0, time.monotonic() - self._paused_at)
            self._paused_total += duration
            self._proc_paused_total += duration
            self._paused_at = None

    def _current_position(self, duration: Optional[float] = None) -> float:
        now = self._ended_at if self._ended_at is not None else time.monotonic()
        elapsed = now - self._spawned_at - self._proc_paused_total
        if self._paused_at is not None:
            elapsed -= now - self._paused_at
        position = max(0.0, self._current_start_at + elapsed)
        if self._proc_looping and duration:
            position %= duration
        return position

    async def _get_duration(self, video: str) -> Optional[float]:
        if video in self._durations:
            return self._durations[video]
        duration = None
        try:
            proc = await asyncio.create_subprocess_exec(
                self._ffmpeg, "-hide_banner", "-i", video,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, err = await asyncio.wait_for(proc.communicate(), timeout=10)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                err = b""
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err.decode(errors="ignore"))
            if m:
                value = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                if value > 0:
                    duration = value
        except Exception as e:
            logger.warning(f"Could not read duration of {video}: {e}")
        self._durations[video] = duration
        return duration

    def _build_cmd(self, video: str, start_at: float, use_loop: bool) -> list:
        full = f"{self.stream_url.rstrip('/')}/{self._stream_key}"
        rate = f"{self._bitrate}k"
        bufsize = f"{self._bitrate * 2}k"
        vf = (
            f"scale={self._width}:{self._height}:force_original_aspect_ratio=decrease,"
            f"pad={self._width}:{self._height}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        )
        cmd = [self._ffmpeg, "-hide_banner", "-loglevel", "warning", "-re"]
        if start_at > 0:
            cmd += ["-ss", str(start_at)]
        if use_loop:
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", video]
        if self._silent_audio:
            cmd += [
                "-re", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-map", "0:v:0", "-map", "1:a:0", "-shortest",
            ]
        cmd += [
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-tune", "zerolatency",
            "-b:v", rate,
            "-maxrate", rate,
            "-bufsize", bufsize,
            "-pix_fmt", "yuv420p",
            "-r", str(self._fps),
            "-g", str(self._fps * 2),
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "44100",
            "-f", "flv",
            full,
        ]
        return cmd

    async def _read_stderr(self, proc):
        async for line in proc.stderr:
            text = line.decode(errors="ignore").strip()
            if text:
                self._tail.append(text)
                logger.warning(f"[FFmpeg] {text}")

    async def _spawn(self, start_at: float):
        use_loop = self._loop and len(self._videos) == 1 and start_at <= 0
        cmd = self._build_cmd(self._videos[self._index], start_at, use_loop)
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            limit=1 << 20,
        )
        self._gen += 1
        self.proc = proc
        self._proc_looping = use_loop
        self._spawned_at = time.monotonic()
        self._current_start_at = start_at
        self._proc_paused_total = 0.0
        if self._started_at is None:
            self._started_at = self._spawned_at
        self._tail.clear()
        self._stderr_task = asyncio.create_task(self._read_stderr(proc))

    async def _kill_proc(self):
        proc = self.proc
        if proc is not None and proc.returncode is None:
            try:
                if self._paused_at is not None:
                    proc.send_signal(signal.SIGCONT)
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), timeout=5)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()
            except ProcessLookupError:
                pass
        self._end_pause()
        await self._drain_stderr(0.5)
        task = self._stderr_task
        self._stderr_task = None
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _restart(self, start_at: float):
        was_paused = self._paused_at is not None
        await self._kill_proc()
        if RECONNECT_DELAY > 0:
            await asyncio.sleep(RECONNECT_DELAY)
        await self._spawn(start_at)
        if was_paused:
            self.proc.send_signal(signal.SIGSTOP)
            self._paused_at = time.monotonic()

    async def _skip_locked(self) -> bool:
        nxt = self._index + 1
        if nxt >= len(self._videos):
            if not self._loop:
                return False
            nxt = 0
        self._index = nxt
        await self._restart(0.0)
        return True

    async def _drain_stderr(self, timeout: float = 2.0):
        task = self._stderr_task
        if task is not None and not task.done():
            await asyncio.wait([task], timeout=timeout)

    def _failure_reason(self, code) -> str:
        text = f"ffmpeg exited with code {code}"
        if self._tail:
            text += ": " + " | ".join(self._tail)
        return text

    async def _start(self, start_at: float):
        async with self._lock:
            await self._spawn(start_at)

    async def _check_startup(self, timeout: float):
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise InvalidInput("startup_check must be a number.")
        if not math.isfinite(timeout) or timeout < 0:
            raise InvalidInput("startup_check must be a finite number >= 0")
        if timeout == 0:
            if self.proc.returncode is None:
                return
        else:
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=timeout)
            except asyncio.TimeoutError:
                return
        await self._drain_stderr()
        raise RuntimeError(self._failure_reason(self.proc.returncode))

    def _begin(self):
        self._supervisor = asyncio.create_task(self._supervise())

    async def _advance(self) -> bool:
        nxt = self._index + 1
        if nxt >= len(self._videos):
            if not self._loop:
                return False
            nxt = 0
        self._index = nxt
        if RECONNECT_DELAY > 0:
            await asyncio.sleep(RECONNECT_DELAY)
        await self._spawn(0.0)
        return True

    async def _shutdown(self, reason: str):
        if self._stopped:
            return
        self._stopped = True
        self.end_reason = reason
        try:
            await self._kill_proc()
            await _call(self._on_stop)
        finally:
            self._ended_at = time.monotonic()
            self._done.set()
        logger.info(f"Stream ended ({reason}): {self.live_id}")

    async def _fire_end(self):
        if self._end_callback_called:
            return
        self._end_callback_called = True
        await _call(self._on_end, self)

    async def _supervise(self):
        try:
            while True:
                proc = self.proc
                gen = self._gen
                code = await proc.wait()
                async with self._lock:
                    if self._stopped:
                        return
                    if gen != self._gen:
                        continue
                    await self._drain_stderr()
                    ran = time.monotonic() - self._spawned_at
                    if code == 0 and (ran >= MIN_RUN_SECONDS or self._current_start_at > 0):
                        if await self._advance():
                            continue
                        reason = "finished"
                    else:
                        reason = self._failure_reason(code)
                    await self._shutdown(reason)
                    break
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.exception("Supervisor error")
            async with self._lock:
                await self._shutdown(f"error: {e}")
        await self._fire_end()

class LivePlayer:
    @staticmethod
    def _get_ffmpeg() -> Optional[str]:
        path = shutil.which("ffmpeg")
        if path:
            return path

        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            return None
        except Exception:
            return None

    @staticmethod
    def _to_data(result):
        if isinstance(result, dict):
            return Data(result)
        return result

    @staticmethod
    def _get_publish_text(result) -> Optional[str]:
        result = LivePlayer._to_data(result)

        def _extract(obj, depth=0):
            if depth > 5 or obj is None:
                return None
            if isinstance(obj, dict):
                if isinstance(obj.get("publish_text"), str):
                    return obj["publish_text"]
                for v in obj.values():
                    r = _extract(v, depth + 1)
                    if r:
                        return r
            else:
                val = getattr(obj, "publish_text", None)
                if isinstance(val, str):
                    return val
                if hasattr(obj, "__dict__"):
                    for v in vars(obj).values():
                        r = _extract(v, depth + 1)
                        if r:
                            return r
            return None

        return _extract(result)

    @staticmethod
    def _parse_publish_text(text: str):
        url_m = re.search(r"Stream url:\s*(\S+)", text)
        key_m = re.search(r"Stream key:\s*(\S+)", text)
        if not url_m or not key_m:
            raise RuntimeError(f"Unexpected publish_text format: {text!r}")

        url = url_m.group(1)
        key = key_m.group(1)
        live_id, access_token = LivePlayer._split_stream_key(key)
        return url, key, live_id, access_token

    @staticmethod
    def _split_stream_key(key: str):
        if not isinstance(key, str) or not key.strip():
            raise InvalidInput("stream_key must be a non-empty string.")
        key = key.strip()
        id_m = re.match(r"[0-9a-fA-F]+", key)
        if not id_m:
            raise InvalidInput(f"Cannot extract live_id from stream key: {key!r}")

        live_id = id_m.group(0)
        access_token = key[len(live_id):].split("?", 1)[0]
        if not access_token:
            raise InvalidInput("stream_key does not contain an access token.")
        return live_id, access_token

    async def _check_live_ready(self: "maxrubika.Messenger", live_id: str, access_token: str):
        result = LivePlayer._to_data(await self.get_live_status(live_id, access_token))
        live_status = LivePlayer._to_data(getattr(result, "live_status", None))

        if getattr(live_status, "status", None) != "Ready":
            raise InvalidAccess("Streaming is not available for this live.")

    async def live_player(
        self: "maxrubika.Messenger",
        chat: str,
        video: VideoInput,
        title: Optional[str] = None,
        thumb: Optional[Union[str, Path, bytes]] = None,
        reply_to_message_id: Optional[Union[str, int]] = None,
        suggestion_comments: Optional[list] = None,
        device_type: Literal["Software", "Mobile"] = "Software",
        width: int = 720,
        height: int = 1280,
        bitrate: int = 1200,
        fps: int = 30,
        loop: bool = True,
        silent_audio: bool = False,
        start_at: float = 0.0,
        startup_check: float = 1.5,
        on_stop: Optional[Callable[[], Any]] = None,
        on_end: Optional[Callable[["LiveConnection"], Any]] = None,
        live_id: Optional[str] = None,
        stream_url: Optional[str] = None,
        stream_key: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> "LiveConnection":
        """
        Create a live stream and start streaming one or more videos to it,
        or stream to an existing live when `stream_key` and `stream_url` are given.

        Parameters:
            chat (str): Chat GUID, link, or username.
            video (Union[str, Path, Sequence[Union[str, Path]]]): A video file path or URL, or a list of them (playlist).
            title (Optional[str]): Live stream title.
            thumb (Optional[Union[str, Path, bytes]]): Thumbnail (path, URL, base64, or bytes).
            reply_to_message_id (Optional[Union[str, int]]): Message ID to reply to.
            suggestion_comments (Optional[list]): Suggested comments for the live stream.
            device_type (Literal["Software", "Mobile"]): Device type. Defaults to "Software".
            width (int): Output width. Defaults to 720.
            height (int): Output height. Defaults to 1280.
            bitrate (int): Video bitrate in kbps. Defaults to 1200.
            fps (int): Output frame rate. Defaults to 30.
            loop (bool): Repeat the video (or the whole playlist) endlessly. Defaults to True.
            silent_audio (bool): Replace the audio with silence. Use for videos without an audio track.
            start_at (float): Start the first video from this second. Defaults to 0.
            startup_check (float): Seconds to watch ffmpeg after launch to catch immediate failures. Defaults to 1.5.
            on_stop (Optional[Callable]): Called when the stream is shut down. Defaults to `stop_live(live_id)`.
            on_end (Optional[Callable]): Called once with the LiveConnection when the stream ends for any reason
                (playlist finished, ffmpeg failed, or `stop()`). `conn.end_reason` holds "finished", "stopped"
                or the error text. Not called if the stream fails to start (the error is raised instead).
            live_id (Optional[str]): Existing live ID. Derived from `stream_key` when omitted.
            stream_url (Optional[str]): RTMP server URL of the existing live. Required with `stream_key`.
            stream_key (Optional[str]): Stream key of the existing live. When given, no new live is created.
            access_token (Optional[str]): Existing live access token. Derived from `stream_key` when omitted.

        Returns:
            LiveConnection: Control object.
                Methods: `stop()`, `pause()`, `resume()`, `skip()`, `seek(seconds)`, `forward(seconds)`,
                `rewind(seconds)`, `change_video(video, start_at)`, `add_video(video)`, `wait()`,
                `get_live_info()` (returns `Data` instead of a dict when the client has `as_dict` enabled).
                Properties: `uptime`, `position`, `is_running`, `is_paused`, `playlist`, `index`, `current_video`.
        """
        videos = _normalize_videos(video)
        _check_start_at(start_at)
        _check_start_at(startup_check, "startup_check")
        for name, value in (("width", width), ("height", height), ("bitrate", bitrate), ("fps", fps)):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise InvalidInput(f"{name} must be a positive integer.")
        if width < 16 or height < 16:
            raise InvalidInput("width and height must be at least 16.")
        if device_type not in ("Software", "Mobile"):
            raise InvalidInput("device_type must be 'Software' or 'Mobile'.")

        if not stream_key and (live_id or stream_url or access_token):
            raise InvalidInput("stream_key is required when live_id, stream_url or access_token is given.")
        if stream_key and not stream_url:
            raise InvalidInput("stream_url is required when stream_key is given.")
        if stream_url is not None and (not isinstance(stream_url, str) or not stream_url.strip()):
            raise InvalidInput("stream_url must be a non-empty string.")
        if stream_key is not None and not isinstance(stream_key, str):
            raise InvalidInput("stream_key must be a string.")

        ffmpeg = LivePlayer._get_ffmpeg()
        if ffmpeg is None:
            message = "FFmpeg is not available. Install FFmpeg or run: pip install imageio-ffmpeg"
            raise InvalidAccess(message)

        if stream_key:
            rtmp_url = stream_url
            if not live_id or not access_token:
                key_live_id, key_token = LivePlayer._split_stream_key(stream_key)
                live_id = live_id or key_live_id
                access_token = access_token or key_token

            await LivePlayer._check_live_ready(self, live_id, access_token)
        else:
            result = await self.send_live(
                chat=chat,
                title=title,
                thumb=thumb,
                reply_to_message_id=reply_to_message_id,
                suggestion_comments=suggestion_comments,
                device_type=device_type,
            )

            publish_text = LivePlayer._get_publish_text(result)
            if not publish_text:
                raise RuntimeError(f"publish_text not found in response. Type: {type(result)}")

            rtmp_url, stream_key, live_id, access_token = LivePlayer._parse_publish_text(publish_text)

        if not live_id or not access_token or not rtmp_url:
            raise InvalidInput("Live ID, access token and RTMP URL are required.")
        stop_callback = on_stop if on_stop is not None else (lambda: self.stop_live(live_id))

        conn = None
        try:
            chat_guid = await self.get_guid(chat)
            conn = LiveConnection(
                ffmpeg=ffmpeg,
                rtmp_url=rtmp_url,
                stream_key=stream_key,
                live_id=live_id,
                access_token=access_token,
                chat_guid=chat_guid,
                videos=videos,
                width=width,
                height=height,
                bitrate=bitrate,
                fps=fps,
                loop=loop,
                silent_audio=silent_audio,
                on_stop=stop_callback,
                on_end=on_end,
                as_dict=getattr(self, "as_dict"),
            )
            await conn._start(start_at)
            await conn._check_startup(startup_check)
        except BaseException:
            if conn is not None:
                conn._end_callback_called = True
                await conn.stop()
            else:
                await _call(stop_callback)
            raise

        conn._begin()
        logger.info(f"Stream started: {live_id}")
        return conn