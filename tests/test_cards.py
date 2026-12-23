import json
import shutil
from pathlib import Path

import pytest

from core.cards.card import Card
from core.cards.describe import describe
from core.cards.validator import validate
from core.data_loader.card_library import CardLibrary, make_id
from core.effects import vocabulary as words

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def library(tmp_path):
    shutil.copytree(DATA, tmp_path / "data")
    return CardLibrary(tmp_path / "data")


def card_with(*actions, **fields) -> Card:
    fields = {"id": "test", "name": "Проба", "pools": ["warrior"], **fields}
    return Card(effects=[{"trigger": "on_play", "actions": list(actions)}], **fields)


def test_shipped_data_is_valid(library):
    assert library.problems == []
    assert sum("warrior" in card.pools for card in library.cards.values()) == 12
    for card in library.cards.values():
        report = validate(card, library)
        assert report.errors == [] and report.warnings == [], card.id
        assert describe(card, library)
        assert json.loads((library.root / library.path_of(card.id)).read_text(encoding="utf-8")) == card.to_dict()


@pytest.mark.parametrize("kind", words.ACTIONS)
def test_every_action_has_default_and_text(library, kind):
    action = words.new_action(kind)
    for name, value in {"card_id": "warrior_sword", "summon_id": "wolf", "combo_id": "wind", "name": "was_hit"}.items():
        if name in action:
            action[name] = value
    card = card_with(action)
    assert validate(card, library).errors == []
    assert describe(card, library) or kind == "set_flag"  # флаг — служебное действие без текста


@pytest.mark.parametrize("kind", words.CONDITIONS)
def test_every_condition_has_default_and_text(library, kind):
    condition = words.new_condition(kind)
    assert words.condition_kind(condition) == kind
    card = card_with(words.new_action("draw"))
    card.effects[0]["condition"] = condition
    assert validate(card, library).errors == []
    assert "особом условии" not in describe(card, library)


def test_card_text(library):
    def text(*actions, **fields):
        return describe(card_with(*actions, **fields), library)

    enemies = {"selector": "all_enemies", "filter": {"has_tag": "undead"}}
    assert text({"type": "deal_damage", "amount": 3, "damage_type": "fire", "times": 2}) == "Наносит 3 урона огнём 2 раза."
    assert text({"type": "deal_damage", "target": enemies, "amount": "1% max_hp"}) == (
        "Наносит урон всем врагам: 1% макс. здоровья, только Нежить."
    )
    assert text({"type": "draw", "count": 2}, exhaust=True, per_turn=1) == "Добирает 2 карты. Не более 1 раза за ход. Сжигается."
    assert text({"type": "apply_status", "status": "deep_wound", "stacks": 1, "duration": 2}) == "Накладывает Глубокую рану (2 хода)."
    assert text({"type": "draw", "count": 1}, description="Свой текст") == "Свой текст"


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"name": " "}, "Нет названия"),
        ({"cost": 99}, "Стоимость"),
        ({"type": "potion"}, "тип карты"),
        ({"pools": ["dwarf"]}, "Нет владельца"),
        ({"effects": []}, "эффекта"),
        ({"effects": [{"trigger": "on_lunch", "actions": [{"type": "draw", "count": 1}]}]}, "триггер"),
        ({"effects": [{"trigger": "on_play", "actions": []}]}, "нет действий"),
        ({"effects": [{"trigger": "on_play", "actions": [{"type": "dance"}]}]}, "неизвестное действие"),
        ({"effects": [{"trigger": "on_play", "actions": [{"type": "draw", "count": 0}]}]}, "от 1 до"),
        ({"effects": [{"trigger": "on_play", "actions": [{"type": "heal", "amount": "много"}]}]}, "число или формула"),
        (
            {"effects": [{"trigger": "on_play", "actions": [{"type": "add_card", "card_id": "x", "to": "hand", "ephemeral": True}]}]},
            "нет карты",
        ),
        ({"effects": [{"trigger": "on_play", "actions": [{"type": "draw", "count": 1, "on_success": True}]}]}, "раньше броска"),
        ({"effects": [{"trigger": "on_play", "condition": {"moon": 1}, "actions": [{"type": "discard_hand"}]}]}, "неизвестное условие"),
        ({"effects": [{"trigger": "on_play", "target": {"selector": "moon"}, "actions": [{"type": "break_block"}]}]}, "неизвестная цель"),
    ],
)
def test_validator_explains_mistakes(library, change, problem):
    card = card_with(words.new_action("deal_damage"))
    for name, value in change.items():
        setattr(card, name, value)
    assert any(problem in error for error in validate(card, library).errors), validate(card, library).errors


def test_examples_from_spec_are_accepted(library):
    """Блок из раздела «Формальный язык эффектов» и составное условие."""
    block = {
        "trigger": "on_play",
        "target": {"selector": "all_enemies", "exclude_self": True, "count": 2},
        "condition": {"all": [{"stat": "target.block", "op": "<", "value": 10}, {"not": {"phase": 2}}]},
        "actions": [
            {"type": "deal_damage", "amount": 10, "damage_type": "physical"},
            {"type": "apply_status", "status": "bleed", "stacks": 1},
        ],
        "limit": {"per_turn": 2},
        "priority": 0,
    }
    card = Card("test", "Проба", pools=["warrior"], effects=[block])
    assert validate(card, library).errors == []
    assert describe(card, library).startswith("При особом условии: наносит 10 урона всем врагам")


def test_card_moves_with_its_first_owner(library):
    card = card_with(words.new_action("draw"), pools=["neutrals", "assassin"])
    assert library.save(card) == "heroes/assassin/cards/test.json"
    card.pools = ["neutrals"]
    assert library.save(card) == "cards/neutrals/test.json"
    card.pools = []
    assert library.save(card) == "cards/unassigned/test.json"
    assert len(list(library.root.rglob("test.json"))) == 1
    library.reload()
    assert library.cards["test"].to_dict() == card.to_dict() and library.problems == []
    library.delete("test")
    assert not list(library.root.rglob("test.json")) and "test" not in library.cards


def test_unknown_fields_survive_editing(library):
    path = library.root / "cards" / "neutrals" / "old.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"id": "old", "name": "Старая", "type": "spell", "cost": 0, "pools": ["neutrals"], "effects": [], "author": "Джонни"}
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    library.reload()
    library.save(library.cards["old"])
    assert json.loads(path.read_text(encoding="utf-8")) == data


def test_broken_files_are_reported_not_fatal(library):
    folder = library.root / "cards" / "neutrals"
    folder.mkdir(parents=True, exist_ok=True)
    known = len(library.cards)
    (folder / "a.json").write_text("{", encoding="utf-8")
    (folder / "b.json").write_text('{"id": "b", "effects": [5]}', encoding="utf-8")
    (folder / "c.json").write_text('{"id": "warrior_sword"}', encoding="utf-8")
    library.reload()
    assert len(library.problems) == 3 and len(library.cards) == known
    assert CardLibrary(library.root / "missing").problems


def test_new_owner_and_ids(library):
    owner = library.add_owner("Лесной тролль", "mob")
    assert (owner.id, owner.folder) == ("lesnoy_troll", "enemies/mobs/lesnoy_troll/cards")
    assert library.add_owner("Лесной тролль", "boss").id == "lesnoy_troll_2"
    library.reload()
    assert {"lesnoy_troll", "lesnoy_troll_2"} <= set(library.owners)
    assert make_id("Щит Воина!") == "schit_voina" and make_id("3 удара") == "n_3_udara" and make_id("…") == ""
