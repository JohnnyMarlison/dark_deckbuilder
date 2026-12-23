"""Целое число, которое не лежит в памяти открытым текстом.

Сканеры вроде Cheat Engine ищут в RAM известное значение (например, 100 золота).
ProtectedInt хранит его замаскированным, меняет маску при каждой записи и
проверяет контрольную сумму при каждом чтении.
"""

from __future__ import annotations

import secrets
from functools import total_ordering

_SALT = secrets.randbits(64)


class TamperError(RuntimeError):
    """Значение изменили в обход ProtectedInt."""


@total_ordering
class ProtectedInt:
    __slots__ = ("_key", "_masked", "_check")
    __hash__ = None  # значение меняется, ключом словаря быть не может

    def __init__(self, value: int = 0):
        self.set(value)

    def set(self, value: int) -> None:
        value = int(value)
        self._key = secrets.randbits(64)
        self._masked = value ^ self._key
        self._check = hash((value, self._key, _SALT))

    def get(self) -> int:
        value = self._masked ^ self._key
        if hash((value, self._key, _SALT)) != self._check:
            raise TamperError("Защищённое значение изменено извне")
        return value

    def __int__(self) -> int:
        return self.get()

    __index__ = __int__

    def __iadd__(self, other: int) -> ProtectedInt:
        self.set(self.get() + int(other))
        return self

    def __isub__(self, other: int) -> ProtectedInt:
        self.set(self.get() - int(other))
        return self

    def __eq__(self, other: object) -> bool:
        if isinstance(other, (int, ProtectedInt)):
            return self.get() == int(other)
        return NotImplemented

    def __lt__(self, other: int | ProtectedInt) -> bool:
        if isinstance(other, (int, ProtectedInt)):
            return self.get() < int(other)
        return NotImplemented

    def __repr__(self) -> str:
        return f"ProtectedInt({self.get()})"
