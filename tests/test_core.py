import re
from pathlib import Path

import pytest

from core.data_loader.save_migrator import MigrationError, SaveMigrator
from core.protected_int import ProtectedInt, TamperError

ROOT = Path(__file__).resolve().parent.parent


def test_core_does_not_import_graphics():
    forbidden = re.compile(r"^\s*(?:import|from)\s+(pygame|engine|visuals|views|dev_tools)\b", re.MULTILINE)
    for path in (ROOT / "core").rglob("*.py"):
        assert not forbidden.search(path.read_text(encoding="utf-8")), path


def test_game_does_not_import_dev_tools():
    for folder in ("core", "engine", "visuals", "views"):
        for path in (ROOT / folder).rglob("*.py"):
            assert not re.search(r"^\s*(?:import|from)\s+dev_tools", path.read_text(encoding="utf-8"), re.MULTILINE), path


def test_protected_int_counts_like_int():
    gold = ProtectedInt(100)
    gold += 50
    gold -= ProtectedInt(170)
    assert gold == -20 and int(gold) == -20
    assert gold < 0 and gold <= ProtectedInt(-20) and gold != 5


def test_protected_int_hides_value_and_detects_tampering():
    gold = ProtectedInt(100)
    first = gold._masked
    assert first != 100
    gold.set(100)
    assert gold._masked != first  # маска меняется при каждой записи
    gold._masked ^= 1
    with pytest.raises(TamperError):
        gold.get()


def test_migrator_runs_steps_in_order():
    migrator = SaveMigrator(3, {1: lambda d: {"hp": d["health"]}, 2: lambda d: {**d, "gold": 0}})
    assert migrator.migrate(1, {"health": 90}) == {"hp": 90, "gold": 0}
    assert migrator.migrate(2, {"hp": 90}) == {"hp": 90, "gold": 0}
    assert migrator.migrate(3, {"hp": 1}) == {"hp": 1}


def test_migrator_reports_problems():
    with pytest.raises(ValueError):
        SaveMigrator(3, {1: dict})  # нет шага 2 → 3
    migrator = SaveMigrator(2, {1: lambda d: {"hp": d["health"]}})
    with pytest.raises(MigrationError):
        migrator.migrate(1, {})
    with pytest.raises(MigrationError):
        migrator.migrate(0, {})
