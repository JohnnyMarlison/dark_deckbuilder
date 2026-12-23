"""Точка входа редактора карт."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from config import APP_ID, data_root
from core.data_loader.card_library import CardLibrary
from dev_tools.card_editor.view import CardEditorView
from engine.app import Engine
from engine.launcher import launch
from engine.storage import default_root

TITLE = "Редактор карт - Heroes Cards and Decks"


async def main() -> int:
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--data", type=Path, default=data_root(), help="папка data, карты которой нужно править")
    options = parser.parse_args()

    def start(engine: Engine) -> None:
        library = CardLibrary(options.data)
        logging.getLogger("editor").info("Карт: %d, владельцев: %d, папка: %s", len(library.cards), len(library.owners), options.data)
        engine.push_view(CardEditorView(engine, library))

    return await launch(TITLE, f"{APP_ID}.CardEditor", default_root() / "card_editor", start)


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:  # Ctrl+C в консоли — обычный выход
        sys.exit(130)
