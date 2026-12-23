"""StorageManager: надёжная запись и чтение JSON-сохранений."""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

from config import APP_ID
from core.data_loader.save_migrator import MigrationError, SaveMigrator

log = logging.getLogger(__name__)


def default_root() -> Path:
    """Папка сохранений текущего пользователя. HCD_HOME подменяет её для тестов."""
    override = os.environ.get("HCD_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / APP_ID
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_ID
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP_ID


class StorageManager:
    """Хранит каждое сохранение в <имя>.json, а предыдущую версию в <имя>.json.bak.

    Запись идёт через временный файл, поэтому сбой питания не портит сохранение.
    Нечитаемые файлы не удаляются, а откладываются под другим именем.
    """

    def __init__(self, root: Path):
        self.root = Path(root)

    def _path(self, name: str) -> Path:
        return self.root / f"{name}.json"

    def save(self, name: str, data: dict, version: int) -> bool:
        path = self._path(name)
        temp = path.with_name(path.name + ".tmp")
        payload = json.dumps({"version": version, "data": data}, ensure_ascii=False, indent=2)
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            with open(temp, "w", encoding="utf-8") as file:
                file.write(payload)
                file.flush()
                os.fsync(file.fileno())
            if path.exists():
                os.replace(path, self._backup(path))
            os.replace(temp, path)
        except OSError as error:
            log.error("Не удалось сохранить %s: %s", path, error)
            return False
        return True

    def load(self, name: str, migrator: SaveMigrator) -> dict | None:
        """Данные текущей версии или None, если читаемого сохранения нет."""
        path = self._path(name)
        for candidate in (path, self._backup(path)):
            try:
                envelope = json.loads(candidate.read_text(encoding="utf-8"))
                version, data = envelope["version"], envelope["data"]
                if type(version) is not int or not isinstance(data, dict):
                    raise ValueError("неверная структура файла")
                if version > migrator.version:
                    log.warning("%s создан более новой версией игры", candidate)
                    self._set_aside(candidate, f"v{version}")
                    continue
                return migrator.migrate(version, data)
            except FileNotFoundError:
                continue
            except OSError as error:
                log.error("Не удалось прочитать %s: %s", candidate, error)
            except (ValueError, KeyError, TypeError, MigrationError) as error:
                log.warning("Сохранение %s повреждено: %s", candidate, error)
                self._set_aside(candidate, "corrupt")
        return None

    def delete(self, name: str) -> None:
        """Забывает сохранение вместе с прошлой версией."""
        path = self._path(name)
        for file in (path, self._backup(path)):
            try:
                file.unlink(missing_ok=True)
            except OSError as error:
                log.error("Не удалось удалить %s: %s", file, error)

    @staticmethod
    def _backup(path: Path) -> Path:
        return path.with_name(path.name + ".bak")

    @staticmethod
    def _set_aside(path: Path, suffix: str) -> None:
        try:
            os.replace(path, path.with_name(f"{path.name}.{suffix}"))
        except OSError as error:
            log.error("Не удалось отложить %s: %s", path, error)
