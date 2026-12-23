"""Тексты игры из data/locales/. По умолчанию русские."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from config import data_root

log = logging.getLogger(__name__)


class Locale:
    """Словарь с ключами вида «menu.settings». Незнакомый ключ возвращает сам себя: игра не падает, а опечатку видно."""

    def __init__(self, root: Path, language: str = "ru"):
        self.problem = ""
        self.texts: dict[str, str] = {}
        self._missing: set[str] = set()
        path = Path(root) / "locales" / f"{language}.json"
        try:
            self._flatten("", json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as error:
            self.problem = f"locales/{language}.json: {error}"
            log.error(self.problem)

    def _flatten(self, prefix: str, node) -> None:
        if isinstance(node, str):
            self.texts[prefix] = node
            return
        if not isinstance(node, dict):
            raise ValueError(f"{prefix}: ожидалась строка или объект")
        for key, value in node.items():
            self._flatten(f"{prefix}.{key}" if prefix else key, value)

    def __contains__(self, key: str) -> bool:
        return key in self.texts

    def __call__(self, key: str, **values) -> str:
        text = self.texts.get(key)
        if text is None:
            if key not in self._missing:
                self._missing.add(key)
                log.warning("Нет текста «%s»", key)
            return key
        return text.format(**values) if values else text


@lru_cache(maxsize=1)
def _current() -> Locale:
    return Locale(data_root())


def listed(prefix: str) -> list[str]:
    """Все тексты с ключами «prefix.…» по порядку."""
    return [text for key, text in _current().texts.items() if key.startswith(f"{prefix}.")]


def tr(key: str, **values) -> str:
    """Текст интерфейса на языке игры."""
    return _current()(key, **values)
