"""Бой: ходы, карты, статусы и шина триггеров. Графики здесь нет.

Любое изменение проходит через методы Battle и рождает событие. Событие сразу попадает в events
для отрисовки, а потом по очереди будит эффекты, которые на него подписаны. То, что родили они,
встаёт в конец той же очереди (обход в ширину), а не выполняется рекурсивно.
"""

from __future__ import annotations

import logging
import random
from collections import deque
from collections.abc import Iterator, Sequence
from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction
from typing import TYPE_CHECKING, NamedTuple

from core.combat.context import Context
from core.combat.effects import run_actions
from core.combat.events import FROZEN, IMMUNE, MISSED, ORB, REACTION, CombatEventQueue, Event
from core.effects import vocabulary as words
from core.effects.rules import Location, Modifier, Trait
from core.entities.creature import HAND_SIZE, CardCopy, Creature, StatusOn

if TYPE_CHECKING:
    from core.data_loader.game_data import GameData

log = logging.getLogger(__name__)

MAX_TRIGGER_DEPTH = 10
MAX_STAMINA = 10  # выше не поднять даже картами
_CARD_TRIGGERS = frozenset({"on_play", "on_draw", "on_discard", "on_exhaust"})  # их слушает сама карта


@dataclass(frozen=True)
class _Listener:
    """Блок правил, который ждёт события."""

    cause: str
    owner: Creature | None
    actions: Sequence[dict]
    block: dict
    stacks: int = 0
    needs: str = ""  # статус, без которого правило уже не действует


class _Active(NamedTuple):
    """Поправка, которая действует прямо сейчас."""

    modifier: Modifier
    times: int  # за каждый стак или один раз
    from_status: bool
    status: str = ""  # чья это поправка, если она от самого статуса, а не от реакции

    @property
    def percent(self) -> int:
        return self.modifier.percent * self.times

    @property
    def factor(self) -> Fraction:
        return max(Fraction(0), Fraction(100 + self.percent, 100))


