import json
import os
import subprocess
import sys

from core.data_loader.save_migrator import SaveMigrator
from engine.instance_lock import SingleInstanceLock
from engine.settings import GameSettings

V1 = SaveMigrator(1)


def test_saves_and_loads(storage):
    assert storage.load("profile", V1) is None
    assert storage.save("profile", {"имя": "Герой"}, 1)
    assert storage.load("profile", V1) == {"имя": "Герой"}
    assert not list(storage.root.glob("*.tmp"))


def test_corrupt_save_falls_back_to_previous_and_is_kept(storage):
    storage.save("profile", {"gold": 1}, 1)
    storage.save("profile", {"gold": 2}, 1)
    (storage.root / "profile.json").write_text('{"version": 1, "da', encoding="utf-8")
    assert storage.load("profile", V1) == {"gold": 1}
    assert (storage.root / "profile.json.corrupt").exists()


def test_garbage_never_crashes_loading(storage):
    for content in ("", "[]", "null", '{"version": "1", "data": {}}', '{"version": 1, "data": []}', '{"version": 0, "data": {}}'):
        (storage.root / "profile.json").write_text(content, encoding="utf-8")
        assert storage.load("profile", V1) is None
    (storage.root / "profile.json").write_bytes(b"\xff\xfe\x00")
    assert storage.load("profile", V1) is None


def test_save_from_newer_game_is_set_aside(storage):
    storage.save("profile", {"gold": 5}, 7)
    assert storage.load("profile", V1) is None
    kept = json.loads((storage.root / "profile.json.v7").read_text(encoding="utf-8"))
    assert kept["data"] == {"gold": 5}


def test_old_save_is_migrated(storage):
    storage.save("profile", {"health": 90}, 1)
    assert storage.load("profile", SaveMigrator(2, {1: lambda d: {"hp": d["health"]}})) == {"hp": 90}


def test_save_reports_failure_instead_of_crashing(tmp_path):
    from engine.storage import StorageManager

    blocker = tmp_path / "file"
    blocker.write_text("")
    assert StorageManager(blocker / "inside").save("profile", {}, 1) is False


def test_settings_ignore_wrong_values():
    loaded = GameSettings.from_dict(
        {"fullscreen": "да", "fps_limit": 5000, "sfx_volume": 9, "music_volume": True, "animations": False, "лишнее": 1}
    )
    assert loaded == GameSettings(animations=False)


def test_second_copy_is_refused_until_first_exits(tmp_path):
    lock = SingleInstanceLock(tmp_path)
    script = (
        "import sys; from pathlib import Path; from engine.instance_lock import SingleInstanceLock;"
        "sys.exit(0 if SingleInstanceLock(Path(sys.argv[1])).acquire() else 1)"
    )
    second = [sys.executable, "-c", script, str(tmp_path)]
    assert lock.acquire()
    assert subprocess.run(second, cwd=os.getcwd()).returncode == 1
    lock.release()
    assert subprocess.run(second, cwd=os.getcwd()).returncode == 0
