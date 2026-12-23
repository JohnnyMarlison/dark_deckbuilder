import json
import shutil
from pathlib import Path

import pygame
import pytest
from conftest import Player

from core.data_loader.card_library import CardLibrary
from core.effects import vocabulary as words
from dev_tools.card_editor.view import CardEditorView
from engine.app import Engine
from engine.ui_widgets import ScrollPanel

DATA = Path(__file__).resolve().parent.parent / "data"
SCANCODES = {
    pygame.K_a: pygame.KSCAN_A,
    pygame.K_s: pygame.KSCAN_S,
    pygame.K_n: pygame.KSCAN_N,
    pygame.K_BACKSPACE: pygame.KSCAN_BACKSPACE,
    pygame.K_LEFT: pygame.KSCAN_LEFT,
}


class Author(Player):
    """Работает в редакторе мышью и клавиатурой, виджеты находит по имени."""

    @property
    def view(self) -> CardEditorView:
        return self.engine.view

    @property
    def card(self):
        return self.view.card

    def center(self, key: str):
        for widget in self.view.ui.widgets:
            if widget.key == key:
                return widget.rect.center
            for child in getattr(widget, "children", []):
                if child.key == key:
                    return self.inside(widget, child)
        raise KeyError(key)

    def inside(self, panel: ScrollPanel, child):
        panel.reveal(child)
        self.frames(2)
        return child.rect.move(panel.viewport.x, panel.viewport.y - round(panel.offset)).center

    def tap(self, key: str) -> None:
        self.click(self.center(key))

    def type(self, text: str) -> None:
        for letter in text:
            self._post(pygame.TEXTINPUT, text=letter)

    def key(self, key: int, mod: int = 0) -> None:
        self._post(pygame.KEYDOWN, key=key, mod=mod, scancode=SCANCODES.get(key, 0))
        self._post(pygame.KEYUP, key=key, mod=mod)

    def fill(self, key: str, text: str) -> None:
        self.tap(key)
        self.key(pygame.K_a, pygame.KMOD_CTRL)
        self.key(pygame.K_BACKSPACE)
        self.type(text)

    def pick(self, key: str, label: str) -> None:
        self.tap(key)
        panel = self.view.popup.panel
        self.click(self.inside(panel, next(row for row in panel.children if row.label.startswith(label))))
        assert self.view.popup is None


@pytest.fixture
def root(tmp_path):
    shutil.copytree(DATA, tmp_path / "data")
    return tmp_path / "data"


@pytest.fixture
def author(storage, root):
    engine = Engine(storage)
    engine.running = True
    engine.settings.animations = False
    engine.apply_settings()
    engine.push_view(CardEditorView(engine, CardLibrary(root)))
    author = Author(engine)
    author.frames()
    return author


def saved(root: Path, card_id: str) -> dict:
    return json.loads(next(root.rglob(f"{card_id}.json")).read_text(encoding="utf-8"))


def test_create_card_from_scratch(author, root):
    author.press("+ Новая карта")
    assert not author.view.save_button.enabled  # без названия сохранить нельзя
    author.type("Кровавый рывок")
    author.tap("cost")
    author.type("2")
    author.tap("0.0.amount")
    author.type("9")
    author.pick("0.condition", "Есть статус")
    author.tap("0.add")
    author.pick("0.1.type", "Добрать карты")
    author.tap("pool.assassin")
    author.tap("pool.neutrals")
    author.press("Сохранить")
    assert saved(root, "krovavyy_ryvok") == {
        "id": "krovavyy_ryvok",
        "name": "Кровавый рывок",
        "type": "attack",
        "cost": 2,
        "pools": ["assassin", "neutrals"],
        "effects": [
            {
                "trigger": "on_play",
                "condition": {"has_status": "bleed", "on": "target"},
                "actions": [
                    {"type": "deal_damage", "target": {"selector": "target"}, "amount": 9, "damage_type": "physical"},
                    {"type": "draw", "count": 1},
                ],
            }
        ],
    }
    assert not author.view.is_dirty and author.view.message.startswith("Записана")


def test_edit_name_cost_effect_and_pool(author, root):
    author.tap("card.warrior_sword")
    author.fill("name", "Меч короля")
    author.tap("cost")
    author.type("3")
    author.pick("0.0.damage_type", "Святой")
    author.pick("0.0.bonus", "Ничего")
    author.tap("pool.warrior")
    author.tap("pool.paladin")
    author.key(pygame.K_s, pygame.KMOD_CTRL)
    card = saved(root, "warrior_sword")  # id прежний, хотя название другое
    assert (card["name"], card["cost"], card["pools"]) == ("Меч короля", 3, ["paladin"])
    assert card["effects"][0]["actions"] == [{"type": "deal_damage", "target": {"selector": "target"}, "amount": 10, "damage_type": "holy"}]
    assert next(root.rglob("warrior_sword.json")).parent == root / "heroes" / "paladin" / "cards"


def test_unsaved_changes_are_not_lost_silently(author):
    author.tap("card.warrior_sword")
    author.tap("pool.paladin")
    author.tap("card.warrior_helm")
    assert author.view.modal and author.card.id == "warrior_sword"
    author.press("Вернуться")
    assert author.card.pools == ["paladin", "warrior"]

    pygame.event.post(pygame.event.Event(pygame.QUIT))  # крестик окна
    author.frames()
    assert author.engine.running and author.view.modal
    author.press("Сохранить")
    assert not author.engine.running
    assert author.view.library.cards["warrior_sword"].pools == ["paladin", "warrior"]


