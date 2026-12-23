"""Полигон: бой воина с выбранным врагом в любой локации.

Здесь проверяют карты, статусы, правила локаций и анимации, пока настоящего экрана боя нет.
"""

from __future__ import annotations

from collections import deque
from functools import lru_cache

import pygame

from core.cards.describe import describe
from core.combat.battle import Battle
from core.combat.events import Event
from core.data_loader.game_data import GameData
from core.entities.creature import CardCopy, Creature
from dev_tools.battle_sandbox import opponents
from dev_tools.battle_sandbox.journal import line_of
from engine import theme
from engine.input_manager import InputEvent, InputKind
from engine.ui_forms import Dropdown
from engine.ui_widgets import Button, Widget
from views.base_view import View
from visuals.battle.stage import BattleStage
from visuals.cards.card_face import CARD_SIZE, draw_card

_HERO = "warrior"
_TOP = 24
_PEEK = 232  # видимая часть карты в руке, пока на неё не навели указатель
_REASONS = {
    "turn": "Сейчас ход противника",
    "forbidden": "Статус запрещает карты этого типа",
    "limit": "Эту карту уже сыграли в этом ходу",
    "stamina": "Не хватает стамины",
}


def missing_in(data: GameData) -> list[str]:
    """Чего не хватает в данных, чтобы провести бой."""
    missing = [f"существо «{key}»" for key in (_HERO, *opponents.IDS) if key not in data.creatures]
    if not data.locations:
        missing.append("хотя бы одна локация")
    if not any(_HERO in card.pools for card in data.cards.values()):
        missing.append("карты воина")
    return missing


@lru_cache(maxsize=64)
def _face(name: str, kind: str, cost: int, text: str) -> pygame.Surface:
    image = pygame.Surface(CARD_SIZE, pygame.SRCALPHA)
    draw_card(image, (0, 0), name, kind, cost, text)
    return image


class HandCard(Widget):
    """Карта в руке: под указателем поднимается целиком."""

    focusable = True

    def __init__(self, x: int, view: SandboxView, copy: CardCopy):
        super().__init__((x, 1080 - _PEEK, *CARD_SIZE))
        self.view, self.copy = view, copy
        self.width = CARD_SIZE[0]  # сколько не закрыто следующей картой
        self.key = f"card{id(copy)}"
        self._lift = 0.0

    def hit(self, event: InputEvent) -> bool:
        """До самого низа экрана: поднявшись, карта не должна уходить из-под указателя."""
        return 0 <= event.pos[0] - self.rect.x < self.width and event.pos[1] >= self.rect.y

    @property
    def raised(self) -> bool:
        return self.hovered or self.focused

    def handle(self, event: InputEvent) -> bool:
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = True
            return True
        elif event.kind is InputKind.UP:
            clicked, self.pressed = self.pressed and self.hit(event), False
            if clicked:
                self.activate()
                return True
        elif event.kind is InputKind.CANCEL:
            self.hovered = self.pressed = False
        return False

    def activate(self) -> None:
        self.play_sound("ui_click")
        self.view.play(self.copy)

    def update(self, dt: float) -> None:
        goal = 1.0 if self.raised else 0.0
        self._lift += (goal - self._lift) * min(1.0, dt * 16) if self.animations else goal - self._lift
        self.rect.y = round(1080 - _PEEK - (CARD_SIZE[1] - _PEEK + 14) * self._lift)

    def draw(self, surface: pygame.Surface, origin=(0, 0)) -> None:
        if not self.raised:  # поднятую карту экран рисует последней, поверх соседних
            self.draw_face(surface)

    def draw_face(self, surface: pygame.Surface) -> None:
        battle, card = self.view.battle, self.copy.card
        image = _face(card.name, card.type, battle.cost_of(self.view.hero, self.copy), describe(card, self.view.data.library))
        image.set_alpha(120 if battle.why_not(self.view.hero, self.copy) else 255)
        surface.blit(image, self.rect)


