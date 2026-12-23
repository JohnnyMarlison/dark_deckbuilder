"""Сборка PyInstaller: игра, редактор карт и полигон в одной папке с общими библиотеками.

Запускать через installer/build.py: он готовит значок и кладёт рядом data/.
"""

from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821 — SPECPATH и классы ниже даёт PyInstaller


def program(script, name, hidden=()):
    found = Analysis(  # noqa: F821
        [str(ROOT / script)],
        pathex=[str(ROOT)],
        datas=[(str(ROOT / "assets"), "assets")],
        hiddenimports=list(hidden),
        excludes=["numpy", "tkinter", "PIL", "pytest", "setuptools"],
    )
    exe = EXE(  # noqa: F821
        PYZ(found.pure),  # noqa: F821
        found.scripts,
        exclude_binaries=True,  # библиотеки лежат рядом: запуск быстрее, антивирусы реже ошибаются
        name=name,
        console=False,
        upx=False,
        icon=str(ROOT / "build" / "icon.ico"),
    )
    return [exe, found.binaries, found.datas]


# dev_tools игра подключает по имени, сам PyInstaller этого не увидит.
# Из релизной сборки нужно убрать dev_tools, редактор и полигон.
game = program("main.py", "HeroesCardsAndDecks", hidden=["dev_tools"])
editor = program("card_editor.py", "CardEditor")
sandbox = program("battle_sandbox.py", "BattleSandbox")
COLLECT(*game, *editor, *sandbox, name="HeroesCardsAndDecks", upx=False)  # noqa: F821
