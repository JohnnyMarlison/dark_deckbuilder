"""Словарь языка эффектов: какие бывают триггеры, цели, условия и действия.

Повторяет раздел «Формальный язык эффектов» из tasks/new_concept.md. По нему
работают бой, проверка данных и редактор карт: новое действие достаточно описать здесь.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

Options = tuple[tuple[Any, str], ...]

CARD_TYPES: Options = (("attack", "Атака"), ("defense", "Защита"), ("spell", "Заклинание"), ("heal", "Исцеление"))

TRIGGERS: Options = (
    ("on_play", "При розыгрыше"),
    ("on_draw", "При доборе карты"),
    ("on_discard", "При сбросе карты"),
    ("on_exhaust", "При сжигании карты"),
    ("on_card_played_by_owner", "Владелец сыграл любую карту"),
    ("on_shuffle", "Колода перемешана"),
    ("on_turn_start", "Начало хода"),
    ("on_turn_end", "Конец хода"),
    ("on_round_start", "Начало раунда"),
    ("on_round_end", "Конец раунда"),
    ("on_combat_start", "Начало боя"),
    ("on_combat_end", "Конец боя"),
    ("on_hit", "Атака попала"),
    ("on_attacked", "Владельца атакуют"),
    ("on_damage_dealt", "Урон нанесён"),
    ("on_damage_taken", "Урон получен"),
    ("on_block_gained", "Получена Защита"),
    ("on_block_broken", "Защита пробита до 0"),
    ("on_block_lost", "Защита потеряна"),
    ("on_heal", "Здоровье восстановлено"),
    ("on_heal_blocked", "Лечение заблокировано"),
    ("on_overheal", "Лечение сверх максимума"),
    ("on_status_applied", "Наложен статус"),
    ("on_status_removed", "Снят статус"),
    ("on_status_tick", "Сработал статус в конце хода"),
    ("on_summon", "Появился призыв"),
    ("on_lethal", "Смертельный удар"),
    ("on_death", "Существо умерло"),
    ("on_revive", "Существо воскресло"),
    ("on_phase_change", "Босс сменил фазу"),
    ("on_stance_swapped", "Сменён Столп"),
    ("on_resonance", "Стихийный выброс"),
    ("on_stamina_spent", "Потрачена стамина"),
    ("on_gold_gained", "Получено золото"),
    ("on_loot_chosen", "Выбрана награда"),
    ("on_craft", "Создан предмет"),
    ("on_card_upgraded", "Карта улучшена"),
)

CREATURES: Options = (
    ("target", "Цель карты"),
    ("self", "Владелец карты"),
    ("opponent", "Противник"),
    ("all_enemies", "Все враги"),
    ("all_allies", "Все союзники"),
    ("all", "Все на поле"),
    ("all_summons", "Все свои призывы"),
    ("random_enemy", "Случайный враг"),
    ("random_ally", "Случайный союзник"),
    ("lowest_hp_enemy", "Враг с мин. здоровьем"),
    ("highest_block_enemy", "Враг с макс. Защитой"),
    ("last_attacker", "Последний напавший"),
)
CARDS_IN_PLAY: Options = (("random_card_in_hand", "Случайная в руке"), ("last_played_card", "Последняя сыгранная"))

DAMAGE_TYPES: Options = (
    ("physical", "Физический"),
    ("fire", "Огненный"),
    ("frost", "Ледяной"),
    ("lightning", "Молния"),
    ("holy", "Святой"),
    ("poison", "Ядовитый"),
    ("ethereal", "Эфирный"),
)
STANCES: Options = (("steadfast", "Незыблемость"), ("retribution", "Воздаяние"), ("mercy", "Благодать"))
ELEMENTS: Options = (("fire", "Огонь"), ("frost", "Лёд"), ("earth", "Земля"), ("air", "Воздух"))
STATS: Options = (
    ("self.block", "Своя Защита"),
    ("target.block", "Защита цели"),
    ("self.hp_percent", "Своё здоровье, %"),
    ("target.hp_percent", "Здоровье цели, %"),
    ("self.stamina", "Своя стамина"),
    ("self.hand", "Карт в своей руке"),
    ("event.amount", "Величина события"),
    ("event.blocked", "Урон, принятый Защитой"),
    ("event.hp_lost", "Урон по здоровью"),
)
BONUS_STATS: Options = (
    ("self.block", "Своя Защита"),
    ("target.block", "Защита цели"),
    ("self.missing_hp", "Потерянное здоровье"),
    ("cards_played_this_turn", "Сыграно карт за ход"),
)
OPERATORS: Options = (("<", "меньше"), ("<=", "не больше"), ("==", "равно"), (">=", "не меньше"), (">", "больше"))
COUNTERS: Options = (("stances_activated_this_turn", "Столпы Паладина"), ("elements_charged_this_turn", "Стихии Элементалиста"))
ANY_NEGATIVE, ALL_NEGATIVE = "any_negative", "all_negative"
CLEANSE: Options = ((ANY_NEGATIVE, "Случайный отрицательный"), (ALL_NEGATIVE, "Все отрицательные"))


@dataclass(frozen=True)
class Param:
    """Один параметр действия или условия.

    kind: int, amount (число или формула), chance (доля, показываем в процентах),
    flag, choice, status, removable_status, tag, card, text, bonus,
    compare (строка вида «>= 3» с приставкой prefix), always (всегда true).
    Необязательный параметр со значением по умолчанию в файл не пишется.
    """

    name: str
    label: str
    kind: str
    default: Any
    options: Options = ()
    minimum: int = 0
    maximum: int = 999
    optional: bool = False
    prefix: str = ""


@dataclass(frozen=True)
class ActionSpec:
    label: str
    params: tuple[Param, ...] = ()
    target: str | None = None  # цель по умолчанию; None — действию цель не нужна

    def param(self, name: str) -> Param | None:
        return next((param for param in self.params if param.name == name), None)


def _amount(default: int, label: str = "Сколько") -> Param:
    return Param("amount", label, "amount", default)


ACTIONS: dict[str, ActionSpec] = {
    "deal_damage": ActionSpec("Нанести урон", (
        _amount(6, "Урон"),
        Param("damage_type", "Тип урона", "choice", "physical", DAMAGE_TYPES),
        Param("times", "Ударов", "int", 1, minimum=1, maximum=20, optional=True),
        Param("bonus", "Прибавить к урону", "bonus", None, BONUS_STATS, optional=True),
        Param("pierce", "Сквозь защиту", "flag", False, optional=True),
    ), "target"),
    "gain_block": ActionSpec("Дать Защиту", (_amount(5),), "self"),
    "lose_block": ActionSpec("Сбить Защиту", (
        _amount(5),
        Param("percent", "Ещё % от Защиты", "int", 0, maximum=100, optional=True),
    ), "target"),
    "break_block": ActionSpec("Снять всю Защиту", (), "target"),
    "heal": ActionSpec("Вылечить", (
        _amount(5),
        Param("percent_of_missing", "Ещё % потерянного", "int", 0, maximum=100, optional=True),
    ), "self"),
    "apply_status": ActionSpec("Наложить статус", (
        Param("status", "Статус", "status", "bleed"),
        Param("stacks", "Стаков", "int", 1, minimum=1, maximum=99),
        Param("duration", "Ходов (0 — без срока)", "int", 0, maximum=99, optional=True),
    ), "target"),
    "remove_status": ActionSpec("Снять статус", (
        Param("status", "Статус", "removable_status", ANY_NEGATIVE),
        Param("stacks", "Стаков (0 — все)", "int", 0, maximum=99, optional=True),
    ), "self"),
    "transfer_status": ActionSpec("Передать статус врагу", (Param("status", "Статус", "status", "bleed"),)),
    "consume_status": ActionSpec("Поглотить статус", (Param("status", "Статус", "status", "poison"),), "target"),
    "draw": ActionSpec("Добрать карты", (Param("count", "Карт", "int", 1, minimum=1, maximum=20),)),
    "discard": ActionSpec("Сбросить карты", (
        Param("count", "Карт", "int", 1, minimum=1, maximum=20),
        Param("selector", "Какие", "choice", "random", (("random", "Случайные"), ("self", "На выбор игрока"))),
    )),
    "discard_hand": ActionSpec("Сбросить всю руку"),
    "freeze_card": ActionSpec("Заморозить карту", (Param("selector", "Какую", "choice", "random_card_in_hand", CARDS_IN_PLAY),)),
    "exhaust_card": ActionSpec("Сжечь карту", (Param("selector", "Какую", "choice", "random_card_in_hand", CARDS_IN_PLAY),)),
    "reduce_cost": ActionSpec("Удешевить карты", (
        _amount(1),
        Param("scope", "Какие", "choice", "next_card",
              (("next_card", "Следующая карта"), ("random_in_hand", "Случайная в руке"), ("all_in_hand", "Все в руке"))),
        Param("until", "Срок", "choice", "end_of_turn", (("end_of_turn", "До конца хода"), ("end_of_combat", "До конца боя"))),
    )),
    "copy_card": ActionSpec("Скопировать карту", (Param("selector", "Какую", "choice", "last_played_card", CARDS_IN_PLAY),)),
    "add_card": ActionSpec("Добавить карту", (
        Param("card_id", "Карта", "card", ""),
        Param("to", "Куда", "choice", "hand", (("hand", "В руку"), ("draw_pile", "В колоду"), ("discard", "В сброс"))),
        Param("ephemeral", "Только на этот бой", "flag", True),
    )),
    "gain_stamina": ActionSpec("Дать стамину", (_amount(1),)),
    "set_stamina": ActionSpec("Установить стамину", (Param("value", "Значение", "int", 0, maximum=20),)),
    "gain_gold": ActionSpec("Дать золото", (_amount(10),)),
    "lose_gold": ActionSpec("Отнять золото", (Param("percent", "Процент", "int", 10, minimum=1, maximum=100),)),
    "summon": ActionSpec("Призвать существо", (Param("summon_id", "id существа", "text", ""),)),
    "kill": ActionSpec("Убить", (Param("selector", "Кого", "choice", "target", CREATURES),)),
    "swap_stance": ActionSpec("Сменить Столп", (Param("stance_id", "Столп", "choice", "steadfast", STANCES),)),
    "charge_orb": ActionSpec("Зарядить сферу", (Param("element", "Стихия", "choice", "fire", ELEMENTS),)),
    "spend_orbs": ActionSpec("Потратить все сферы"),
    "survive": ActionSpec("Пережить смерть"),
    "trigger_combo": ActionSpec("Запустить комбо", (Param("combo_id", "id комбо", "text", ""),)),
    "cancel_attack": ActionSpec("Отменить атаку"),
    "redirect": ActionSpec("Перенаправить удар", (Param("selector", "На кого", "choice", "last_attacker", CREATURES),)),
    "set_flag": ActionSpec("Поставить флаг боя", (
        Param("name", "Имя флага", "text", ""),
        Param("value", "Включён", "flag", True),
    )),
    "roll": ActionSpec("Бросок на удачу", (Param("chance", "Шанс, %", "chance", 0.25, minimum=1, maximum=100),)),
}  # fmt: skip

_WHO: Options = (("target", "У цели"), ("self", "У владельца"))

# Условие узнаётся по первому параметру, а для compare — ещё и по приставке.
CONDITIONS: dict[str, ActionSpec] = {
    "stat": ActionSpec("Характеристика", (
        Param("stat", "Что", "choice", "target.block", STATS),
        Param("op", "Сравнение", "choice", "==", OPERATORS),
        Param("value", "Число", "int", 0),
    )),
    "has_status": ActionSpec("Есть статус", (
        Param("has_status", "Статус", "status", "bleed"),
        Param("on", "У кого", "choice", "target", _WHO),
        Param("stacks", "Стаков от", "compare", ">= 1", minimum=1, maximum=99, prefix=">=", optional=True),
    )),
    "has_tag": ActionSpec("Есть тег", (
        Param("has_tag", "Тег", "tag", "undead"),
        Param("on", "У кого", "choice", "target", _WHO),
    )),
    "cards_played": ActionSpec("Сыграно карт за ход", (
        Param("cards_played_this_turn", "Не меньше", "compare", ">= 3", minimum=1, maximum=50, prefix=">="),
    )),
    "every_nth_card": ActionSpec("Каждая N-я карта за ход", (
        Param("cards_played_this_turn", "N", "compare", "multiple_of 4", minimum=1, maximum=50, prefix="multiple_of"),
    )),
    "active_stance": ActionSpec("Активный Столп", (Param("active_stance", "Столп", "choice", "steadfast", STANCES),)),
    "orbs": ActionSpec("Есть сферы", (
        Param("orbs", "Стихия", "choice", "fire", ELEMENTS),
        Param("count", "Не меньше", "compare", ">= 2", minimum=1, maximum=9, prefix=">="),
    )),
    "resonance": ActionSpec("Выброс стихии", (Param("resonance", "Стихия", "choice", "fire", ELEMENTS),)),
    "status_applied": ActionSpec("Статус наложен в этом ходу", (
        Param("status_applied_this_turn", "Статус", "status", "burning"),
    )),
    "status_meets_status": ActionSpec("Статус лёг на цель с другим", (
        Param("status", "Наложен", "status", "burning"),
        Param("target_has", "На цели уже есть", "status", "poison"),
    )),
    "source": ActionSpec("Источник урона", (Param("source", "Тип урона", "choice", "fire", DAMAGE_TYPES),)),
    "phase": ActionSpec("Фаза босса", (Param("phase", "Фаза", "int", 2, minimum=1, maximum=9),)),
    "distinct": ActionSpec("Разных за ход", (
        Param("count_distinct", "Чего", "choice", "stances_activated_this_turn", COUNTERS),
        Param("op", "Сравнение", "choice", ">=", OPERATORS),
        Param("value", "Число", "int", 2, maximum=50),
    )),
    "round": ActionSpec("Каждый N-й раунд", (
        Param("round", "N", "compare", "multiple_of 3", minimum=1, maximum=50, prefix="multiple_of"),
    )),
    "attack": ActionSpec("Это атака картой", (Param("is_attack", "", "always", True),)),
    "pierce": ActionSpec("Атака сквозь защиту", (Param("is_pierce", "", "always", True),)),
    "by_card": ActionSpec("Действие вызвано картой", (Param("by_card", "", "always", True),)),
    "first_attack": ActionSpec("Первая атака за ход", (Param("is_first_attack_this_turn", "", "always", True),)),
    "critical": ActionSpec("Критический удар", (Param("is_crit", "", "always", True),)),
}  # fmt: skip


def label_of(options: Options, value: Any) -> str:
    """Подпись варианта или само значение, если его нет в списке."""
    return next((label for key, label in options if key == value), str(value))


def new_action(kind: str) -> dict:
    """Действие с обычными значениями параметров."""
    spec = ACTIONS[kind]
    action: dict = {"type": kind}
    if spec.target:
        action["target"] = {"selector": spec.target}
    action |= {param.name: param.default for param in spec.params if not param.optional}
    return action


def new_condition(kind: str) -> dict:
    return {param.name: param.default for param in CONDITIONS[kind].params if not param.optional}


def condition_kind(condition: dict) -> str | None:
    """Вид простого условия. None для составных (all, any, not) и незнакомых."""
    for kind, spec in CONDITIONS.items():
        first = spec.params[0]
        if first.name not in condition or not set(condition) <= {param.name for param in spec.params}:
            continue
        if first.kind != "compare" or str(condition[first.name]).startswith(first.prefix):
            return kind
    return None


def filter_tags(rule: Any) -> list:
    """Теги из фильтра цели: {"has_tag": "undead"} или {"has_tag_any": ["beast", "shadow"]}.

    Другие фильтры — обычные условия, где target — проверяемое существо.
    """
    if not isinstance(rule, dict) or len(rule) != 1:
        return []
    if "has_tag" in rule:
        return [rule["has_tag"]]
    tags = rule.get("has_tag_any")
    return list(tags) if isinstance(tags, list) else []


# --- когда чей эффект срабатывает ---

# В этих событиях эффект принадлежит тому, кто действует, а в остальных — тому, с кем случилось.
ACTOR_TRIGGERS = frozenset({
    "on_play", "on_draw", "on_discard", "on_exhaust", "on_card_played_by_owner", "on_shuffle", "on_hit", "on_damage_dealt",
    "on_stamina_spent", "on_gold_gained", "on_loot_chosen", "on_craft", "on_card_upgraded", "on_stance_swapped", "on_resonance",
})  # fmt: skip
# Касаются всего поля сразу.
SHARED_TRIGGERS = frozenset({"on_combat_start", "on_combat_end", "on_round_start", "on_round_end"})

# --- то, что есть только у статусов, реакций и локаций ---

# Что меняет модификатор. Все в процентах, кроме стоимости карт: она меняется на число.
MODIFIED: Options = (
    ("damage_dealt", "Урон атак владельца"),
    ("damage_taken", "Урон атак по владельцу"),
    ("block_gained", "Получаемая Защита"),
    ("healing", "Лечение"),
    ("stamina", "Стамина в начале хода"),
    ("card_cost", "Стоимость карт"),
)
FLAT_MODIFIED = "card_cost"

INSTANT = "at_once"
# Когда статус слабеет. Без этого поля он держится, пока его не снимут.
EXPIRY: Options = (
    (INSTANT, "Сразу: сработал и пропал"),
    ("by_one", "−1 в конце хода владельца"),
    ("turn_end", "Весь в конце хода владельца"),
    ("turn_start", "Весь в начале следующего хода владельца"),
)
# Что статус делает с новым отрицательным статусом. Каждое срабатывание тратит 1 стак.
WARDS: Options = (("absorb", "Поглощает"), ("reflect", "Возвращает врагу"))
# Что значит число рядом со статусом
COUNTS: Options = (("stacks", "Стаки"), ("turns", "Ходы"))
