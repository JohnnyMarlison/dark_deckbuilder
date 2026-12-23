"""Синтез звуков без аудиофайлов. Перенесено из legacy/audio/synth.py."""

from __future__ import annotations

import math
from array import array
from collections.abc import Callable


def ui_click(t: float) -> float:
    """Мягкий приглушённый щелчок: тон 330 Гц, который плавно опускается до 260."""
    duration = 0.065
    if t >= duration:
        return 0.0
    attack = min(1.0, t / 0.008)
    tone = math.sin(2 * math.pi * (330.0 - 70.0 * t / duration) * t)
    return tone * attack * math.exp(-t * 52.0) * 0.18


SOUNDS: dict[str, tuple[Callable[[float], float], float]] = {
    "ui_click": (ui_click, 0.065),  # волна и длительность в секундах
}


def render(name: str, rate: int, channels: int) -> bytes:
    """16-битный звук в формате микшера."""
    wave, duration = SOUNDS[name]
    samples = array("h")
    for i in range(int(rate * duration)):
        value = max(-1.0, min(1.0, wave(i / rate)))
        samples.extend([int(value * 32767)] * channels)
    return samples.tobytes()
