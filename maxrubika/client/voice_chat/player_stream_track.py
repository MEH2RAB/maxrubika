from __future__ import annotations

import asyncio
import fractions
import logging
from typing import TYPE_CHECKING, Callable, Optional

from ..exceptions import InvalidAccess, InvalidInput

try:
    import av
except ImportError:
    av = None

try:
    import numpy as np
except ImportError:
    np = None

try:
    from aiortc.mediastreams import AUDIO_PTIME, MediaStreamError, MediaStreamTrack
except ImportError:
    AUDIO_PTIME = 0.02
    MediaStreamTrack = object

    class MediaStreamError(Exception):
        pass

if TYPE_CHECKING:
    from .media import MediaPlayer

logger = logging.getLogger(__name__)

_SILENCE_SAMPLE_RATE = 48000

def _check_dependencies() -> None:
    if av is None:
        raise InvalidAccess("The 'av' library is not installed. Install it with: pip install av")
    if np is None:
        raise InvalidAccess("The 'numpy' library is not installed. Install it with: pip install numpy")
    if MediaStreamTrack is object:
        raise InvalidAccess("The 'aiortc' library is not installed. Install it with: pip install aiortc")

class PlayerStreamTrack(MediaStreamTrack):
    def __init__(self, player: "MediaPlayer", kind: str) -> None:
        _check_dependencies()
        super().__init__()
        self.kind = kind
        self._player: Optional["MediaPlayer"] = player
        self._queue: asyncio.Queue = asyncio.Queue()
        self._start: Optional[float] = None
        self._resume_event = asyncio.Event()
        self._resume_event.set()
        self._speed = 1.0
        self._volume = 1.0
        self.data_time: Optional[float] = None
        self.on_finished: Optional[Callable[[], object]] = None
        self._finish_called = False
        self._superseded = False
        self._silence_pts = 0
        self.start_offset = 0.0

    def _make_silence_frame(self) -> "av.AudioFrame":
        samples = int(AUDIO_PTIME * _SILENCE_SAMPLE_RATE)
        frame = av.AudioFrame(format="s16", layout="mono", samples=samples)
        for plane in frame.planes:
            plane.update(bytes(plane.buffer_size))
        frame.pts = self._silence_pts
        frame.sample_rate = _SILENCE_SAMPLE_RATE
        frame.time_base = fractions.Fraction(1, _SILENCE_SAMPLE_RATE)
        self._silence_pts += samples
        return frame

    def supersede(self) -> None:
        self._superseded = True
        self.stop()

    async def recv(self):
        if self.readyState != "live":
            return await self._ended_recv()
        await self._resume_event.wait()
        if self.readyState != "live":
            return await self._ended_recv()
        player = self._player
        if player is None:
            raise MediaStreamError
        player._start(self)
        frame = await self._queue.get()
        if self.readyState != "live":
            return await self._ended_recv()
        if frame is None:
            callback = self.on_finished
            handed_off = False
            if callback is not None and not self._finish_called:
                self._finish_called = True
                try:
                    result = callback()
                    if asyncio.iscoroutine(result):
                        await result
                    handed_off = True
                except asyncio.CancelledError:
                    raise
                except MediaStreamError:
                    pass
                except Exception:
                    logger.exception("Error in media-finished callback")
            self._superseded = handed_off
            self.stop()
            if handed_off:
                return self._make_silence_frame()
            raise MediaStreamError

        timestamp = frame.time
        self.data_time = timestamp

        if timestamp is not None:
            loop = asyncio.get_running_loop()
            scaled_time = timestamp / self._speed
            if self._start is None:
                self._start = loop.time() - scaled_time
            else:
                delay = self._start + scaled_time - loop.time()
                if delay > 0:
                    await asyncio.sleep(delay)

        if self._volume != 1.0:
            frame = self._apply_gain(frame)
        return frame

    async def _ended_recv(self):
        if self._superseded:
            await asyncio.sleep(AUDIO_PTIME)
            return self._make_silence_frame()
        raise MediaStreamError

    def _apply_gain(self, frame: "av.AudioFrame", threshold: float = 0.75) -> "av.AudioFrame":
        array = frame.to_ndarray()
        dtype = array.dtype
        if np.issubdtype(dtype, np.integer):
            max_val = float(np.iinfo(dtype).max)
            min_val = float(np.iinfo(dtype).min)
        else:
            max_val, min_val = 1.0, -1.0
        x = array.astype(np.float32) * self._volume / max_val
        abs_x = np.abs(x)
        limited = np.where(
            abs_x > threshold,
            np.sign(x) * (threshold + (1.0 - threshold) * np.tanh((abs_x - threshold) / (1.0 - threshold))),
            x,
        )
        processed = np.clip(limited * max_val, min_val, max_val).astype(dtype)
        result = av.AudioFrame.from_ndarray(
            processed, format=frame.format.name, layout=frame.layout.name
        )
        result.sample_rate = frame.sample_rate
        result.pts = frame.pts
        result.time_base = frame.time_base
        return result

    def stop(self) -> None:
        if self.readyState == "ended":
            return
        super().stop()
        self._resume_event.set()
        self._queue.put_nowait(None)
        player, self._player = self._player, None
        if player is not None:
            player._stop(self)

    def pause(self) -> None:
        self._resume_event.clear()
        self._start = None

    def resume(self) -> None:
        self._start = None
        self._resume_event.set()

    @property
    def current_time(self) -> float:
        if self.data_time is None:
            return self.start_offset
        return self.start_offset + self.data_time

    @property
    def time_left(self) -> Optional[float]:
        if self._player is None or self._player.duration is None:
            return None
        return max(0.0, self._player.duration - self.current_time)

    @property
    def is_paused(self) -> bool:
        return not self._resume_event.is_set()

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        value = float(value)
        if not 0.5 <= value <= 3.0:
            raise InvalidInput("Speed must be between 0.5 and 3.0")
        if self._start is not None:
            now = asyncio.get_running_loop().time()
            elapsed = now - self._start
            self._start = now - elapsed * (self._speed / value)
        self._speed = value

    @property
    def volume(self) -> float:
        return self._volume

    @volume.setter
    def volume(self, value: float) -> None:
        value = float(value)
        if not 0.0 <= value <= 3.0:
            raise InvalidInput("Volume must be between 0.0 and 3.0")
        self._volume = value