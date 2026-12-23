# Heroes Cards and Decks

Тёмно-фэнтезийная карточная RPG на Python и pygame-ce. Сейчас это V0.0.1 Alpha: каркас движка, главное меню и настройки. Боя пока нет.

Правила игры и дорожная карта: [tasks/new_concept.md](tasks/new_concept.md).

![Главное меню](docs/menu.jpg)

## Запуск

Нужен Python 3.12 или новее.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux и macOS
pip install -r requirements.txt
python main.py
```

`python main.py --dev` включает панель разработчика, она открывается по F1.

## Управление

| Действие | Клавиши |
|---|---|
| Выбрать пункт | Стрелки, Tab |
| Подтвердить | Enter, пробел |
| Назад | Esc |
| Полный экран | F11, Alt+Enter |

Мышь и сенсорный экран работают везде.

## Где лежат сохранения

- Windows: `%APPDATA%\HeroesCardsAndDecks`
- Linux: `~/.local/share/HeroesCardsAndDecks`
- macOS: `~/Library/Application Support/HeroesCardsAndDecks`

Переменная окружения `HCD_HOME` задаёт другую папку.

## Устройство проекта

```text
main.py       Точка входа: одна копия игры, движок, главное меню
config.py     Размер холста, отступы, лимиты, версия
core/         Правила игры на чистом Python, без pygame
engine/       Окно, ввод, звук, сохранения, виджеты, игровой цикл
visuals/      Процедурная отрисовка
views/        Экраны
dev_tools/    Отладка, в релиз не входит
assets/       Шрифты
tests/        Автотесты
legacy/       Старая версия на Arcade
```

## Тесты

```bash
pip install pytest
python -m pytest
```

Монитор и звуковая карта для них не нужны.

## Старая версия

Игра на Arcade лежит в `legacy/`, пока её спрайты и звуки не перенесены:

```bash
pip install arcade
cd legacy
python main.py
```
