"""Автозагрузчик data/: ошибка в одном файле видна в отчёте и не мешает остальным."""

import json
import shutil

import pytest

from core.data_loader.game_data import GameData
from tests.conftest import DATA


@pytest.fixture
def root(tmp_path):
    return shutil.copytree(DATA, tmp_path / "data")


def edit(path, change):
    content = json.loads(path.read_text(encoding="utf-8"))
    change(content)
    path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")


def test_real_data_is_clean(data):
    assert data.problems == []
    assert len(data.locations) == 9
    assert {"warrior", "goblin", "skeleton_warrior"} <= set(data.creatures)


@pytest.mark.parametrize(("path", "change", "expected"), [
    ("effects/poison/poison_effect.json", lambda d: d.update(color="green"), "неизвестное поле «color»"),
    ("effects/poison/poison_interaction.json", lambda d: d["reactions"][0].update({"with": ["poison", "honey"]}), "honey"),
    ("effects/zeal/zeal_effect.json", lambda d: d.update(forbids="attack"), "подходит только on_apply"),
    ("locations/bandit_camp/bandit_camp_rules.json", lambda d: d["modifiers"][0].update(once=True), "once бывает только у статуса"),
    ("locations/ice_crown/ice_crown_rules.json", lambda d: d.update(id="ice"), "id должен совпадать с папкой"),
    ("locations/obsidian_citadel/obsidian_citadel_rules.json", lambda d: d.pop("traits"), "нужен бонус"),
    ("locations/ice_crown/ice_crown_visual.json", lambda d: d.update(sky=["blue"]), "sky: нужны два цвета"),
    ("locations/ice_crown/ice_crown_visual.json", lambda d: d["layers"].append({"kind": "moon"}), "у «moon» нужны kind и color"),
    ("enemies/mobs/goblin/goblin_main.json", lambda d: d.update(max_hp=0), "max_hp должно быть целым числом от 1"),
    ("enemies/mobs/goblin/goblin_main.json", lambda d: d.update(tags=["robot"]), "нет тега «robot»"),
    ("heroes/warrior/cards/warrior_sword.json", lambda d: d.update(cost=-1), "тоимость"),
])  # fmt: skip
def test_broken_file_is_reported(root, path, change, expected):
    edit(root / path, change)
    found = GameData(root)
    assert any(problem.startswith(path) and expected in problem for problem in found.problems), found.problems
    assert found.statuses["burning"] and found.locations["sand_tomb"] and found.cards["warrior_helm"]


def test_location_needs_a_bonus_text(root):
    edit(root / "locales" / "ru.json", lambda d: d["location"]["ice_crown"].update(bonus=""))
    found = GameData(root)
    assert "ice_crown" not in found.locations
    assert any("location.ice_crown.bonus" in problem for problem in found.problems)


def test_unreadable_and_missing_files(root):
    (root / "effects" / "poison" / "poison_interaction.json").write_text("{", encoding="utf-8")
    (root / "locations" / "ice_crown" / "ice_crown_visual.json").unlink()
    found = GameData(root)
    assert len(found.problems) == 2
    assert "ice_crown" not in found.locations and len(found.locations) == 8


SKELETON = "sprite_skeletons/archetype_humanoid.json"


@pytest.mark.parametrize(("change", "expected"), [
    (lambda d: d["bones"][1].update(parent="tail"), "родитель должен быть описан раньше"),
    (lambda d: d["bones"][1].update(limits=[5]), "limits — это два числа"),
    (lambda d: d["draw_order"].pop(), "draw_order"),
    (lambda d: d["draw_order"].append("head"), "draw_order"),
    (lambda d: d["legs"][0].update(foot="paw"), "нога: нет кости «paw»"),
    (lambda d: d["clips"].pop("block"), "нет клипа block"),
    (lambda d: d["clips"]["hit"].update(impact=9), "impact"),
    (lambda d: d["clips"]["idle"]["keys"][1].update(pose={"tail": 4}), "нет кости «tail»"),
    (lambda d: d["clips"]["idle"]["keys"][1].update(t=99), "время поз"),
])  # fmt: skip
def test_skeleton_schema(root, change, expected):
    edit(root / SKELETON, change)
    found = GameData(root)
    assert any(problem.startswith(SKELETON) and expected in problem for problem in found.problems), found.problems
    assert "humanoid" not in found.skeletons
