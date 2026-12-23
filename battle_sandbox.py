"""Точка входа полигона: пробный бой для проверки карт, статусов и локаций."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from config import APP_ID, data_root
from core.data_loader.game_data import GameData
from dev_tools.battle_sandbox.view import SandboxView, missing_in
from engine.app import Engine
from engine.launcher import StartError, launch
from engine.storage import default_root

TITLE = "Полигон - Heroes Cards and Decks"


async def main() -> int:
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--data", type=Path, default=data_root(), help="папка data, на которой идёт бой")
    options = parser.parse_args()

    def start(engine: Engine) -> None:
        data = GameData(options.data)
        missing = missing_in(data)
        if missing:
            raise StartError(f"В папке {options.data} не хватает: {', '.join(missing)}")
        engine.push_view(SandboxView(engine, data))

    return await launch(TITLE, f"{APP_ID}.BattleSandbox", default_root() / "battle_sandbox", start)


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:  # Ctrl+C в консоли — обычный выход
        sys.exit(130)
