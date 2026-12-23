"""Настройки игрока: значения по умолчанию, проверка и сохранение."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from config import FPS_LIMITS
from core.data_loader.save_migrator import SaveMigrator
from engine.storage import StorageManager

SAVE_NAME = "settings"
MIGRATOR = SaveMigrator(version=1)


@dataclass
class GameSettings:
    fullscreen: bool = False
    fps_limit: int = 60
    animations: bool = True
    sfx_volume: float = 0.65
    music_volume: float = 0.5

    @classmethod
    def from_dict(cls, data: dict) -> GameSettings:
        """Берёт из файла только корректные значения, остальное — по умолчанию."""
        result = cls()
        for name in ("fullscreen", "animations"):
            if isinstance(data.get(name), bool):
                setattr(result, name, data[name])
        for name in ("sfx_volume", "music_volume"):
            value = data.get(name)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1:
                setattr(result, name, float(value))
        if data.get("fps_limit") in FPS_LIMITS:
            result.fps_limit = data["fps_limit"]
        return result

    @classmethod
    def load(cls, storage: StorageManager) -> GameSettings:
        return cls.from_dict(storage.load(SAVE_NAME, MIGRATOR) or {})

    def save(self, storage: StorageManager) -> bool:
        return storage.save(SAVE_NAME, asdict(self), MIGRATOR.version)
