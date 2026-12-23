"""Полигон: бой любого героя с любым врагом в любой локации.

Здесь проверяют карты, статусы, правила локаций и анимации, не проходя весь поход.
"""

from __future__ import annotations

from collections import deque
from functools import partial

import pygame

from core.combat.battle import Battle
from core.combat.events import Event
from core.data_loader.game_data import GameData
from core.entities.ai_patterns import next_card
from core.entities.creature import CardCopy, Creature
from core.locale import tr
from core.modes.arcade_run import starting_deck
from dev_tools.battle_sandbox.journal import line_of
from engine import theme
from engine.input_manager import InputEvent, InputKind
from engine.ui_forms import Dropdown
from engine.ui_widgets import Button
from views.base_view import View
from views.battle import hud
from views.battle.hand import HandCard, deal, draw_raised, look_of
from visuals.battle.stage import BattleStage

_TOP = 24


def _fighters(data: GameData, hero: bool) -> list[str]:
    """Кого можно выставить: есть характеристики, облик и карты."""
    return [
        key
        for key, owner in data.library.owners.items()
        if (owner.kind == "hero") is hero
        and key in data.creatures
        and data.creatures[key].skeleton
        and any(key in card.pools for card in data.cards.values())
    ]


def missing_in(data: GameData) -> list[str]:
    """Чего не хватает в данных, чтобы провести бой."""
    found = {"герой с картами": _fighters(data, True), "враг с картами": _fighters(data, False), "локация": data.locations}
    return [name for name, items in found.items() if not items]


class SandboxView(View):
    def __init__(self, engine, data: GameData):
        super().__init__(engine)
        self.data = data
        self.location = next(iter(self.data.locations))
        heroes, enemies = _fighters(data, True), _fighters(data, False)
        self.hero_id = "warrior" if "warrior" in heroes else heroes[0]
        self.enemy_id = "goblin" if "goblin" in enemies else enemies[0]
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
        heroes, enemies = ([(key, data.creatures[key].name) for key in _fighters(data, side)] for side in (True, False))
        cards = self._card_names()
        statuses = sorted(((key, rules.name) for key, rules in data.statuses.items() if not rules.draft), key=lambda item: item[1])
        self.card_pick = Dropdown((0, _TOP, 250, 52), cards, cards[0][0], lambda _: None, self.open_options)
        self.status_pick = Dropdown((0, _TOP, 200, 52), statuses, "poison", lambda _: None, self.open_options)
        row = [
            Dropdown((0, _TOP, 310, 52), locations, self.location, self._set_location, self.open_options),
            Dropdown((0, _TOP, 210, 52), heroes, self.hero_id, self._set_hero, self.open_options),
            Dropdown((0, _TOP, 230, 52), enemies, self.enemy_id, self._set_enemy, self.open_options),
            Button((0, _TOP, 150, 52), "Новый бой", self.restart, primary=True, size=24),
            self.card_pick,
            Button((0, _TOP, 104, 52), "В руку", self._add_card),
            self.status_pick,
            Button((0, _TOP, 104, 52), "Герою", lambda: self._add_status(self.hero)),
            Button((0, _TOP, 104, 52), "Врагу", lambda: self._add_status(self.enemy)),
        ]
        x = 40
        for index, widget in enumerate(row):
            widget.rect.x = x
            x = widget.rect.right + (30 if index in (3, 5) else 10)
        self.end_button = Button((1620, 980, 260, 68), "Закончить ход", self.end_turn, primary=True)
        self._tools = [*row, self.end_button]

    def _card_names(self) -> list[tuple[str, str]]:
        return [(card.id, card.name) for card in sorted(self.data.cards.values(), key=lambda card: card.name)]

    def _start(self) -> None:
        data = self.data
        self.hero, self.enemy = Creature(data.creatures[self.hero_id]), Creature(data.creatures[self.enemy_id])
        self.hero.draw_pile = [CardCopy(card) for card in starting_deck(data, self.hero_id)]
        self.enemy.draw_pile = data.deck_of(self.enemy_id)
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
        missing += [
            f"существо «{key}»" for key in (self.hero_id, self.enemy_id) if key not in (*_fighters(data, True), *_fighters(data, False))
        ]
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

    def _set_hero(self, hero_id: str) -> None:
        self.hero_id = hero_id
        self._start()

    def _set_enemy(self, enemy_id: str) -> None:
        self.enemy_id = enemy_id
        self._start()

    def _deal(self) -> None:
        self.ui.widgets = [*self._tools, *deal(self.ui.widgets, self.hero.hand, 890, self._new_card)]

    def _new_card(self, copy: CardCopy) -> HandCard:
        return HandCard(copy, partial(look_of, self.battle, self.hero, self.data.library), self.play)

    def play(self, copy: CardCopy) -> None:
        if self.stage.busy:
            return
        reason = self.battle.why_not(self.hero, copy)
        if reason:
            self._say(tr(f"battle.why.{reason}"))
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
            copy = next_card(self.battle, self.enemy)
            if copy:
                self.battle.play(self.enemy, copy, self.hero)
            else:
                self.battle.end_turn()
            self._deal()

    def draw_scene(self, surface: pygame.Surface) -> None:
        self.stage.draw(surface)
        self._draw_rules(surface)
        self._draw_journal(surface)
        hud.draw_stamina(surface, self.hero)
        piles = f"Колода {len(self.hero.draw_pile)}   Сброс {len(self.hero.discard_pile)}"
        theme.draw_text(surface, piles, (1750, 940), 24, theme.ASH, align="center")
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

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self.modal or self.popup:
            return
        draw_raised(surface, self.ui.widgets)
        for area, key in self.stage.chips:
            if area.collidepoint(self._pointer):
                hud.draw_hint(surface, area, hud.about(key, self.data))
