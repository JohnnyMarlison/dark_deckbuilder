"""Форма карты: поля, эффекты и их параметры.

Набор полей берётся из core/effects/vocabulary.py, поэтому новое действие
появляется в редакторе само, как только его описали в словаре.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pygame

from core.cards.card import Card
from core.cards.validator import MAX_COST, MAX_NAME
from core.data_loader.card_library import CardLibrary
from core.effects import vocabulary as words
from core.effects.formula import is_amount
from engine import theme
from engine.ui_forms import CheckBox, Dropdown, NumberField, TextField
from engine.ui_widgets import Button, Label, Widget

_LEFT = 24
_GAP = 16
_CAPTION = 21  # кегль подписи над полем
_FIELD = 48  # высота поля
_ROW = 92  # подпись, поле и отступ снизу
_PLATE_PAD = 18
_NO_CONDITION, _CUSTOM_CONDITION = "", "custom"
_HIDDEN = {"limit": "лимит", "priority": "приоритет", "target": "общая цель"}


class _Plate(Widget):
    """Подложка под одним действием."""

    def draw(self, surface, origin=(0, 0)):
        surface.blit(theme.plate(self.rect.size, theme.SLATE_LIGHT, theme.SLATE, theme.GOLD_DARK, 10), self.rect.move(origin))


def _whole(value: Any, fallback: int) -> int:
    return value if type(value) is int else fallback


class CardForm:
    """Собирает виджеты карты сверху вниз.

    on_change — изменилось значение, on_rebuild — изменился набор полей и форму
    нужно собрать заново; ей передаётся имя виджета, который должен быть виден.
    """

    def __init__(self, card: Card, library: CardLibrary, width: int, *, on_change: Callable[[], None],
                 on_rebuild: Callable[[str], None], open_options: Callable[[Dropdown], None]):  # fmt: skip
        self.card, self.library = card, library
        self.widgets: list[Widget] = []
        self._on_change, self._on_rebuild, self._open = on_change, on_rebuild, open_options
        self._start = self._x = _LEFT
        self._end = width - _LEFT
        self._y = 12
        self._row_used = False
        self._main_fields()
        for number, block in enumerate(card.effects):
            self._block(number, block)
        self._add(Button((_LEFT, self._y, 400, 52), "+ Эффект с другим событием", self._add_block), "add_block")
        self.height = self._y + 72

    # --- раскладка ---

    def _add(self, widget: Widget, key: str = "") -> Widget:
        widget.key = key
        self.widgets.append(widget)
        return widget

    def _new_row(self) -> None:
        if self._row_used:
            self._y += _ROW
        self._x, self._row_used = self._start, False

    def _place(self, width: int, caption: str = "") -> pygame.Rect:
        """Место под поле с подписью; если в строке тесно, переходит на следующую."""
        width = max(width, theme.text_width(caption, _CAPTION) + 4)
        if self._row_used and self._x + width > self._end:
            self._new_row()
        rect = pygame.Rect(self._x, self._y + 28, width, _FIELD)
        if caption:
            self._add(Label((self._x + 2, self._y + 14), caption, _CAPTION, theme.ASH))
        self._x += width + _GAP
        self._row_used = True
        return rect

    def _dropdown(self, width: int, caption: str, options, value, on_pick: Callable[[Any], None], key: str) -> None:
        longest = max((theme.text_width(label, 26) for _, label in options), default=0)
        width = min(max(width, longest + 54), 380)
        self._add(Dropdown(self._place(width, caption), options, value, on_pick, self._open), key)

    # --- карта ---

    def _set(self, name: str) -> Callable[[Any], None]:
        def put(value: Any) -> None:
            setattr(self.card, name, value)
            self._on_change()

        return put

    def _main_fields(self) -> None:
        card = self.card
        self._add(TextField(self._place(400, "Название"), card.name, self._set("name"), placeholder="Например, Меч воина",
                            max_length=MAX_NAME), "name")  # fmt: skip
        self._add(NumberField(self._place(170, "Стоимость"), _whole(card.cost, 0), self._set("cost"), maximum=MAX_COST), "cost")
        self._dropdown(200, "Тип", words.CARD_TYPES, card.type, self._set("type"), "type")
        self._new_row()
        self._add(NumberField(self._place(240, "Раз за ход (0 — без лимита)"), _whole(card.per_turn, 0),
                              self._set("per_turn"), maximum=99), "per_turn")  # fmt: skip
        self._add(CheckBox(self._place(420), "Сжигается после розыгрыша", bool(card.exhaust), self._set("exhaust")), "exhaust")
        self._new_row()
        self._add(TextField(self._place(self._end - _LEFT, "Свой текст карты (пусто — текст составит редактор)"), card.description,
                            self._set("description"), placeholder="Составляется из эффектов", max_length=300), "description")  # fmt: skip
        self._new_row()

    # --- блок эффекта ---

    def _add_block(self) -> None:
        self.card.effects.append({"trigger": "on_play", "actions": [words.new_action("gain_block")]})
        number = len(self.card.effects) - 1
        self._changed_shape(f"{number}.add")

    def _changed_shape(self, reveal: str = "") -> None:
        self._on_change()
        self._on_rebuild(reveal)

    def _block(self, number: int, block: dict) -> None:
        self._y += 8
        title = "Эффект" if len(self.card.effects) == 1 else f"Эффект {number + 1}"
        self._add(Label((_LEFT, self._y + 22), title, 34, theme.GOLD_BRIGHT, theme.TITLE))
        hidden = [label for key, label in _HIDDEN.items() if key in block]
        if hidden:
            self._add(Label((_LEFT + 170, self._y + 24), f"в файле также заданы: {', '.join(hidden)}", 22, theme.ASH))
        if len(self.card.effects) > 1:

            def remove() -> None:
                del self.card.effects[number]
                self._changed_shape()

            self._add(Button((self._end - 190, self._y, 190, 44), "Убрать эффект", remove), f"{number}.remove")
        self._y += 48
        self._dropdown(330, "Когда срабатывает", words.TRIGGERS, block.get("trigger"), self._writer(block, "trigger"), f"{number}.trigger")
        self._condition(number, block)
        self._new_row()
        for index in range(len(block["actions"])):
            self._action(number, block, index)

        def add_action() -> None:
            block["actions"].append(words.new_action("deal_damage"))
            self._changed_shape(f"{number}.{len(block['actions']) - 1}.type")

        self._add(Button((_LEFT, self._y, 260, 48), "+ Действие", add_action), f"{number}.add")
        self._y += 72

    def _writer(self, data: dict, name: str) -> Callable[[Any], None]:
        def put(value: Any) -> None:
            data[name] = value
            self._on_change()

        return put

    def _condition(self, number: int, block: dict) -> None:
        condition = block.get("condition")
        kind = words.condition_kind(condition) if isinstance(condition, dict) else None
        options = [(_NO_CONDITION, "Без условия"), *((name, spec.label) for name, spec in words.CONDITIONS.items())]
        if condition is None:
            chosen = _NO_CONDITION
        elif kind is None:
            chosen = _CUSTOM_CONDITION
            options.append((_CUSTOM_CONDITION, "Составное, из файла"))
        else:
            chosen = kind

        def pick(value: str) -> None:
            if value == _NO_CONDITION:
                block.pop("condition", None)
            elif value != _CUSTOM_CONDITION:
                block["condition"] = words.new_condition(value)
            self._changed_shape()

        self._dropdown(360, "При условии", options, chosen, pick, f"{number}.condition")
        if kind and any(param.kind != "always" for param in words.CONDITIONS[kind].params):
            self._new_row()
            for param in words.CONDITIONS[kind].params:
                self._param(condition, param, f"{number}.condition.{param.name}")

    # --- действие ---

    def _action(self, number: int, block: dict, index: int) -> None:
        actions, action = block["actions"], block["actions"][index]
        spec = words.ACTIONS.get(action.get("type"))
        key = f"{number}.{index}"
        plate = self._add(_Plate((_LEFT, self._y, self._end - _LEFT, 0)))
        full_end = self._end
        self._start = self._x = _LEFT + _PLATE_PAD
        self._end -= _PLATE_PAD
        self._y += 8

        def change_type(kind: str) -> None:
            fresh = words.new_action(kind)
            if "target" in fresh and isinstance(action.get("target"), dict):
                fresh["target"] = action["target"]
            for param in words.ACTIONS[kind].params:  # «сколько» и «статус» переживают смену действия
                old = spec.param(param.name) if spec else None
                if old and old.kind == param.kind and param.name in action:
                    fresh[param.name] = action[param.name]
            actions[index] = fresh
            self._changed_shape(f"{key}.type")

        labels = [(name, item.label) for name, item in words.ACTIONS.items()]
        self._dropdown(280, "Действие", labels, action.get("type"), change_type, f"{key}.type")
        if spec and spec.target:
            self._target(block, action, spec, key)
        self._action_buttons(actions, index, key)
        self._new_row()
        for param in spec.params if spec else ():
            self._param(action, param, f"{key}.{param.name}")
        rolled = any(earlier.get("type") == "roll" for earlier in actions[:index])
        if rolled or "on_success" in action:
            flag = words.Param("on_success", "Только при удаче", "flag", False, optional=True)
            self._param(action, flag, f"{key}.on_success")
        self._new_row()
        self._start = self._x = _LEFT
        self._end = full_end
        plate.rect.height = self._y - plate.rect.y
        self._y += 14

    def _target(self, block: dict, action: dict, spec: words.ActionSpec, key: str) -> None:
        own = action.get("target") or block.get("target")
        selector = own.get("selector") if isinstance(own, dict) else None

        def pick(value: str) -> None:
            action["target"] = {**(own if isinstance(own, dict) else {}), "selector": value}
            self._on_change()

        self._dropdown(270, "На кого", words.CREATURES, selector or spec.target, pick, f"{key}.target")

    def _action_buttons(self, actions: list[dict], index: int, key: str) -> None:
        def move(step: int) -> Callable[[], None]:
            def run() -> None:
                actions[index], actions[index + step] = actions[index + step], actions[index]
                self._changed_shape(f"{key.split('.')[0]}.{index + step}.type")

            return run

        def remove() -> None:
            del actions[index]
            self._changed_shape()

        x, y = self._end - 3 * 44 - 2 * 6, self._y + 30
        buttons = (("↑", move(-1), index > 0), ("↓", move(1), index < len(actions) - 1), ("×", remove, True))
        for offset, (sign, action, enabled) in enumerate(buttons):
            self._add(Button((x + offset * 50, y, 44, 44), sign, action, enabled=enabled, size=32), f"{key}.{sign}")

    # --- один параметр ---

    def _param(self, data: dict, param: words.Param, key: str) -> None:
        value = data.get(param.name, param.default)
        library = self.library

        def put(new: Any) -> None:
            if param.optional and new == param.default:
                data.pop(param.name, None)
            else:
                data[param.name] = new
            self._on_change()

        def number(shown: int, write: Callable[[Any], None], **options) -> None:
            field = NumberField(self._place(180, param.label), shown, write, minimum=param.minimum, maximum=param.maximum, **options)
            self._add(field, key)

        kind = param.kind
        if kind == "int":
            number(_whole(value, param.default), put)
        elif kind == "amount":
            number(value if is_amount(value) else param.default, put, formula=is_amount)
        elif kind == "chance":
            number(round(value * 100) if type(value) in (int, float) else param.minimum, lambda new: put(new / 100))
        elif kind == "compare":
            last = str(value).split()[-1] if str(value).split() else ""
            number(int(last) if last.isdecimal() else param.minimum, lambda new: put(f"{param.prefix} {new}"))
        elif kind == "flag":
            width = 60 + theme.text_width(param.label, 26)
            self._add(CheckBox(self._place(width), param.label, bool(value), put), key)
        elif kind == "text":
            self._add(TextField(self._place(280, param.label), str(value), put, placeholder="латиницей", max_length=40), key)
        elif kind == "bonus":
            self._bonus(data, param, key)
        elif kind != "always":
            options = param.options
            if kind in ("status", "removable_status"):
                options = tuple((status.id, status.name) for status in library.statuses.values())
                if kind == "removable_status":
                    options = words.CLEANSE + options
            elif kind == "tag":
                options = tuple(library.tags.items())
            elif kind == "card":
                options = tuple(sorted(((card.id, card.name) for card in library.cards.values()), key=lambda item: item[1]))
            self._dropdown(260, param.label, options, value, put, key)

    def _bonus(self, data: dict, param: words.Param, key: str) -> None:
        """Прибавка к урону от характеристики: чья и какая её доля."""
        bonus = data.get(param.name)
        bonus = bonus if isinstance(bonus, dict) else None

        def pick(stat: str | None) -> None:
            if stat is None:
                data.pop(param.name, None)
            else:
                data[param.name] = {"stat": stat, "mult": bonus.get("mult", 1.0) if bonus else 1.0}
            self._changed_shape()

        self._dropdown(260, param.label, ((None, "Ничего"), *param.options), bonus and bonus.get("stat"), pick, key)
        if bonus:
            mult = bonus.get("mult", 1.0)

            def put_share(new: int) -> None:
                bonus["mult"] = new / 100
                self._on_change()

            share = round(mult * 100) if type(mult) in (int, float) else 100
            self._add(NumberField(self._place(180, "Какая доля, %"), share, put_share, minimum=1, maximum=1000), f"{key}.mult")
