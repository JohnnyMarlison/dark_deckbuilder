"""Пошаговое обновление старых сохранений до текущей версии."""

from __future__ import annotations

from collections.abc import Callable, Mapping

Migration = Callable[[dict], dict]


class MigrationError(ValueError):
    """Сохранение нельзя привести к текущей версии."""


class SaveMigrator:
    """Знает текущую версию одного вида сохранений и шаги к ней.

    steps[1] превращает данные версии 1 в версию 2, steps[2] — 2 в 3 и так далее.
    """

    def __init__(self, version: int, steps: Mapping[int, Migration] | None = None):
        self.version = version
        self._steps = dict(steps or {})
        missing = set(range(1, version)) - set(self._steps)
        if missing:
            raise ValueError(f"Нет шагов миграции с версий: {sorted(missing)}")

    def migrate(self, version: int, data: dict) -> dict:
        if not 1 <= version <= self.version:
            raise MigrationError(f"Версия {version} не поддерживается (текущая: {self.version})")
        for step in range(version, self.version):
            try:
                data = self._steps[step](data)
            except (KeyError, TypeError, ValueError) as error:
                raise MigrationError(f"Миграция {step} → {step + 1} не удалась: {error!r}") from error
        return data