class SandboxView(View):
    def __init__(self, engine, data: GameData):
        super().__init__(engine)
        self.data = data
        self.location, self.enemy_id = next(iter(self.data.locations)), opponents.IDS[0]
        self._journal: deque[str] = deque(maxlen=60)
        self._message, self._message_left = "", 0.0
        self._pointer = (0, 0)
        self._build()
        self._start()
        if self.data.problems:
            self.ask("Часть данных не прочитана", "\n".join(self.data.problems[:5]), [("Понятно", None, True)])

    # --- бой ---

    def _build(self) -> None:
        data = self.data
        locations = [(key, location.name) for key, location in data.locations.items()]
        enemies = [(key, data.creatures[key].name) for key in opponents.IDS]
        cards = self._card_names()
        statuses = sorted(((key, rules.name) for key, rules in data.statuses.items() if not rules.draft), key=lambda item: item[1])
        self.card_pick = Dropdown((0, _TOP, 270, 52), cards, cards[0][0], lambda _: None, self.open_options)
        self.status_pick = Dropdown((0, _TOP, 210, 52), statuses, "poison", lambda _: None, self.open_options)
        row = [
            Dropdown((0, _TOP, 330, 52), locations, self.location, self._set_location, self.open_options),
            Dropdown((0, _TOP, 230, 52), enemies, self.enemy_id, self._set_enemy, self.open_options),
            Button((0, _TOP, 180, 52), "Новый бой", self.restart, primary=True),
            self.card_pick,
            Button((0, _TOP, 120, 52), "В руку", self._add_card),
            self.status_pick,
            Button((0, _TOP, 120, 52), "Герою", lambda: self._add_status(self.hero)),
            Button((0, _TOP, 120, 52), "Врагу", lambda: self._add_status(self.enemy)),
        ]
        x = 40
        for index, widget in enumerate(row):
            widget.rect.x = x
            x = widget.rect.right + (38 if index in (2, 4) else 12)
        self.end_button = Button((1620, 980, 260, 68), "Закончить ход", self.end_turn, primary=True)
        self._tools = [*row, self.end_button]

    def _card_names(self) -> list[tuple[str, str]]:
        return [(card.id, card.name) for card in sorted(self.data.cards.values(), key=lambda card: card.name)]

    def _start(self) -> None:
        data = self.data
        self.hero, self.enemy = Creature(data.creatures[_HERO]), Creature(data.creatures[self.enemy_id])
        self.hero.draw_pile = [CardCopy(card) for card in data.cards.values() if _HERO in card.pools]
        self.enemy.draw_pile = opponents.deck_of(self.enemy_id)
        self.battle = Battle(data, [self.hero], [self.enemy], data.locations[self.location], seed=pygame.time.get_ticks())
        self.stage = BattleStage(self.battle, data, self.engine.settings.animations)
        self.stage.on_event = self._record
        self._journal.clear()
        self._deal()

    def restart(self) -> None:
        """Новый бой. Данные читаются заново: сюда сразу попадает то, что сохранили в редакторе карт."""
        data = GameData(self.data.root)
        missing = missing_in(data)
        if self.location not in data.locations:
            missing.append(f"локация «{self.location}»")
        if missing:
            self.ask("Бой не начать", "В данных не хватает: " + ", ".join(missing), [("Понятно", None, True)])
            return
        self.data = data
        self.card_pick.options = self._card_names()
        if self.card_pick.value not in data.cards:
            self.card_pick.value = self.card_pick.options[0][0]
        self._start()

    def _set_location(self, location: str) -> None:
        self.location = location
        self._start()

    def _set_enemy(self, enemy_id: str) -> None:
        self.enemy_id = enemy_id
        self._start()

    def _deal(self) -> None:
        """Раскладывает руку. Уже лежащие карты остаются на месте, только сдвигаются."""
        old = {widget.copy: widget for widget in self.ui.widgets if isinstance(widget, HandCard)}
        hand = self.hero.hand
        step = min(CARD_SIZE[0] + 12, 1220 // max(1, len(hand)))
        left = 880 - (step * (len(hand) - 1) + CARD_SIZE[0]) // 2
        cards = []
        for index, copy in enumerate(hand):
            widget = old.get(copy) or HandCard(0, self, copy)
            widget.rect.x = left + index * step
            widget.width = CARD_SIZE[0] if copy is hand[-1] else step
            cards.append(widget)
        self.ui.widgets = [*self._tools, *cards]

    def play(self, copy: CardCopy) -> None:
        if self.stage.busy:
            return
        reason = self.battle.why_not(self.hero, copy)
        if reason:
            self._say(_REASONS[reason])
            return
        self.battle.play(self.hero, copy, self.enemy)
        self._deal()

    def end_turn(self) -> None:
        if not self.stage.busy and self.battle.is_active(self.hero):
            self.battle.end_turn()
            self._deal()

    def _add_card(self) -> None:
        if self.battle.is_active(self.hero) and self.card_pick.value in self.data.cards:
            self.hero.hand.append(CardCopy(self.data.cards[self.card_pick.value]))
            self._deal()

    def _add_status(self, creature: Creature) -> None:
        """Накладывает 1 стак от имени противника, со всеми триггерами."""
        if not self.stage.busy and not self.battle.finished:
            action = {"type": "apply_status", "target": {"selector": "target"}, "status": self.status_pick.value, "stacks": 1}
            self.battle.intervene([action], self.battle.enemies_of(creature)[0], creature)
            self._deal()

    # --- кадр ---

    def _record(self, event: Event) -> None:
        line = line_of(event, self.data)
        if line:
            self._journal.append(line)

    def _say(self, message: str) -> None:
        self._message, self._message_left = message, 2.0

    def handle(self, event: InputEvent) -> None:
        if event.kind in (InputKind.MOVE, InputKind.DOWN):
            self._pointer = event.pos
        super().handle(event)

    def update(self, dt: float) -> None:
        super().update(dt)
        self.stage.animated = self.engine.settings.animations
        self.stage.update(dt)
        self._message_left = max(0.0, self._message_left - dt)
        self.end_button.enabled = self.battle.is_active(self.hero)
        if not self.stage.busy and not self.battle.finished and self.battle.active_side == 1:
            copy = opponents.next_card(self.battle, self.enemy)
            if copy:
                self.battle.play(self.enemy, copy, self.hero)
            else:
                self.battle.end_turn()
            self._deal()

    def draw_scene(self, surface: pygame.Surface) -> None:
        self.stage.draw(surface)
        self._draw_rules(surface)
        self._draw_journal(surface)
        self._draw_stamina(surface)
        if self.battle.finished and not self.stage.busy:
            title = {0: "Победа", 1: "Поражение"}.get(self.battle.winner, "Ничья")
            theme.draw_text(surface, title, (905, 420), 92, theme.GOLD_BRIGHT, theme.TITLE, "center")
        elif self._message_left:
            theme.draw_text(surface, self._message, (905, 640), 34, theme.EMBER, align="center")

    def _draw_rules(self, surface: pygame.Surface) -> None:
        location = self.data.locations[self.location]
        lines = [
            theme.text(text, 22, color, theme.BODY, 1360)
            for text, color in ((location.rule, theme.PARCHMENT), (location.bonus, theme.GOLD_BRIGHT))
            if text
        ]
        y = 92
        for line in lines:
            surface.blit(line, line.get_rect(midtop=(720, y)))
            y += line.get_height() + 2

    def _draw_journal(self, surface: pygame.Surface) -> None:
        area = pygame.Rect(1500, 96, 380, 560)
        surface.blit(theme.plate(area.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD_DARK, 10, 205), area)
        y = area.bottom - 16
        for line in reversed(self._journal):
            image = theme.text(line, 20, theme.GOLD_BRIGHT if line.startswith("—") else theme.PARCHMENT, theme.BODY, area.width - 36, False)
            y -= image.get_height() + 3
            if y < area.y + 12:
                break
            surface.blit(image, (area.x + 18, y))

    def _draw_stamina(self, surface: pygame.Surface) -> None:
        theme.draw_centered(surface, theme.rhombus(118, theme.BLOOD, theme.GOLD_BRIGHT), (110, 960))
        theme.draw_text(surface, f"{self.hero.stamina}/{self.hero.max_stamina}", (110, 960), 38, theme.PARCHMENT, theme.TITLE, "center")
        theme.draw_text(surface, "стамина", (110, 1034), 24, theme.ASH, align="center")
        piles = f"Колода {len(self.hero.draw_pile)}   Сброс {len(self.hero.discard_pile)}"
        theme.draw_text(surface, piles, (1750, 940), 24, theme.ASH, align="center")

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self.modal or self.popup:
            return
        for widget in self.ui.widgets:
            if isinstance(widget, HandCard) and widget.raised:
                widget.draw_face(surface)
        for area, status in self.stage.chips:
            if area.collidepoint(self._pointer):
                self._draw_hint(surface, area, status)

    def _draw_hint(self, surface: pygame.Surface, area: pygame.Rect, status: str) -> None:
        rules = self.data.statuses[status]
        about = f"{rules.about} Пока только значок: правило появится на этапе 3." if rules.draft else rules.about
        words = theme.text(about, 24, theme.PARCHMENT, theme.BODY, 420, False)
        box = words.get_rect().inflate(40, 30)
        box.midtop = area.centerx, area.bottom + 8
        surface.blit(theme.plate(box.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD, 10, 245), box)
        surface.blit(words, words.get_rect(center=box.center))
