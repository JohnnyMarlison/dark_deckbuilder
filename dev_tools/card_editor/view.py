"""Экран редактора: список карт, форма, предпросмотр и пулы."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy

from core.cards import vocabulary as words
from core.cards.card import Card
from core.cards.describe import describe
from core.cards.validator import Report, validate
from core.data_loader.card_library import OWNER_KINDS, CardLibrary, free_id
from dev_tools.card_editor.form import CardForm
from engine import theme
from engine.input_manager import InputKind
from engine.ui_forms import CheckBox, Dropdown, ListRow, TextField
from engine.ui_widgets import Button, Choice, Label, ScrollPanel, Widget
from views.base_view import View
from visuals.cards.card_face import CARD_SIZE, draw_card

_TOP, _BOTTOM = 116, 1040
_LIST_X, _LIST_WIDTH = 40, 390
_FORM_X, _FORM_WIDTH = 446, 890
_SIDE_X, _SIDE_WIDTH = 1352, 528
_POOLS_TOP = _TOP + CARD_SIZE[1] + 62
_ALL, _NOWHERE = "", "?"  # значения фильтра
_NEW_OWNER_KINDS = (("hero", "Герой"), ("mob", "Моб"), ("elite", "Элита"), ("boss", "Босс"))


class CardEditorView(View):
    def __init__(self, engine, library: CardLibrary):
        super().__init__(engine)
        self.library = library
        self.card = Card()
        self.is_new = True
        self.report = Report()
        self.message = ""  # чем закончилось последнее действие
        self._text = ""
        self._saved: dict = {}
        self._filter, self._query = _ALL, ""
        self._build()
        shown = self._shown_cards()
        if shown:
            self._load(shown[0])
        else:
            self._start_new()
        if library.problems:
            self.ask("Часть данных не прочитана", "\n".join(library.problems[:5]), [("Понятно", None, True)])

    # --- постоянная часть экрана ---

    def _build(self) -> None:
        self.owner_filter = Dropdown((_LIST_X, _TOP, _LIST_WIDTH, 48), [], _ALL, self._set_filter, self.open_options)
        self.search = TextField((_LIST_X, _TOP + 58, _LIST_WIDTH, 48), "", self._set_query, placeholder="Поиск по названию")
        self.owner_filter.key, self.search.key = "filter", "search"
        self.card_list = ScrollPanel((_LIST_X, _TOP + 118, _LIST_WIDTH, _BOTTOM - _TOP - 118 - 72), [], 0)
        self.form_panel = ScrollPanel((_FORM_X, _TOP, _FORM_WIDTH, _BOTTOM - _TOP), [], 0)
        self.pool_panel = ScrollPanel((_SIDE_X, _POOLS_TOP, _SIDE_WIDTH, _BOTTOM - _POOLS_TOP), [], 0)

        self.save_button = Button((0, 30, 220, 60), "Сохранить", self.save, primary=True)
        self.revert_button = Button((0, 30, 270, 60), "Отменить правки", self._revert)
        self.copy_button = Button((0, 30, 170, 60), "Копия", lambda: self._leave(self._copy))
        self.delete_button = Button((0, 30, 180, 60), "Удалить", self._ask_delete)
        right = _SIDE_X + _SIDE_WIDTH
        for button in (self.save_button, self.revert_button, self.copy_button, self.delete_button):
            button.rect.right = right
            right = button.rect.x - 14

        self.ui.widgets = [
            self.owner_filter,
            self.search,
            self.card_list,
            Button((_LIST_X, _BOTTOM - 60, _LIST_WIDTH, 60), "+ Новая карта", lambda: self._leave(self._start_new)),
            self.form_panel,
            self.pool_panel,
            Button((_SIDE_X + _SIDE_WIDTH - 250, _POOLS_TOP - 52, 250, 44), "+ Новый владелец", self._ask_owner),
            self.delete_button,
            self.copy_button,
            self.revert_button,
            self.save_button,
        ]

    # --- карта на экране ---

    @property
    def is_dirty(self) -> bool:
        return self.card.to_dict() != self._saved

    def _show(self, card: Card, *, is_new: bool) -> None:
        self.card, self.is_new = card, is_new
        self._saved = card.to_dict()
        self.form_panel.scroll_to(0, instant=True)
        self._rebuild_form()
        self._refresh_list()
        self._refresh_pools()
        self._check()

    def _load(self, card: Card) -> None:
        self.message = ""
        self._show(deepcopy(card), is_new=False)

    def _start_new(self) -> None:
        """Новая карта сразу попадает в пул, который выбран в списке слева."""
        self.message = ""
        pools = [self._filter] if self._filter in self.library.owners else []
        effects = [{"trigger": "on_play", "actions": [words.new_action("deal_damage")]}]
        self._show(Card(pools=pools, effects=effects), is_new=True)
        self.ui.focus_on("name")

    def _copy(self) -> None:
        card = deepcopy(self.card)
        card.name = f"{card.name} 2"[:40]
        self.message = "Это копия: сохраните её, чтобы она попала в игру"
        self._show(card, is_new=True)
        self._saved = {}  # копия ещё нигде не записана
        self._check()

    def _revert(self) -> None:
        if self.is_new:
            self._start_new()
        else:
            self._load(self.library.cards[self.card.id])

    def _check(self) -> None:
        """Вызывается после каждой правки."""
        if self.is_new:
            self.card.id = free_id(self.card.name, self.library.cards)
            self._saved["id"] = self.card.id
        self._text = describe(self.card, self.library)
        self.report = validate(self.card, self.library)
        self.save_button.enabled = not self.report.errors and (self.is_new or self.is_dirty)
        self.revert_button.enabled = self.is_dirty
        self.delete_button.enabled = self.copy_button.enabled = not self.is_new

    def _edited(self) -> None:
        self.message = ""
        self._check()

    def _rebuild_form(self, reveal: str = "") -> None:
        focus = self.ui.focus_key
        form = CardForm(self.card, self.library, self.form_panel.viewport.width, on_change=self._edited,
                        on_rebuild=self._rebuild_form, open_options=self.open_options)  # fmt: skip
        self.form_panel.set_content(form.widgets, form.height)
        self.ui.focus_on(focus)
        target = next((widget for widget in form.widgets if reveal and widget.key == reveal), None)
        if target:
            self.form_panel.reveal(target)

    # --- список карт ---

    def _set_filter(self, value: str) -> None:
        self._filter = value
        self.card_list.scroll_to(0, instant=True)
        self._refresh_list()

    def _set_query(self, value: str) -> None:
        self._query = value
        self.card_list.scroll_to(0, instant=True)
        self._refresh_list()

    def _shown_cards(self) -> list[Card]:
        query = self._query.strip().lower()
        found = [
            card
            for card in self.library.cards.values()
            if (self._filter == _ALL or self._filter in card.pools or (self._filter == _NOWHERE and not card.pools))
            and (query in card.name.lower() or query in card.id)
        ]
        return sorted(found, key=lambda card: card.name.lower())

    def _refresh_list(self) -> None:
        cards = self.library.cards.values()
        options = [(_ALL, f"Все карты ({len(cards)})"), (_NOWHERE, f"Ни в одном пуле ({sum(not card.pools for card in cards)})")]
        options += [
            (owner.id, f"{owner.name} ({sum(owner.id in card.pools for card in cards)})") for owner in self.library.owners.values()
        ]
        self.owner_filter.options = options
        rows: list[Widget] = []
        width = self.card_list.viewport.width - 16
        for card in self._shown_cards():
            chosen = not self.is_new and card.id == self.card.id
            row = ListRow((0, len(rows) * 46, width, 44), card.name, chosen, self._opener(card.id), note=str(card.cost))
            row.key = f"card.{card.id}"
            rows.append(row)
        height = len(rows) * 46
        if not rows:
            rows.append(Label((width // 2, 40), "Карт не найдено", 26, theme.ASH, align="center"))
        self.card_list.set_content(rows, height)

    def _opener(self, card_id: str) -> Callable[[], None]:
        def run() -> None:
            if self.is_new or card_id != self.card.id:
                self._leave(lambda: self._load(self.library.cards[card_id]))

        return run

    # --- пулы ---

    def _refresh_pools(self) -> None:
        widgets: list[Widget] = []
        column = (self.pool_panel.viewport.width - 24) // 2
        y = 4
        for kind, title in OWNER_KINDS.items():
            owners = [owner for owner in self.library.owners.values() if owner.kind == kind]
            if not owners:
                continue
            widgets.append(Label((8, y + 14), title, 22, theme.GOLD))
            y += 28
            taken = 0  # сколько из двух столбцов занято в строке
            for owner in owners:
                need = 1 if theme.text_width(owner.name, CheckBox.SIZE) + 50 <= column else 2
                if taken + need > 2:
                    y, taken = y + 36, 0
                place = (8 + taken * column, y, need * column - 8, 36)
                box = CheckBox(place, owner.name, owner.id in self.card.pools, self._pool_switch(owner.id))
                box.key = f"pool.{owner.id}"
                widgets.append(box)
                taken += need
            y += 40
        self.pool_panel.set_content(widgets, y)

    def _pool_switch(self, owner_id: str) -> Callable[[bool], None]:
        def run(inside: bool) -> None:
            pools = [pool for pool in self.card.pools if pool != owner_id]
            self.card.pools = self.library.sorted_pools([*pools, owner_id] if inside else pools)
            self._edited()

        return run

    def _ask_owner(self) -> None:
        chosen = {"name": "", "kind": "hero"}
        name = TextField((0, 24, 660, 56), "", lambda value: chosen.update(name=value), placeholder="Имя", max_length=30)
        name.key = "owner_name"
        kind = Choice((0, 100, 660, 56), _NEW_OWNER_KINDS, "hero", lambda value: chosen.update(kind=value))

        def create() -> None:
            title = chosen["name"].strip()
            if not title:
                self.message = "Владелец не создан: нужно имя"
                return
            try:
                owner = self.library.add_owner(title, chosen["kind"])
            except OSError as error:
                self._show_failure("Владелец не создан", error)
                return
            self.card.pools = self.library.sorted_pools([*self.card.pools, owner.id])
            self._refresh_pools()
            self._refresh_list()
            self._edited()
            self.message = f"Добавлен владелец «{owner.name}»"

        self.ask("Новый владелец", "Герой или враг, у которого будет свой пул карт", [("Создать", create, True), ("Отмена", None, False)],
                 body=[name, kind], body_height=150)  # fmt: skip

    # --- файлы ---

    def _show_failure(self, title: str, error: OSError) -> None:
        self.ask(title, f"{error.strerror or error}\n{error.filename or self.library.root}", [("Понятно", None, True)])

    def save(self) -> bool:
        if self.report.errors:
            return False
        self.card.name = self.card.name.strip()
        try:
            path = self.library.save(self.card)
        except OSError as error:
            self._show_failure("Карта не сохранена", error)
            return False
        self._saved = self.card.to_dict()
        self.is_new = False
        self._refresh_list()
        self._check()
        self.message = f"Записана в папку {path.rpartition('/')[0]}"
        self.engine.audio.play("ui_click")
        return True

    def _ask_delete(self) -> None:
        users = [card.name for card in self.library.users_of(self.card.id)]
        warning = f"\nЕё добавляют в бою: {', '.join(users[:5])}. Эти карты придётся исправить." if users else ""
        self.ask("Удалить карту?", f"«{self.library.cards[self.card.id].name}» исчезнет из всех пулов.{warning}",
                 [("Удалить", self._delete, True), ("Оставить", None, False)])  # fmt: skip

    def _delete(self) -> None:
        name = self.library.cards[self.card.id].name
        try:
            self.library.delete(self.card.id)
        except OSError as error:
            self._show_failure("Карта не удалена", error)
            return
        shown = self._shown_cards()
        if shown:
            self._load(shown[0])
        else:
            self._start_new()
        self.message = f"Удалена карта «{name}»"

    def _leave(self, then: Callable[[], None]) -> None:
        """Уходит с карты, но сначала спрашивает про несохранённые правки."""
        if not self.is_dirty:
            then()
            return

        def save_and_go() -> None:
            if self.save():
                then()

        name = self.card.name.strip() or "Без названия"
        if self.report.errors:
            self.ask("Есть несохранённые правки", f"Карту «{name}» пока нельзя сохранить: {self.report.errors[0]}.",
                     [("Не сохранять", then, False), ("Вернуться", None, True)])  # fmt: skip
        else:
            self.ask("Есть несохранённые правки", f"Сохранить карту «{name}»?",
                     [("Сохранить", save_and_go, True), ("Не сохранять", then, False), ("Вернуться", None, False)])  # fmt: skip

    # --- экран ---

    def on_quit(self):
        if not self.modal:
            self.popup = None
            self._leave(self.engine.quit)

    def on_back(self):
        if self.is_dirty:
            self.on_quit()
        else:
            self.ask("Выход", "Закрыть редактор?", [("Закрыть", self.engine.quit, True), ("Остаться", None, False)])

    def handle(self, event):
        if event.kind is InputKind.KEY and event.ctrl and not self.modal and not self.popup:
            if event.text == "s" and self.save_button.enabled:
                self.save()
                return
            if event.text == "n":
                self._leave(self._start_new)
                return
        super().handle(event)

    def draw_scene(self, surface):
        surface.fill(theme.OBSIDIAN)
        theme.draw_text(surface, "Редактор карт", (_LIST_X, 60), 56, theme.GOLD_BRIGHT, theme.TITLE)
        draw_card(surface, (_SIDE_X, _TOP), self.card.name, self.card.type, self.card.cost, self._text)
        self._draw_state(surface)
        theme.draw_text(surface, "В чьих пулах", (_SIDE_X, _POOLS_TOP - 30), 34, theme.GOLD_BRIGHT, theme.TITLE)

    def _draw_state(self, surface) -> None:
        """Справа от карты: id, состояние и что мешает её сохранить."""
        x, y = _SIDE_X + CARD_SIZE[0] + 20, _TOP + 6
        width = _SIDE_WIDTH - CARD_SIZE[0] - 20
        if self.report.errors:
            head, ink = "Нельзя сохранить", theme.EMBER
        elif self.is_new:
            head, ink = "Новая карта", theme.GOLD_BRIGHT
        elif self.is_dirty:
            head, ink = "Есть правки", theme.GOLD_BRIGHT
        else:
            head, ink = "Сохранена", theme.PARCHMENT
        lines = [(head, 28, ink), (f"id: {self.card.id}", 20, theme.ASH)]
        lines += [(f"• {problem}", 22, theme.EMBER) for problem in self.report.errors[:5]]
        lines += [(f"• {problem}", 22, theme.ASH) for problem in self.report.warnings]
        if self.message:
            lines.append((self.message, 22, theme.PARCHMENT))
        bottom = _TOP + CARD_SIZE[1]
        for string, size, color in lines:
            image = theme.text(string, size, color, theme.BODY, width, centered=False)
            if y + image.get_height() > bottom:
                break
            surface.blit(image, (x, y))
            y += image.get_height() + 8
