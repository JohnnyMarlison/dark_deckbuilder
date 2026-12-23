"""God-Mode. Пока только переключатель: бой, который его прочитает, появится на этапе 3."""

from dataclasses import dataclass


@dataclass
class GodMode:
    enabled: bool = False
