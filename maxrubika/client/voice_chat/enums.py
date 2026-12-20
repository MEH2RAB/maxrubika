from enum import StrEnum, auto

class PlayerState(StrEnum):
    IDLE = auto()
    LOADING = auto()
    PLAYING = auto()
    PAUSED = auto()
    STOPPED = auto()
    FINISHED = auto()
    ERROR = auto()

class RepeatMode(StrEnum):
    OFF = auto()
    ONE = auto()
    ALL = auto()

class PlayConflictPolicy(StrEnum):
    STOP_AND_PLAY = auto()
    IGNORE = auto()
    QUEUE = auto()
    
class PlayerEvents(StrEnum):
    on_start = auto()
    on_next = auto()
    on_prev = auto()
    on_finish = auto()
    on_pause = auto()
    on_resume = auto()
    on_stop = auto()
    on_error = auto()
    on_seek = auto()