def test_revert_copy_and_delete(author, root):
    author.tap("card.warrior_sword")
    author.tap("0.0.×")
    assert author.view.report.errors
    author.press("Отменить правки")
    assert author.card.effects[0]["actions"]
    author.press("Копия")
    assert author.card.name == "Меч воина 2" and author.view.is_dirty
    author.press("Сохранить")
    assert saved(root, "mech_voina_2")["cost"] == 1
    author.press("Удалить")
    author.press("Оставить")
    author.press("Удалить")
    author.press("Удалить")
    assert not list(root.rglob("mech_voina_2.json")) and list(root.rglob("warrior_sword.json"))


def test_new_owner_with_enter(author, root):
    author.tap("card.warrior_sword")
    author.press("+ Новый владелец")
    author.type("Лесной тролль")
    author.key(pygame.K_SPACE)  # пробел в поле ввода — буква, а не «Создать»
    assert author.view.modal
    author.key(pygame.K_RETURN)
    assert author.view.modal is None
    assert (root / "heroes" / "lesnoy_troll" / "lesnoy_troll_main.json").exists()
    assert "lesnoy_troll" in author.card.pools


def test_filter_and_search(author):
    author.pick("filter", "Кристальный дракон")
    assert author.view._shown_cards() == []
    author.press("+ Новая карта")
    assert author.card.pools == ["crystal_dragon"]  # новая карта сразу в выбранном пуле
    author.pick("filter", "Воин")
    author.fill("search", "щит")
    assert [card.id for card in author.view._shown_cards()] == ["warrior_shield_bash", "warrior_shield"]


def test_number_field_refuses_nonsense(author):
    author.tap("card.warrior_sword")
    author.fill("cost", "77")  # предел — 10, поэтому вторая цифра уже не принята
    field = next(widget for widget in author.view.form_panel.children if widget.key == "cost")
    assert field.invalid and author.card.cost == 7
    author.tap("name")
    assert field.value == "7" and not field.invalid
    author.fill("0.0.amount", "1% max_hp")
    assert author.card.effects[0]["actions"][0]["amount"] == "1% max_hp"


@pytest.mark.parametrize("kind", words.ACTIONS)
def test_every_action_has_fields(author, kind):
    author.tap("card.warrior_swordmaster")
    author.pick("0.0.type", words.ACTIONS[kind].label)
    keys = {widget.key for widget in author.view.form_panel.children}
    assert {f"0.0.{param.name}" for param in words.ACTIONS[kind].params} <= keys
    assert author.card.effects[0]["actions"][0]["type"] == kind


def test_reorder_and_extra_block(author):
    author.tap("card.warrior_helm")
    author.tap("0.0.↓")
    assert [action["type"] for action in author.card.effects[0]["actions"]] == ["draw", "gain_block"]
    author.tap("add_block")
    author.pick("1.trigger", "Начало хода")
    assert author.card.effects[1]["trigger"] == "on_turn_start"
    author.tap("0.remove")
    assert len(author.card.effects) == 1


def test_complex_condition_is_kept(author, root):
    path = next(root.rglob("warrior_sword.json"))
    card = json.loads(path.read_text(encoding="utf-8"))
    condition = {"any": [{"has_tag": "undead", "on": "target"}, {"is_crit": True}]}
    card["effects"][0]["condition"] = condition
    path.write_text(json.dumps(card), encoding="utf-8")
    author.view.library.reload()
    author.tap("card.warrior_sword")
    author.tap("pool.paladin")
    author.press("Сохранить")
    assert saved(root, "warrior_sword")["effects"][0]["condition"] == condition


def test_save_failure_is_shown(author, monkeypatch):
    author.tap("card.warrior_sword")
    author.tap("pool.paladin")

    def refuse(card):
        raise PermissionError(13, "Отказано в доступе", "data")

    monkeypatch.setattr(author.view.library, "save", refuse)
    author.press("Сохранить")
    assert author.view.modal.title == "Карта не сохранена" and author.view.is_dirty


def test_clipboard_works_in_russian_layout(author, monkeypatch):
    buffer = {}
    monkeypatch.setattr(pygame.scrap, "put_text", lambda text: buffer.update(text=text))
    monkeypatch.setattr(pygame.scrap, "get_text", lambda: buffer["text"])
    author.tap("card.warrior_sword")
    author.tap("name")
    for letter, scancode in (("ф", pygame.KSCAN_A), ("с", pygame.KSCAN_C), ("м", pygame.KSCAN_V), ("м", pygame.KSCAN_V)):
        author._post(pygame.KEYDOWN, key=ord(letter), mod=pygame.KMOD_CTRL, scancode=scancode)
        author._post(pygame.KEYUP, key=ord(letter), mod=pygame.KMOD_CTRL)
    assert author.card.name == "Меч воинаМеч воина"


@pytest.mark.parametrize("kind", words.ACTIONS)
def test_fields_do_not_overlap(author, kind):
    author.tap("card.warrior_swordmaster")
    author.card.effects[0]["actions"] = [words.new_action("roll"), words.new_action(kind)]
    author.view._rebuild_form()
    fields = [widget.rect for widget in author.view.form_panel.children if widget.focusable]
    for index, rect in enumerate(fields):
        assert rect.right <= author.view.form_panel.viewport.width
        assert rect.collidelist(fields[index + 1 :]) == -1
        assert all(abs(rect.x - other.right) >= 6 for other in fields if other.y == rect.y and other is not rect)
