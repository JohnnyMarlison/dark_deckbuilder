"""Журнал боя: события простыми словами, чтобы видеть порядок триггеров."""

from __future__ import annotations

from core.combat.events import FROZEN, IMMUNE, MISSED, ORB, REACTION, SURVIVED, UNSUPPORTED, Event
from core.data_loader.game_data import GameData
from core.effects import vocabulary as words
from core.locale import tr


def cause_of(event: Event, data: GameData) -> str:
    """Чьё правило сработало: статус, реакция или локация."""
    kind, _, key = event.cause.partition(".")
    names = {"status": data.statuses, "reaction": data.reactions, "location": data.locations}.get(kind, {})
    return names[key].name if key in names else ""


def line_of(event: Event, data: GameData) -> str:
    """Строка журнала. Пустая — событие показывать незачем."""
    who = event.target.name if event.target else ""
    text = _WORDS.get(event.kind, lambda *_: "")(event, who, data)
    if not text:
        return ""
    cause = cause_of(event, data)
    return "› " * min(3, event.depth) + text + (f" ({cause})" if cause and cause not in text else "")


def _damage(event: Event, who: str, _) -> str:
    parts = [f"−{event.hp_lost} здоровья"] if event.hp_lost else []
    if event.blocked:
        parts.append(f"Защита приняла {event.blocked}")
    return f"{who}: {', '.join(parts)}" + (", критический удар" if event.critical else "")


def _status(event: Event, who: str, data: GameData) -> str:
    if data.statuses[event.status].instant:
        return f"{who}: {data.statuses[event.status].name}"
    sign = "−" if event.kind == "on_status_removed" else "+"
    left = event.after.statuses.get(event.status, 0)
    return f"{who}: {data.statuses[event.status].name} {sign}{event.amount}, стало {left}"


_WORDS = {
    "on_play": lambda event, who, _: f"{event.source.name}: «{event.card.name}»",
    "on_damage_taken": _damage,
    "on_block_gained": lambda event, who, _: f"{who}: +{event.amount} Защиты",
    "on_block_broken": lambda event, who, _: f"{who}: Защита пробита",
    "on_heal": lambda event, who, _: f"{who}: +{event.amount} здоровья",
    "on_heal_blocked": lambda event, who, _: f"{who}: лечение меньше на {event.amount}",
    "on_status_applied": _status,
    "on_status_removed": _status,
    "on_death": lambda event, who, _: f"{who} погибает",
    "on_turn_start": lambda event, who, _: f"— ход: {who} —",
    "stamina": lambda event, who, _: f"{who}: +{event.amount} стамины",
    MISSED: lambda event, who, _: f"Промах по цели «{who}»",
    IMMUNE: lambda event, who, data: f"{who}: {data.statuses[event.status].name} не действует",
    REACTION: lambda event, who, data: f"Реакция «{data.reactions[event.status].name}»",
    "on_stance_swapped": lambda event, who, _: f"{who}: {tr(f'stance.{event.status}')}",
    "on_resonance": lambda event, who, _: f"{who}: {tr(f'resonance.{event.status}').lower()}",
    "on_phase_change": lambda event, who, _: f"{who}: фаза {event.amount}",
    SURVIVED: lambda event, who, _: f"{who} переживает смертельный удар",
    FROZEN: lambda event, who, _: f"{who}: карта «{event.card.name}» заморожена",
    ORB: lambda event, who, _: f"{who}: сфера «{tr(f'element.{event.status}')}»",
    UNSUPPORTED: lambda event, who, _: f"Пока не работает: {words.ACTIONS[event.status].label}",
}
