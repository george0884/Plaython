"""Cola de reproducción: orden, aleatorio y repetición. No depende de Qt."""

import random

REPEAT_OFF, REPEAT_ALL, REPEAT_ONE = "off", "all", "one"


class PlayQueue:
    def __init__(self, rng: random.Random | None = None):
        self.items: list[dict] = []
        self.index = -1
        self.repeat = REPEAT_OFF
        self.shuffle = False
        self._rng = rng or random.Random()
        self._order: list[int] = []  # orden en que suenan los índices de items

    @property
    def current(self) -> dict | None:
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    def set(self, items: list[dict], index: int = 0) -> None:
        self.items = list(items)
        self.index = min(max(index, 0), len(self.items) - 1)
        self._reorder()

    def add(self, items: list[dict], after_current: bool = False) -> None:
        if after_current and self.index >= 0:
            start = self.index + 1
            self.items[start:start] = items
            count = len(items)
            self._order = [i + count if i >= start else i for i in self._order]
            at = self._order.index(self.index) + 1
            self._order[at:at] = range(start, start + count)
            return
        start = len(self.items)
        self.items += items
        new = list(range(start, len(self.items)))
        if self.shuffle:
            self._rng.shuffle(new)
        self._order += new

    def remove(self, indices: list[int]) -> bool:
        """Quita pistas. Devuelve True si entre ellas estaba la actual."""
        gone = set(indices)
        removed_current = self.index in gone
        new_index = self.index - sum(1 for i in gone if i < self.index)
        keep = [i for i in range(len(self.items)) if i not in gone]
        renumber = {old: new for new, old in enumerate(keep)}
        self.items = [self.items[i] for i in keep]
        self._order = [renumber[i] for i in self._order if i in renumber]
        self.index = min(new_index, len(self.items) - 1)
        return removed_current

    def move(self, source: int, target: int) -> None:
        item = self.items.pop(source)
        self.items.insert(target, item)
        positions = list(range(len(self.items)))
        positions.insert(target, positions.pop(source))
        renumber = {old: new for new, old in enumerate(positions)}
        self.index = renumber.get(self.index, self.index)
        self._order = [renumber[i] for i in self._order] if self.shuffle else list(range(len(self.items)))

    def set_shuffle(self, enabled: bool) -> None:
        self.shuffle = enabled
        self._reorder()

    def jump(self, index: int) -> dict | None:
        if 0 <= index < len(self.items):
            self.index = index
            return self.current
        return None

    def next(self, auto: bool = False) -> dict | None:
        """Avanza. Con auto=True (fin de pista) respeta 'repetir una'."""
        if not self.items:
            return None
        if auto and self.repeat == REPEAT_ONE:
            return self.current
        at = self._order.index(self.index) + 1 if self.index in self._order else 0
        if at >= len(self._order):
            if self.repeat == REPEAT_OFF:
                return None
            if self.shuffle:
                last = self.index
                self._rng.shuffle(self._order)
                if len(self._order) > 1 and self._order[0] == last:
                    self._order.append(self._order.pop(0))
            at = 0
        self.index = self._order[at]
        return self.current

    def peek(self) -> dict | None:
        """La pista que daría next(auto=True), sin avanzar.

        None también si al dar la vuelta se va a barajar de nuevo: aún no se sabe cuál toca.
        """
        if self.repeat == REPEAT_ONE:
            return self.current
        if self.index not in self._order:
            return None
        at = self._order.index(self.index) + 1
        if at >= len(self._order):
            if self.repeat == REPEAT_OFF or self.shuffle:
                return None
            at = 0
        return self.items[self._order[at]]

    def previous(self) -> dict | None:
        if not self.items:
            return None
        at = self._order.index(self.index) - 1 if self.index in self._order else 0
        if at < 0:
            if self.repeat == REPEAT_OFF:
                return self.current
            at = len(self._order) - 1
        self.index = self._order[at]
        return self.current

    def _reorder(self) -> None:
        self._order = list(range(len(self.items)))
        if self.shuffle:
            self._rng.shuffle(self._order)
            if self.index in self._order:  # la actual va primero para que suenen todas
                self._order.remove(self.index)
                self._order.insert(0, self.index)
