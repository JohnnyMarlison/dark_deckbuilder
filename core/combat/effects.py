"""Движок эффектов: единственный исполнитель действий языка эффектов.

Действие само ничего не меняет, а просит об этом Battle: там считаются модификаторы и рождаются события.
"""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction

from core.combat.context import Context
from core.combat.events import SURVIVED, UNSUPPORTED, Event
from core.effects import vocabulary as words
from core.effects.formula import evaluate
from core.entities.creature import CardCopy, Creature

# Действия, для которых ещё нет сущностей: призывы, золото в бою и комбо.
LATER = frozenset({"gain_gold", "lose_gold", "summon", "trigger_combo", "redirect"})


def run_actions(ctx: Context, actions, target: dict | None = None) -> None:
    """Выполняет действия по порядку. target — общая цель блока, у действия может быть своя."""
    for action in actions:
        if (action.get("on_success") and not ctx.lucky) or (action.get("on_fail") and ctx.lucky):
            continue
        kind = action["type"]
        if kind in LATER:
            ctx.battle.report(Event(UNSUPPORTED, ctx.owner, ctx.owner, status=kind))
            continue
        aim = action.get("target") or target or {"selector": words.ACTIONS[kind].target or "self"}
        _ACTIONS[kind](ctx, action, [creature for creature in ctx.targets(aim) if creature not in ctx.event.missed])


def _whole(ctx: Context, action: dict, target: Creature) -> int:
    return int(evaluate(action["amount"], ctx.variables(target)))


# --- урон и защита ---


def _deal_damage(ctx: Context, action: dict, targets: list[Creature]) -> None:
    battle, event = ctx.battle, ctx.event
    for target in targets:
        raw = Fraction(evaluate(action["amount"], ctx.variables(target)))
        bonus = action.get("bonus")
        if bonus:
            raw += Fraction(ctx.stat(bonus["stat"], target)) * Fraction(str(bonus["mult"]))
        if raw <= 0:
            continue
        # Атака — это карта против врага. Её можно отменить, и на неё действуют модификаторы.
        is_attack = event.kind == "on_play" and target not in battle.allies_of(ctx.owner)
        strike = Event(
            "on_attacked", ctx.owner, target, card=event.card, damage_type=action.get("damage_type", "physical"),
            is_attack=is_attack, pierce=action.get("pierce", False), first_attack=event.first_attack,
        )  # fmt: skip
        if is_attack:
            if target not in event.struck:
                event.struck[target] = battle.attack_lands(strike)
                if strike.cancelled and strike.kind == "on_hit":  # промахнулся сам бьющий: до цели не дойдёт и остальное
                    event.missed.add(target)
            if not event.struck[target]:
                continue
        for _ in range(action.get("times", 1)):
            if not target.dead:
                battle.damage(strike, raw, ignore_block=action.get("ignore_block", False))


def _gain_block(ctx, action, targets):
    for target in targets:
        ctx.battle.gain_block(target, _whole(ctx, action, target), ctx.event.card)


