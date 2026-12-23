"""Текст карты по её эффектам: цифры на карте не могут разойтись с правилами."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from core.cards.card import Card
from core.effects import vocabulary as words
from core.effects.formula import spell

if TYPE_CHECKING:
    from core.data_loader.card_library import CardLibrary

# Кому? — для «Наносит 5 урона …»
_TO = {
    "target": "", "opponent": "", "self": " себе",
    "all_enemies": " всем врагам", "all_allies": " всем союзникам", "all": " всем на поле",
    "all_summons": " всем вашим призывам", "random_enemy": " случайному врагу", "random_ally": " случайному союзнику",
    "lowest_hp_enemy": " врагу с наименьшим здоровьем", "highest_block_enemy": " врагу с наибольшей Защитой",
    "last_attacker": " последнему атаковавшему",
}  # fmt: skip
# С кого? — для «Снимает статус …»
_FROM = {
    "target": "с врага", "opponent": "с врага", "self": "с вас",
    "all_enemies": "со всех врагов", "all_allies": "со всех союзников", "all": "со всех на поле",
    "all_summons": "со всех ваших призывов", "random_enemy": "со случайного врага", "random_ally": "со случайного союзника",
    "lowest_hp_enemy": "с врага с наименьшим здоровьем", "highest_block_enemy": "с врага с наибольшей Защитой",
    "last_attacker": "с последнего атаковавшего",
}  # fmt: skip
_WITH = {"fire": " огнём", "frost": " льдом", "lightning": " молнией", "holy": " светом", "poison": " ядом", "ethereal": " эфиром"}
_BONUS = {
    "self.block": "ваша Защита", "target.block": "Защита цели",
    "self.missing_hp": "потерянное здоровье", "cards_played_this_turn": "число сыгранных за ход карт",
}  # fmt: skip
_STANCE = {"steadfast": "Незыблемости", "retribution": "Воздаяния", "mercy": "Благодати"}
_ELEMENT = {"fire": "Огня", "frost": "Льда", "earth": "Земли", "air": "Воздуха"}
_STAT = {
    "self.block": "ваша Защита", "target.block": "Защита цели", "self.hp_percent": "ваше здоровье",
    "target.hp_percent": "здоровье цели", "self.stamina": "ваша стамина",
    "self.hand": "карт в вашей руке", "event.amount": "величина события", "event.blocked": "урон, принятый Защитой",
    "event.hp_lost": "урон по здоровью",
}  # fmt: skip


def describe(card: Card, library: CardLibrary) -> str:
    """Свой текст карты, а если его нет — собранный из эффектов."""
    if card.description:
        return card.description
    parts = [f"{_need(card.requires, library)}."] if card.requires else []
    parts += [_block(block, library) for block in card.effects]
    for modifier in card.modifiers:
        amount = modifier["amount"]
        when = f", {_lower(_condition(modifier['condition'], library))}" if modifier.get("condition") else ""
        parts.append(f"{'Дешевле' if amount < 0 else 'Дороже'} на {abs(amount)}{when}.")
    if card.per_turn:
        parts.append(f"Не более {card.per_turn} {plural(card.per_turn, 'раза', 'раз', 'раз')} за ход.")
    if card.exhaust:
        parts.append("Сжигается.")
    return " ".join(part for part in parts if part)


def _need(condition: dict, library: CardLibrary) -> str:
    """Условие розыгрыша. Самое частое — запас Защиты — говорим короче."""
    if condition.get("stat") == "self.block" and condition.get("op") == ">=":
        return f"Нужно {condition['value']} Защиты"
    return f"Можно сыграть, {_lower(_condition(condition, library))}"


def plural(number: Any, one: str, few: str, many: str) -> str:
    """1 карту, 2 карты, 5 карт. Для формул берёт последнюю форму."""
    if not isinstance(number, int):
        return many
    if number % 10 == 1 and number % 100 != 11:
        return one
    if 2 <= number % 10 <= 4 and not 12 <= number % 100 <= 14:
        return few
    return many


def _block(block: dict, library: CardLibrary) -> str:
    shared = {"target": block["target"]} if block.get("target") else {}
    sentences = [sentence for action in block["actions"] if (sentence := _action({**shared, **action}, library))]
    if not sentences:
        return ""
    start = []
    if block.get("trigger", "on_play") != "on_play":
        start.append(words.label_of(words.TRIGGERS, block["trigger"]))
    if block.get("condition"):
        condition = _condition(block["condition"], library)
        start.append(condition if not start else _lower(condition))
    if start:
        sentences[0] = f"{', '.join(start)}: {_lower(sentences[0])}"
    return " ".join(f"{sentence}." for sentence in sentences)


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]


def _accusative(name: str) -> str:
    """Глубокая рана → Глубокую рану, Концентрация → Концентрацию. Остальные названия статусов не меняются."""
    if name.endswith("ия"):
        return name[:-1] + "ю"
    if not name.endswith("а"):
        return name
    return re.sub(r"ая\b", "ую", name)[:-1] + "у"


def _status(status_id: str, library: CardLibrary) -> str:
    status = library.statuses.get(status_id)
    return status.name if status else status_id


def _action(action: dict, library: CardLibrary) -> str:
    writer = _WRITERS.get(action.get("type"))
    if writer is None:
        return ""
    aim = action.get("target") or {}
    target = aim.get("selector") or words.ACTIONS[action["type"]].target
    text = writer(action, target, library)
    if text and target:
        text += _narrowing(aim, library)
    for key, start in (("on_success", "При удаче"), ("on_fail", "При неудаче")):
        if text and action.get(key):
            return f"{start} {_lower(text)}"
    return text


def _narrowing(aim: dict, library: CardLibrary) -> str:
    """Уточнения цели: «, кроме вас», «, целей: 2», «, только Нежить»."""
    tags = [library.tags.get(tag, str(tag)) for tag in words.filter_tags(aim.get("filter"))]
    text = ", кроме вас" if aim.get("exclude_self") else ""
    text += f", целей: {aim['count']}" if aim.get("count", 1) != 1 else ""
    return text + (f", только {' или '.join(tags)}" if tags else "")


def _damage(action: dict, target: str, _) -> str:
    amount, bonus = action.get("amount", 0), action.get("bonus")
    kind = _WITH.get(action.get("damage_type"), "")
    extra = ""
    if isinstance(bonus, dict):
        times = f" × {bonus['mult']:g}" if bonus["mult"] != 1 else ""
        extra = _BONUS.get(bonus["stat"], bonus["stat"]) + times
    if target == "self":
        text = f"Вы теряете {spell(amount)} здоровья" if action.get("pierce") else f"Наносит вам {spell(amount)} урона{kind}"
        text += f" + {extra}" if extra else ""
    elif isinstance(amount, str) or (extra and not amount):
        text = f"Наносит урон{kind}{_TO.get(target, '')}: {extra if not amount else spell(amount) + (f' + {extra}' if extra else '')}"
    else:
        text = f"Наносит {amount} урона{kind}{_TO.get(target, '')}" + (f" + {extra}" if extra else "")
    if action.get("pierce") and target != "self":
        text += " сквозь защиту"
    times = action.get("times", 1)
    return f"{text} {times} {plural(times, 'раз', 'раза', 'раз')}" if times > 1 else text


def _gain_block(action, target, _):
    return f"Даёт {spell(action.get('amount'))} Защиты" + ("" if target == "self" else _TO.get(target, ""))


def _lose_block(action, target, _):
    amount, percent = action.get("amount", 0), action.get("percent", 0)
    sizes = [spell(amount)] if amount or not percent else []
    sizes += [f"{percent}%"] if percent else []
    verb = "Вы теряете" if target == "self" else "Сбивает"
    owner = "" if target in ("self", "target", "opponent") else f" {_FROM.get(target, 'с цели')}"
    return f"{verb} {' и ещё '.join(sizes)} Защиты{owner}"


def _heal(action, target, _):
    amount, percent = action.get("amount", 0), action.get("percent_of_missing", 0)
    sizes = [f"{spell(amount)} здоровья"] if amount or not percent else []
    sizes += [f"{percent}% потерянного здоровья"] if percent else []
    return f"Восстанавливает {' и '.join(sizes)}" + ("" if target == "self" else _TO.get(target, ""))


def _apply_status(action, target, library):
    name = _accusative(_status(action.get("status"), library))
    stacks, duration = action.get("stacks", 1), action.get("duration", 0)
    details = [str(stacks)] if stacks != 1 else []
    details += [f"{duration} {plural(duration, 'ход', 'хода', 'ходов')}"] if duration else []
    suffix = f" ({', '.join(details)})" if details else ""
    if target == "self":
        return f"Вы получаете {name}{suffix}"
    return f"Накладывает{_TO.get(target, '')} {name}{suffix}"


def _remove_status(action, target, library):
    status, stacks = action.get("status"), action.get("stacks", 0)
    if status == words.ANY_NEGATIVE:
        what = "случайный отрицательный статус"
    elif status == words.ALL_NEGATIVE:
        what = "все отрицательные статусы"
    else:
        what = _accusative(_status(status, library)) + (f" ({stacks})" if stacks else "")
    return f"Снимает {_FROM.get(target, 'с цели')} {what}"


def _draw(action, *_):
    count = action.get("count", 1)
    return f"Добирает {count} {plural(count, 'карту', 'карты', 'карт')}"


def _discard(action, *_):
    count = action.get("count", 1)
    which = plural(count, "случайную", "случайные", "случайных") + " " if action.get("selector") == "random" else ""
    choice = " на выбор" if action.get("selector") == "self" else ""
    return f"Сбрасывает {count} {which}{plural(count, 'карту', 'карты', 'карт')}{choice}"


def _reduce_cost(action, *_):
    scope = {
        "next_card": "Следующая карта стоит",
        "random_in_hand": "Случайная карта в руке стоит",
        "all_in_hand": "Все карты в руке стоят",
    }
    until = " до конца боя" if action.get("until") == "end_of_combat" else " до конца хода"
    if action.get("scope") == "next_card" and action.get("until") == "end_of_turn":
        until = ""
    return f"{scope.get(action.get('scope'), '')} на {spell(action.get('amount'))} меньше{until}"


def _add_card(action, _, library):
    card = library.cards.get(action.get("card_id"))
    place = {"hand": "в руку", "draw_pile": "в колоду", "discard": "в сброс"}.get(action.get("to"), "")
    battle = " до конца боя" if action.get("ephemeral") else ""
    return f"Добавляет «{card.name if card else action.get('card_id') or '…'}» {place}{battle}"


def _gain_stamina(action, *_):
    amount = action.get("amount", 1)
    return f"Восстанавливает {spell(amount)} {plural(amount, 'стамину', 'стамины', 'стамины')}"


_CARD = {"random_card_in_hand": "случайную карту в руке", "last_played_card": "последнюю сыгранную карту"}

_WRITERS = {
    "deal_damage": _damage,
    "gain_block": _gain_block,
    "lose_block": _lose_block,
    "break_block": lambda action, target, _: f"Снимает {_FROM.get(target, 'с цели')} всю Защиту",
    "heal": _heal,
    "apply_status": _apply_status,
    "remove_status": _remove_status,
    "transfer_status": lambda action, _, lib: f"Передаёт врагу {_accusative(_status(action.get('status'), lib))}",
    "consume_status": lambda action, target, lib: (
        f"Поглощает {_FROM.get(target, 'с цели')} {_accusative(_status(action.get('status'), lib))}"
    ),
    "draw": _draw,
    "discard": _discard,
    "discard_hand": lambda *_: "Сбрасывает всю руку",
    "freeze_card": lambda action, *_: f"До конца хода замораживает {_CARD.get(action.get('selector'), '')}",
    "exhaust_card": lambda action, *_: f"Сжигает {_CARD.get(action.get('selector'), '')}",
    "reduce_cost": _reduce_cost,
    "copy_card": lambda action, *_: f"Копирует {_CARD.get(action.get('selector'), '')}",
    "add_card": _add_card,
    "gain_stamina": _gain_stamina,
    "set_stamina": lambda action, *_: f"Стамина становится равна {action.get('value')}",
    "gain_gold": lambda action, *_: f"Даёт {spell(action.get('amount'))} золота",
    "lose_gold": lambda action, *_: f"Отнимает {action.get('percent')}% золота",
    "summon": lambda action, *_: f"Призывает существо «{action.get('summon_id') or '…'}»",
    "kill": lambda action, *_: f"Убивает: {_lower(words.label_of(words.CREATURES, action.get('selector')))}",
    "swap_stance": lambda action, *_: f"Переводит под Столп {_STANCE.get(action.get('stance_id'), '')}",
    "charge_orb": lambda action, *_: f"Заряжает сферу {_ELEMENT.get(action.get('element'), '')}",
    "spend_orbs": lambda *_: "Тратит все сферы",
    "survive": lambda *_: "Спасает от смертельного удара",
    "trigger_combo": lambda action, *_: f"Запускает комбо «{action.get('combo_id') or '…'}»",
    "cancel_attack": lambda *_: "Отменяет атаку",
    "redirect": lambda action, *_: f"Перенаправляет удар: {_lower(words.label_of(words.CREATURES, action.get('selector')))}",
    "set_flag": lambda *_: "",  # служебное действие, игроку не показываем
    "roll": lambda action, *_: f"Бросок на удачу: {round(action.get('chance', 0) * 100)}%",
}


def _condition(condition: dict, library: CardLibrary) -> str:
    kind = words.condition_kind(condition)
    if kind == "stat":
        op = words.label_of(words.OPERATORS, condition.get("op"))
        percent = "%" if str(condition["stat"]).endswith("percent") else ""
        return f"Если {_STAT.get(condition['stat'], condition['stat'])} {op} {condition.get('value')}{percent}"
    who = "у вас" if condition.get("on") == "self" else "у цели"
    if kind == "has_status":
        stacks = str(condition.get("stacks", ">= 1")).split()[-1]
        amount = f" ({stacks}+)" if stacks != "1" else ""
        return f"Если {who} {_status(condition['has_status'], library)}{amount}"
    if kind == "has_tag":
        return f"Если {who} есть тег «{library.tags.get(condition['has_tag'], condition['has_tag'])}»"
    if kind == "cards_played":
        number = str(condition["cards_played_this_turn"]).split()[-1]
        return f"Если за ход сыграно карт: {number}+"
    if kind == "every_nth_card":
        return f"Каждая {str(condition['cards_played_this_turn']).split()[-1]}-я карта за ход"
    if kind == "active_stance":
        return f"Под Столпом {_STANCE.get(condition['active_stance'], '')}"
    if kind == "status_applied":
        return f"Если в этом ходу наложен статус {_status(condition['status_applied_this_turn'], library)}"
    if kind == "status_meets_status":
        new, old = _status(condition["status"], library), _status(condition["target_has"], library)
        return f"Если на цель со статусом {old} наложен статус {new}"
    if kind == "source":
        return f"Если тип урона — {_lower(words.label_of(words.DAMAGE_TYPES, condition['source']))}"
    if kind == "phase":
        return f"В {condition['phase']}-й фазе босса"
    if kind == "orbs":
        return f"Если в Призме есть сферы {_ELEMENT.get(condition['orbs'], '')}: {str(condition['count']).split()[-1]}+"
    if kind == "resonance":
        return f"При выбросе {_ELEMENT.get(condition['resonance'], '')}"
    if kind == "distinct" and condition.get("op") == ">=":
        stances, least = condition["count_distinct"].startswith("stances"), condition.get("value")
        if stances and least == 1:
            return "Если за ход Столп менялся"
        return f"Если за ход вы опирались на {least}+ Столпа" if stances else f"Если за ход собраны {least}+ разные стихии"
    if kind == "distinct":
        op = words.label_of(words.OPERATORS, condition.get("op"))
        return f"Если разных за ход ({_lower(words.label_of(words.COUNTERS, condition['count_distinct']))}) {op} {condition.get('value')}"
    if kind == "first_attack":
        return "Если это первая атака за ход"
    if kind == "round":
        return f"Каждый {str(condition['round']).split()[-1]}-й раунд"
    simple = {"critical": "При критическом ударе", "attack": "Если это атака",
              "pierce": "Если удар идёт сквозь защиту", "by_card": "Если это действие карты"}  # fmt: skip
    if kind in simple:
        return simple[kind]
    return "При особом условии"
