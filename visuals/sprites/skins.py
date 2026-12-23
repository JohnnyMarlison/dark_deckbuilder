"""Все облики существ по их id."""

from visuals.sprites.foes import FOES
from visuals.sprites.heroes import HEROES
from visuals.sprites.skin import Skin

SKINS: dict[str, Skin] = {**HEROES, **FOES}