class Battle:
    def __init__(self, data: GameData, heroes: Sequence[Creature], enemies: Sequence[Creature],
                 location: Location | None = None, seed: int | str = 0):  # fmt: skip
        self.data = data
        self.location = location
        self.rng = random.Random(seed)
        self.sides = (list(heroes), list(enemies))
        self.events = CombatEventQueue()
        self.active_side = 0
        self.round = 1
        self.turn = 1  # сквозной номер хода, один на обе стороны
        self.finished = False
        self.winner: int | None = None  # номер стороны; None после конца боя — погибли все
        self.applied_this_turn: set[tuple[Creature, str]] = set()
        self._queue: deque[Event] = deque()
        self._depth = 0
        self._cause = ""
        self._spent: dict[tuple[Creature, str], int] = {}  # статусы «на одну атаку», которые усилили эту карту
        self._uses: dict[tuple, list[int]] = {}  # срабатывания правил с limit: [номер хода, за ход, за бой]
        self._start()

    # --- кто где ---

    @property
    def creatures(self) -> list[Creature]:
        return [*self.sides[0], *self.sides[1]]

    def allies_of(self, creature: Creature | None) -> list[Creature]:
        return self.sides[0] if creature in self.sides[0] else self.sides[1]

    def enemies_of(self, creature: Creature) -> list[Creature]:
        return self.sides[1] if creature in self.sides[0] else self.sides[0]

    def is_active(self, creature: Creature) -> bool:
        return not self.finished and not creature.dead and creature in self.sides[self.active_side]

    def clone(self) -> Battle:
        """Копия, в которой можно доиграть вперёд, не трогая сам бой. Правила и карты у них общие."""
        memo: dict = {id(shared): shared for shared in (self.data, self.location) if shared}
        memo[id(self.events)] = CombatEventQueue()
        for creature in self.creatures:
            piles = (creature.draw_pile, creature.hand, creature.discard_pile, creature.exhausted)
            shared = [creature.stats, creature.abilities, creature.last_played, *(held.card for pile in piles for held in pile)]
            memo |= {id(item): item for item in shared}
        return deepcopy(self, memo)

    def traits_of(self, creature: Creature) -> list[Trait]:
        return [trait for trait in self.location.traits if trait.suits(creature.tags)] if self.location else []

    # --- ход боя ---

    def _start(self) -> None:
        for creature in self.creatures:
            for trait in self.traits_of(creature):
                extra = creature.max_hp * trait.max_hp_percent // 100
                creature.max_hp += extra
                creature.hp += extra
            self.rng.shuffle(creature.draw_pile)
        self.opening = {creature: creature.snapshot() for creature in self.creatures}  # с чего начинает показ
        self._prepare_enemies()
        self._emit(Event("on_combat_start"))
        for creature in self.creatures:
            for status in self._permanent(creature):
                self.apply_status(creature, status, 1)
        self._resolve()
        self._emit(Event("on_round_start"))
        self._resolve()
        self._begin_turn()

    def _begin_turn(self) -> None:
        self.applied_this_turn.clear()
        for creature in self._acting():
            creature.start_turn()
            self._fade(creature, "turn_start")
            refill = Fraction(creature.max_stamina)
            for active in self._modifiers("stamina", creature):
                refill *= active.factor
            creature.stamina = max(1, int(refill))
            self.draw(creature, HAND_SIZE - len(creature.hand))
            self._emit(Event("on_turn_start", creature, creature))
        self._resolve()

    def _prepare_enemies(self) -> None:
        """Враги добирают руку заранее: на ходу игрока уже известно, что они задумали."""
        for enemy in self.sides[1]:
            if not enemy.dead:
                self.draw(enemy, HAND_SIZE - len(enemy.hand))

    def _acting(self) -> list[Creature]:
        return [creature for creature in self.sides[self.active_side] if not creature.dead]

    def end_turn(self) -> None:
        """Заканчивает ход этой стороны и сразу начинает ход другой."""
        if self.finished:
            return
        for creature in self._acting():
            self._emit(Event("on_turn_end", creature, creature))
        self._resolve()
        for creature in self._acting():
            self._fade(creature, "turn_end")
            self._fade(creature, "by_one")
            for copy in creature.hand:
                copy.turn_discount = 0
                copy.frozen = ""
            creature.next_card_discount = 0
        self._resolve()
        if self.finished:
            return
        if self.active_side == 1:
            self._prepare_enemies()
            self._emit(Event("on_round_end"))
            self._resolve()
            self.round += 1
            self._emit(Event("on_round_start"))
            self._resolve()
        self.active_side = 1 - self.active_side
        self.turn += 1
        if not self.finished:
            self._begin_turn()

    def _permanent(self, creature: Creature) -> set[str]:
        """Статусы, которые локация держит на существе весь бой."""
        return {status for trait in self.traits_of(creature) for status in trait.always}

    def _fade(self, creature: Creature, moment: str) -> None:
        """Статусы слабеют со временем. Наложенные в этом же ходу не трогаем: иначе они бы не подействовали."""
        for status, state in list(creature.statuses.items()):
            fresh = state.since == self.turn
            if state.turns_left and moment == "by_one" and not fresh:
                state.turns_left -= 1
                if not state.turns_left:
                    self.remove_status(creature, status)
                    continue
            if self.data.statuses[status].expires != moment:
                continue
            if moment == "turn_end" or not fresh:
                self.remove_status(creature, status, 1 if moment == "by_one" else 0)

    def _check_finish(self) -> None:
        alive = [any(not creature.dead for creature in side) for side in self.sides]
        if self.finished or all(alive):
            return
        self.finished = True
        self.winner = 0 if alive[0] else 1 if alive[1] else None
        self._queue.clear()
        self._emit(Event("on_combat_end"))

    # --- карты ---

    def cost_of(self, creature: Creature, copy: CardCopy) -> int:
        ctx = Context(self, creature, Event("cost", creature, creature, card=copy.card), upcoming=1)
        cost = copy.card.cost - copy.discount - copy.turn_discount - creature.next_card_discount
        cost += sum(active.modifier.amount * active.times for active in self._modifiers(words.FLAT_MODIFIED, creature, ctx))
        cost += sum(own["amount"] for own in copy.card.modifiers if ctx.holds(own.get("condition")))
        return max(0, cost)

    def why_not(self, creature: Creature, copy: CardCopy) -> str:
        """Почему карту нельзя сыграть: turn, frozen, forbidden, limit, requires или stamina. Пустая строка — можно."""
        if not self.is_active(creature):
            return "turn"
        if copy.frozen:
            return "frozen"
        if any(self.data.statuses[status].forbids == copy.card.type for status in creature.statuses):
            return "forbidden"
        if copy.card.per_turn and creature.copies_played.get(copy.card.id, 0) >= copy.card.per_turn:
            return "limit"
        if not Context(self, creature, Event("cost", creature, creature, card=copy.card), upcoming=1).holds(copy.card.requires):
            return "requires"
        return "" if self.cost_of(creature, copy) <= creature.stamina else "stamina"

    def play(self, creature: Creature, copy: CardCopy, target: Creature | None = None) -> bool:
        """Разыгрывает карту из руки. False, если сейчас нельзя."""
        if copy not in creature.hand or self.why_not(creature, copy):
            return False
        card, cost = copy.card, self.cost_of(creature, copy)
        creature.hand.remove(copy)
        creature.stamina -= cost
        creature.next_card_discount = 0
        creature.cards_played += 1
        creature.copies_played[card.id] = creature.copies_played.get(card.id, 0) + 1
        creature.last_played = card
        if target is None:
            target = next((enemy for enemy in self.enemies_of(creature) if not enemy.dead), None)
        self._spent.clear()
        played = Event("on_play", creature, target, cost, card=card, first_attack=creature.attacks_made == 0)
        self._emit(played)
        if cost:
            self._emit(Event("on_stamina_spent", creature, creature, cost, card=card))
        self._resolve()
        if self.finished:
            return True
        if creature.stats.orb_slots and creature.orbs and not card.elements:
            self.charge_orb(creature, creature.orbs[-1])  # чужая карта — эфир: повторяет последнюю стихию
        for (wounded, status), stacks in self._spent.items():
            self.remove_status(wounded, status, stacks)
        attacked = bool(played.struck)
        creature.attacks_made += attacked
        if card.exhaust:
            creature.exhausted.append(copy)
            self._emit(Event("on_exhaust", creature, creature, card=card))
        else:
            creature.discard_pile.append(copy)
        self._emit(Event("on_card_played_by_owner", creature, target, card=card, is_attack=attacked, missed=played.missed))
        self._resolve()
        return True

    def draw(self, creature: Creature, count: int) -> None:
        for _ in range(count):
            if not creature.draw_pile:
                if not creature.discard_pile:
                    return
                creature.draw_pile, creature.discard_pile = creature.discard_pile, []
                self.rng.shuffle(creature.draw_pile)
                self._emit(Event("on_shuffle", creature, creature))
            copy = creature.draw_pile.pop()
            creature.hand.append(copy)
            self._emit(Event("on_draw", creature, creature, card=copy.card))

    def discard(self, creature: Creature, copy: CardCopy) -> None:
        creature.hand.remove(copy)
        copy.turn_discount, copy.frozen = 0, ""
        creature.discard_pile.append(copy)
        self._emit(Event("on_discard", creature, creature, card=copy.card))

    def freeze_card(self, creature: Creature, copy: CardCopy) -> None:
        """Карта остаётся в руке, но сыграть её нельзя до конца хода или пока не снимут статус, который её заморозил."""
        copy.frozen = self._cause or FROZEN
        self.report(Event(FROZEN, creature, creature, card=copy.card))

    def exhaust(self, creature: Creature, copy: CardCopy) -> None:
        """Сжигает карту до конца боя, где бы она ни лежала."""
        for pile in (creature.hand, creature.discard_pile, creature.draw_pile):
            if copy in pile:
                pile.remove(copy)
        creature.exhausted.append(copy)
        self._emit(Event("on_exhaust", creature, creature, card=copy.card))

    def intervene(self, actions: Sequence[dict], owner: Creature, target: Creature) -> None:
        """Выполняет действия без карты и хода, но со всеми триггерами. Нужно полигону и тестам."""
        if not self.finished:
            run_actions(Context(self, owner, Event("intervention", owner, target)), actions)
            self._resolve()

    # --- урон, Защита, лечение ---

    def attack_lands(self, strike: Event) -> bool:
        """Спрашивает цель и поле, не отменяют ли они атаку. Ответ нужен до урона, поэтому без очереди."""
        for kind in ("on_attacked", "on_hit"):
            strike.kind = kind
            strike.depth = self._depth
            self._wake(strike, strike.depth)
            if strike.cancelled:
                self.report(Event(MISSED, strike.source, strike.target, card=strike.card, is_attack=True))
                return False
        return True

    def damage(self, strike: Event, raw: Fraction, ignore_block: bool = False) -> None:
        """Единая формула урона, раздел 7 языка эффектов. strike описывает удар, raw — урон с прибавками."""
        source, target = strike.source, strike.target
        status = self._cause.removeprefix("status.")
        if any(status in trait.heals_from for trait in self.traits_of(target)):
            self.heal(target, int(raw))
            return
        critical = False
        if strike.is_attack:
            raw, critical = self._attack_power(strike, raw)
        amount = max(1, int(raw))
        blocked = 0 if strike.pierce or ignore_block else min(target.block, amount)
        target.block -= blocked
        target.hp -= amount - blocked
        if strike.is_attack:
            target.last_attacker = source
        for kind in ("on_damage_taken", "on_damage_dealt"):
            if kind == "on_damage_taken" or source:
                self._emit(Event(
                    kind, source, target, amount, blocked, strike.card, damage_type=strike.damage_type,
                    is_attack=strike.is_attack, pierce=strike.pierce, critical=critical, first_attack=strike.first_attack,
                ))  # fmt: skip
        if blocked and not target.block:
            self._emit(Event("on_block_broken", source, target, blocked))
        if not target.hp:
            self.die(target, source)
        self._update_phase(target)

    def _update_phase(self, creature: Creature) -> None:
        """Босс переходит в следующую фазу, когда здоровья остаётся мало. Обратно не возвращается."""
        left = creature.hp * 100 / creature.max_hp
        phase = 1 + sum(left <= edge for edge in creature.stats.phases)
        if phase > creature.phase and not creature.dead:
            creature.phase = phase
            self._emit(Event("on_phase_change", creature, creature, phase))

    def _attack_power(self, strike: Event, raw: Fraction) -> tuple[Fraction, bool]:
        """Бонусы атакующего складываются, а поправки цели и штрафы умножаются."""
        source, target = strike.source, strike.target
        bonus, factor, critical = 0, Fraction(1), False
        for active in self._modifiers("damage_dealt", source, Context(self, source, strike)):
            self._spend(source, active)
            if active.percent > 0:
                bonus += active.percent
            else:
                factor *= active.factor
        # Для поправок цели владелец — она сама, а «target» в условии — нападающий.
        seen = Event(
            strike.kind, target, source, card=strike.card, damage_type=strike.damage_type,
            is_attack=True, pierce=strike.pierce, first_attack=strike.first_attack,
        )  # fmt: skip
        for active in self._modifiers("damage_taken", target, Context(self, target, seen)):
            self._spend(target, active)
            if active.modifier.crit or active.modifier.additive:
                bonus += active.percent
                critical = critical or active.modifier.crit
            else:
                factor *= active.factor
        return raw * Fraction(100 + bonus, 100) * factor, critical

    def _spend(self, creature: Creature, active: _Active) -> None:
        """Поправка на одну атаку уйдёт, когда карта доиграет: до тех пор она усиливает все её удары."""
        if active.modifier.once:
            self._spent.setdefault((creature, active.status), creature.stacks(active.status))

    def gain_block(self, creature: Creature, amount: int, card=None) -> None:
        ctx = Context(self, creature, Event("on_block_gained", creature, creature, amount, card=card))
        value = Fraction(amount)
        for active in self._modifiers("block_gained", creature, ctx):
            value *= active.factor
        amount = int(value)
        if amount > 0:
            creature.block += amount
            self._emit(Event("on_block_gained", creature, creature, amount, card=card))

    def lose_block(self, creature: Creature, amount: int) -> None:
        amount = min(amount, creature.block)
        if amount <= 0:
            return
        creature.block -= amount
        self._emit(Event("on_block_lost", target=creature, amount=amount))
        if not creature.block:
            self._emit(Event("on_block_broken", target=creature, amount=amount))

    def heal(self, creature: Creature, amount: int) -> None:
        """Сначала статусы, потом локация. Отнятое статусом уходит в on_heal_blocked."""
        ctx = Context(self, creature, Event("on_heal", creature, creature, amount))
        for active in self._modifiers("healing", creature, ctx):
            rest = int(amount * active.factor)
            if active.from_status:
                self._emit(Event("on_heal_blocked", creature, creature, amount - rest))
            amount = rest
        healed = min(amount, creature.max_hp - creature.hp)
        if healed > 0:
            creature.hp += healed
            self._emit(Event("on_heal", creature, creature, healed))
        if amount > healed:
            self._emit(Event("on_overheal", creature, creature, amount - healed))

    def gain_stamina(self, creature: Creature, amount: int) -> None:
        creature.stamina = min(MAX_STAMINA, creature.stamina + amount)
        self.report(Event("stamina", creature, creature, amount))

    def die(self, creature: Creature, killer: Creature | None = None) -> None:
        """Смерть можно предотвратить. Ответ нужен сразу, поэтому без очереди."""
        if creature.dead:
            return
        creature.hp = 0
        blow = Event("on_lethal", killer, creature)
        self._wake(blow, self._depth)
        if not blow.cancelled:
            creature.dead = True
            self._emit(Event("on_death", killer, creature))

    # --- классовые механики ---

    def swap_stance(self, creature: Creature, stance: str) -> None:
        """Столпы Паладина. Что даёт каждый, описано в способностях героя."""
        creature.stances_used.add(stance)
        if creature.stance != stance:
            creature.stance = stance
            self._emit(Event("on_stance_swapped", creature, creature, status=stance))

    def charge_orb(self, creature: Creature, element: str) -> None:
        """Призма стихий: новая сфера вытесняет самую старую, полный набор одинаковых даёт выброс."""
        slots = creature.stats.orb_slots
        if not slots:
            return
        creature.orbs.append(element)
        del creature.orbs[:-slots]
        creature.elements_used.add(element)
        self.report(Event(ORB, creature, creature, status=element))
        if creature.orbs == [element] * slots:
            creature.orbs.clear()
            self._emit(Event("on_resonance", creature, creature, status=element))

    # --- статусы ---

    def apply_status(self, creature: Creature, status: str, stacks: int, source: Creature | None = None, duration: int = 0) -> None:
        if creature.dead:
            return
        if any(status in trait.immune for trait in self.traits_of(creature)):
            self.report(Event(IMMUNE, source, creature, stacks, status=status))
            return
        rules = self.data.statuses[status]
        if rules.negative and self._warded(creature, status, stacks, source):
            return
        if rules.instant:
            self.applied_this_turn.add((creature, status))
            self._emit(Event("on_status_applied", source, creature, min(stacks, rules.max_stacks), status=status))
            return
        if rules.turns:
            stacks, duration = max(stacks, duration), 0
        state = creature.statuses.setdefault(status, StatusOn(0, self.turn))
        state.stacks = min(rules.max_stacks, state.stacks + stacks)
        state.since = self.turn
        state.turns_left = max(state.turns_left, duration)
        self.applied_this_turn.add((creature, status))
        self._emit(Event("on_status_applied", source, creature, min(stacks, rules.max_stacks), status=status))

    def _warded(self, creature: Creature, status: str, stacks: int, source: Creature | None) -> bool:
        """Благодать поглощает отрицательный статус, Отражение возвращает его врагу."""
        shield = next((key for key in creature.statuses if self.data.statuses[key].ward), None)
        if shield is None:
            return False
        self.report(Event(IMMUNE, source, creature, stacks, status=status, cause=f"status.{shield}"))
        self.remove_status(creature, shield, 1)
        if self.data.statuses[shield].ward == "reflect" and source and source is not creature:
            self.apply_status(source, status, stacks, creature)
        return True

    def remove_status(self, creature: Creature, status: str, stacks: int = 0) -> int:
        """Снимает стаки, 0 — все. Возвращает, сколько снято."""
        state = creature.statuses.get(status)
        if state is None:
            return 0
        keep = 1 if status in self._permanent(creature) else 0
        removed = min(stacks or state.stacks, state.stacks - keep)
        if removed <= 0:
            return 0
        state.stacks -= removed
        if not state.stacks:
            del creature.statuses[status]
            for copy in creature.hand:
                if copy.frozen == f"status.{status}":
                    copy.frozen = ""
        self._emit(Event("on_status_removed", target=creature, amount=removed, status=status))
        return removed

    def _modifiers(self, what: str, creature: Creature, ctx: Context | None = None) -> list[_Active]:
        """Поправки статусов, реакций и локации, условия которых выполнены."""
        ctx = ctx or Context(self, creature, Event(what, creature, creature))
        found = [
            _Active(modifier, state.stacks if modifier.per_stack else 1, True, status)
            for status, state in creature.statuses.items()
            for modifier in self.data.statuses[status].modifiers
        ]
        found += [_Active(modifier, 1, True) for reaction in self._reactions_on(creature) for modifier in reaction.modifiers]
        found += [_Active(modifier, 1, False) for modifier in creature.stats.modifiers]
        if self.location:
            found += [_Active(modifier, 1, False) for modifier in self.location.modifiers]
        return [active for active in found if active.modifier.what == what and ctx.holds(active.modifier.condition)]

    def _reactions_on(self, creature: Creature) -> list:
        return [reaction for reaction in self.data.reactions.values() if all(status in creature.statuses for status in reaction.with_)]

    # --- шина триггеров ---

    def report(self, event: Event) -> None:
        """Событие только для отрисовки: эффекты его не слышат."""
        event.cause = event.cause or self._cause
        event.after = event.target.snapshot() if event.target else None
        self.events.push(event)

    def _emit(self, event: Event) -> None:
        self.report(event)
        event.depth = self._depth
        if event.depth > MAX_TRIGGER_DEPTH:
            log.warning("Цепочка триггеров оборвана на %s (%s)", event.kind, event.cause)
        else:
            self._queue.append(event)

    def _resolve(self) -> None:
        """Обрабатывает очередь, пока она не опустеет."""
        while self._queue:
            event = self._queue.popleft()
            self._wake(event, event.depth + 1)
            self._check_finish()

    def _wake(self, event: Event, depth: int) -> None:
        """Исполняет всё, что подписано на событие. Порождённые события получат глубину depth."""
        outer = self._depth, self._cause
        self._depth = depth
        for listener in list(self._listeners(event)):
            self._run(listener, event)
            if event.cancelled:
                break
        self._depth, self._cause = outer

    def _run(self, listener: _Listener, event: Event) -> None:
        owner = listener.owner
        if owner and owner.dead and event.kind != "on_death":
            return
        if listener.needs and listener.needs not in owner.statuses:
            return  # статус успели снять
        self._cause = listener.cause
        ctx = Context(self, owner, event, listener.cause, listener.stacks)
        if not ctx.holds(listener.block.get("condition")) or not self._spend_limit(listener):
            return
        if listener.cause.startswith("reaction."):
            self.report(Event(REACTION, event.source, event.target, status=listener.cause.removeprefix("reaction.")))
        run_actions(ctx, listener.actions, listener.block.get("target"))
        if listener.block.get("tick"):
            self._emit(Event("on_status_tick", target=owner, amount=listener.stacks, status=listener.needs))

    def _spend_limit(self, listener: _Listener) -> bool:
        limit = listener.block.get("limit")
        if not limit:
            return True
        key = (listener.cause, id(listener.block), listener.owner)
        turn, this_turn, total = self._uses.get(key, (self.turn, 0, 0))
        if turn != self.turn:
            this_turn = 0
        per_battle = min((limit[name] for name in ("per_battle", "per_phase", "charges") if name in limit), default=total + 1)
        if this_turn >= limit.get("per_turn", this_turn + 1) or total >= per_battle:
            return False
        self._uses[key] = (self.turn, this_turn + 1, total + 1)
        return True

    def _listeners(self, event: Event) -> Iterator[_Listener]:
        """Кто отвечает на событие, в порядке из раздела 8 языка эффектов."""
        shared = event.kind in words.SHARED_TRIGGERS
        subject = event.source if event.kind in words.ACTOR_TRIGGERS else event.target
        if event.card and event.kind in _CARD_TRIGGERS:
            yield from self._matching(f"card.{event.card.id}", event.source, event.card.effects, event)
        subjects = self.creatures if shared else [subject] if subject else []
        for creature in subjects:
            yield from self._status_listeners(creature, event)
        for creature in subjects:
            yield from self._matching(f"creature.{creature.stats.id}", creature, creature.abilities, event)
        # Классовые механики записаны в тех же способностях. Между ними и локацией встанет экипировка (этап 5).
        if self.location:
            yield from self._matching(f"location.{self.location.id}", None if shared else subject, self.location.effects, event)
        if event.target:
            for reaction in self._reactions_on(event.target):
                yield from self._matching(f"reaction.{reaction.id}", event.target, reaction.effects, event)

    def _status_listeners(self, creature: Creature, event: Event) -> Iterator[_Listener]:
        if event.kind == "on_status_removed" and event.status not in creature.statuses:
            rules = self.data.statuses[event.status]
            yield _Listener(f"status.{rules.id}", creature, rules.on_remove, {}, event.amount)
        if event.kind == "on_status_applied" and self.data.statuses[event.status].instant:
            yield _Listener(f"status.{event.status}", creature, self.data.statuses[event.status].on_apply, {}, event.amount)
        for status, state in list(creature.statuses.items()):
            rules, cause = self.data.statuses[status], f"status.{status}"
            if event.kind == "on_status_applied" and event.status == status:
                yield _Listener(cause, creature, rules.on_apply, {}, event.amount)
            if event.kind == rules.tick_on:
                yield _Listener(cause, creature, rules.tick, {"tick": True}, state.stacks, needs=status)
            yield from self._matching(cause, creature, rules.effects, event, state.stacks, status)

    @staticmethod
    def _matching(cause: str, owner: Creature | None, blocks, event: Event, stacks: int = 0, needs: str = "") -> Iterator[_Listener]:
        chosen = [block for block in blocks if block["trigger"] == event.kind]
        for block in sorted(chosen, key=lambda block: -block.get("priority", 0)):
            yield _Listener(cause, owner, block["actions"], block, stacks, needs)
