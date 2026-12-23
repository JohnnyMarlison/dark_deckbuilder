"""Собирает игру, редактор карт и полигон и упаковывает их в архив в builds/.

    pip install -r requirements.txt pyinstaller pillow
    python installer/build.py

PyInstaller собирает только под ту систему, на которой запущен.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # значок рисуется без окна

import pygame
from PIL import Image

from config import GAME_VERSION
from engine import theme

NAME = "HeroesCardsAndDecks"
SYSTEMS = {"win32": "windows", "linux": "linux", "darwin": "macos"}


def make_icon(path: Path) -> None:
    pygame.display.set_mode((1, 1))
    size = 256
    image = Image.frombytes("RGBA", (size, size), pygame.image.tobytes(theme.emblem(size), "RGBA"))
    path.parent.mkdir(exist_ok=True)
    image.save(path, sizes=[(side, side) for side in (16, 24, 32, 48, 64, 128, 256)])


def build() -> Path:
    make_icon(ROOT / "build" / "icon.ico")
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(ROOT / "installer" / "programs.spec")], cwd=ROOT, check=True
    )
    folder = ROOT / "dist" / NAME
    shutil.copytree(ROOT / "data", folder / "data")
    shutil.copy(ROOT / "installer" / "README.txt", folder)
    archive = ROOT / "builds" / f"{NAME}-{GAME_VERSION.split()[0]}-{SYSTEMS[sys.platform]}"
    archive.parent.mkdir(exist_ok=True)
    return Path(shutil.make_archive(str(archive), "zip", ROOT / "dist", NAME))


if __name__ == "__main__":
    result = build()
    print(f"Готово: {result}, {result.stat().st_size / 1024 / 1024:.1f} МБ")
