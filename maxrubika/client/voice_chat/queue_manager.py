from __future__ import annotations

import pathlib
import random
from typing import Iterable, Optional, Union

from .enums import RepeatMode

PathLike = Union[str, pathlib.Path]

class QueueManager:
    __slots__ = ("_items", "_order", "_pos", "_shuffle", "repeat_mode")

    def __init__(self) -> None:
        self._items: list[pathlib.Path] = []
        self._order: list[int] = []
        self._pos = -1
        self._shuffle = False
        self.repeat_mode = RepeatMode.ALL

    def add(self, items: Union[PathLike, Iterable[PathLike]]) -> None:
        if isinstance(items, (str, pathlib.Path)):
            items = [items]
        for value in items:
            path = pathlib.Path(value)
            if path in self._items:
                continue
            index = len(self._items)
            self._items.append(path)
            insert_at = len(self._order)
            if self._shuffle and insert_at > self._pos + 1:
                insert_at = random.randint(self._pos + 1, insert_at)
            self._order.insert(insert_at, index)

    def clear(self) -> None:
        self._items.clear()
        self._order.clear()
        self._pos = -1

    def remove(self, index: int) -> Optional[pathlib.Path]:
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(self._items):
            return None
        removed = self._items.pop(index)
        order_position = self._order.index(index) if index in self._order else -1
        if order_position >= 0:
            self._order.pop(order_position)
            if order_position < self._pos:
                self._pos -= 1
            elif order_position == self._pos:
                self._pos -= 1
        self._order = [item - 1 if item > index else item for item in self._order]
        if not self._order:
            self._pos = -1
        else:
            self._pos = min(self._pos, len(self._order) - 1)
        return removed

    def set_shuffle(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._shuffle:
            return
        self._shuffle = enabled
        remaining = self._order[self._pos + 1:]
        if enabled:
            random.shuffle(remaining)
        else:
            remaining.sort()
        self._order = self._order[:self._pos + 1] + remaining

    @property
    def shuffle(self) -> bool:
        return self._shuffle

    @property
    def items(self) -> list[pathlib.Path]:
        return list(self._items)

    def current(self) -> Optional[pathlib.Path]:
        if 0 <= self._pos < len(self._order):
            return self._items[self._order[self._pos]]
        return None

    def select(self, item: Union[str, pathlib.Path]) -> Optional[pathlib.Path]:
        path = pathlib.Path(item)
        try:
            item_index = self._items.index(path)
            self._pos = self._order.index(item_index)
        except ValueError:
            return None
        return path

    def advance(self) -> Optional[pathlib.Path]:
        if not self._order:
            return None
        if self.repeat_mode == RepeatMode.ONE and self.current() is not None:
            return self.current()
        next_pos = self._pos + 1
        if next_pos >= len(self._order):
            if self.repeat_mode != RepeatMode.ALL:
                return None
            next_pos = 0
        self._pos = next_pos
        return self.current()

    def previous(self) -> Optional[pathlib.Path]:
        if not self._order:
            return None
        previous_pos = self._pos - 1
        if previous_pos < 0:
            if self.repeat_mode == RepeatMode.ALL:
                previous_pos = len(self._order) - 1
            else:
                previous_pos = 0
        self._pos = previous_pos
        return self.current()

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self):
        return (self._items[index] for index in self._order)