def _lose_block(ctx, action, targets):
    for target in targets:
        ctx.battle.lose_block(target, _whole(ctx, action, target) + target.block * action.get("percent", 0) // 100)


def _break_block(ctx, _, targets):
    for target in targets:
        ctx.battle.lose_block(target, target.block)


def _heal(ctx, action, targets):
    for target in targets:
        missing = target.max_hp - target.hp
        ctx.battle.heal(target, _whole(ctx, action, target) + missing * action.get("percent_of_missing", 0) // 100)


def _kill(ctx, action, _):
    for target in ctx.targets({"selector": action["selector"]}):
        ctx.battle.die(target, ctx.owner)


# --- статусы ---


def _apply_status(ctx, action, targets):
    for target in targets:
        ctx.battle.apply_status(target, action["status"], action["stacks"], ctx.owner, action.get("duration", 0))


def _remove_status(ctx, action, targets):
    status, rules = action["status"], ctx.battle.data.statuses
    for target in targets:
        chosen = [status]
        if status in dict(words.CLEANSE):
            chosen = [key for key in target.statuses if rules[key].negative]
            if status == words.ANY_NEGATIVE and chosen:
                chosen = [ctx.battle.rng.choice(chosen)]
        for key in chosen:
            ctx.battle.remove_status(target, key, action.get("stacks", 0))


def _transfer_status(ctx, action, _):
    """Снимает статус с владельца и накладывает его на врага."""
    stacks = ctx.battle.remove_status(ctx.owner, action["status"])
    if stacks:
        for target in ctx.targets({"selector": "opponent"}):
            ctx.battle.apply_status(target, action["status"], stacks, ctx.owner)


def _consume_status(ctx, action, targets):
    ctx.consumed += sum(ctx.battle.remove_status(target, action["status"]) for target in targets)


# --- карты ---


def _draw(ctx, action, _):
    ctx.battle.draw(ctx.owner, action["count"])


def _discard(ctx, action, _):
    """Пока всегда случайные карты: выбор игрока появится вместе с экраном боя."""
    hand = ctx.owner.hand
    for copy in ctx.battle.rng.sample(hand, min(action["count"], len(hand))):
        ctx.battle.discard(ctx.owner, copy)


def _discard_hand(ctx, *_):
    for copy in list(ctx.owner.hand):
        ctx.battle.discard(ctx.owner, copy)


def _pick_card(ctx, selector: str) -> CardCopy | None:
    owner = ctx.owner
    if selector == "random_card_in_hand":
        return ctx.battle.rng.choice(owner.hand) if owner.hand else None
    played = [*owner.discard_pile, *owner.hand, *owner.draw_pile]
    return next((copy for copy in reversed(played) if copy.card is owner.last_played), None)


def _freeze_card(ctx, action, _):
    copy = _pick_card(ctx, action["selector"])
    if copy:
        ctx.battle.freeze_card(ctx.owner, copy)


def _exhaust_card(ctx, action, _):
    copy = _pick_card(ctx, action["selector"])
    if copy:
        ctx.battle.exhaust(ctx.owner, copy)


def _copy_card(ctx, action, _):
    copy = _pick_card(ctx, action["selector"])
    if copy:
        ctx.owner.hand.append(CardCopy(copy.card))


def _add_card(ctx, action, _):
    owner = ctx.owner
    copy = CardCopy(ctx.battle.data.cards[action["card_id"]])
    if action["to"] == "hand":
        owner.hand.append(copy)
    elif action["to"] == "discard":
        owner.discard_pile.append(copy)
    else:
        owner.draw_pile.insert(ctx.battle.rng.randint(0, len(owner.draw_pile)), copy)


def _reduce_cost(ctx, action, _):
    owner, amount = ctx.owner, _whole(ctx, action, ctx.owner)
    if action["scope"] == "next_card":
        owner.next_card_discount += amount
        return
    copies = owner.hand if action["scope"] == "all_in_hand" else [_pick_card(ctx, "random_card_in_hand")]
    for copy in filter(None, copies):
        if action["until"] == "end_of_combat":
            copy.discount += amount
        else:
            copy.turn_discount += amount


# --- классовые механики ---


def _swap_stance(ctx, action, _):
    ctx.battle.swap_stance(ctx.owner, action["stance_id"])


def _charge_orb(ctx, action, _):
    ctx.battle.charge_orb(ctx.owner, action["element"])


def _spend_orbs(ctx, *_):
    """Число потраченных сфер прибавляется к consumed_stacks, как у снятых статусов."""
    ctx.consumed += len(ctx.owner.orbs)
    ctx.owner.orbs.clear()


# --- остальное ---


def _survive(ctx, *_):
    """Отменяет смерть. Имеет смысл только в ответ на on_lethal."""
    ctx.event.cancelled = True
    ctx.owner.hp = max(1, ctx.owner.hp)
    ctx.battle.report(Event(SURVIVED, ctx.owner, ctx.owner))


def _gain_stamina(ctx, action, targets):
    for target in targets:
        ctx.battle.gain_stamina(target, _whole(ctx, action, target))


def _set_stamina(ctx, action, targets):
    for target in targets:
        ctx.battle.gain_stamina(target, action["value"] - target.stamina)


def _roll(ctx, action, _):
    ctx.lucky = ctx.battle.rng.random() < action["chance"]


def _cancel_attack(ctx, *_):
    ctx.event.cancelled = True


def _set_flag(ctx, action, _):
    ctx.owner.flags[action["name"]] = action["value"]


_ACTIONS: dict[str, Callable[[Context, dict, list[Creature]], None]] = {
    "deal_damage": _deal_damage,
    "gain_block": _gain_block,
    "lose_block": _lose_block,
    "break_block": _break_block,
    "heal": _heal,
    "kill": _kill,
    "apply_status": _apply_status,
    "remove_status": _remove_status,
    "transfer_status": _transfer_status,
    "consume_status": _consume_status,
    "draw": _draw,
    "discard": _discard,
    "discard_hand": _discard_hand,
    "freeze_card": _freeze_card,
    "exhaust_card": _exhaust_card,
    "copy_card": _copy_card,
    "add_card": _add_card,
    "reduce_cost": _reduce_cost,
    "gain_stamina": _gain_stamina,
    "set_stamina": _set_stamina,
    "swap_stance": _swap_stance,
    "charge_orb": _charge_orb,
    "spend_orbs": _spend_orbs,
    "survive": _survive,
    "roll": _roll,
    "cancel_attack": _cancel_attack,
    "set_flag": _set_flag,
}
