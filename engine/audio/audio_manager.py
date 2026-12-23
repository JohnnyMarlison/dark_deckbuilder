"""Громкость и воспроизведение звуков."""

from __future__ import annotations

import logging

import pygame

from engine.audio import synth

log = logging.getLogger(__name__)


class AudioManager:
    """Если звуковой карты нет, игра работает молча."""

    def __init__(self, sfx_volume: float, music_volume: float):
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._sfx_volume = sfx_volume
        mixer = pygame.mixer.get_init()
        self.available = mixer is not None
        if mixer is None:
            log.warning("Звук недоступен: микшер не запущен")
            return
        rate, _, channels = mixer
        for name in synth.SOUNDS:
            self._sounds[name] = pygame.mixer.Sound(buffer=synth.render(name, rate, channels))
        self.set_volumes(sfx_volume, music_volume)

    def set_volumes(self, sfx: float, music: float) -> None:
        self._sfx_volume = sfx
        if self.available:
            pygame.mixer.music.set_volume(music)

    def play(self, name: str) -> None:
        sound = self._sounds.get(name)
        if sound and self._sfx_volume > 0:
            sound.set_volume(self._sfx_volume)
            sound.play()
