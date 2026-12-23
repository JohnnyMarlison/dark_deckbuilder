# Heroes Cards and Decks

Тёмно-фэнтезийная карточная RPG на Python и pygame-ce. Сейчас это V0.0.1 Alpha: каркас движка, главное меню, настройки и редактор карт. Боя пока нет.

Правила игры и дорожная карта: [tasks/new_concept.md](tasks/new_concept.md).

![Главное меню](docs/menu.jpg)

## Готовая сборка для Windows

Архив с игрой и редактором лежит в [builds/](builds). Распакуйте его целиком и запустите `HeroesCardsAndDecks.exe` или `CardEditor.exe`. Python не нужен.

## Запуск из исходников

Нужен Python 3.12 или новее.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux и macOS
pip install -r requirements.txt
python main.py
```

`python main.py --dev` включает панель разработчика, она открывается по F1.

## Редактор карт

```bash
python card_editor.py
```

![Редактор карт](docs/card_editor.jpg)

В нём можно создать, скопировать, изменить и удалить карту: название, стоимость, тип, эффекты и пулы, в которых она есть. Текст карты составляется из эффектов сам, но его можно заменить своим. Карту с ошибкой редактор не сохранит и объяснит, что исправить.

- Каждая карта лежит в отдельном файле в `data/`. Папку выбирает первый владелец, например `data/heroes/warrior/cards/`.
- Карта без пула попадает в `data/cards/unassigned/`.
- Новые действия и условия описываются в `core/cards/vocabulary.py`, в редакторе они появятся сами.
- `--data путь` открывает карты из другой папки. Так можно править проект собранным `CardEditor.exe`.

Условия «и», «или», «не», лимиты и приоритет эффекта редактор сохраняет, но изменить их можно только в файле.

## Управление

| Действие | Клавиши |
|---|---|
| Выбрать пункт | Стрелки, Tab |
| Подтвердить | Enter, пробел |
| Назад | Esc |
| Полный экран | F11, Alt+Enter |
| Сохранить карту, новая карта (в редакторе) | Ctrl+S, Ctrl+N |

Мышь и сенсорный экран работают везде.

## Где лежат сохранения

- Windows: `%APPDATA%\HeroesCardsAndDecks`
- Linux: `~/.local/share/HeroesCardsAndDecks`
- macOS: `~/Library/Application Support/HeroesCardsAndDecks`

Там же лежит `log.txt`, журнал последнего запуска. У редактора своя папка внутри, `card_editor`. Переменная окружения `HCD_HOME` задаёт другую папку.

## Устройство проекта

```text
main.py         Точка входа игры
card_editor.py  Точка входа редактора карт
config.py       Размер холста, отступы, лимиты, версия
core/           Правила игры и карты на чистом Python, без pygame
data/           Карты, владельцы, статусы и теги в JSON
engine/         Окно, ввод, звук, сохранения, виджеты, игровой цикл
visuals/        Процедурная отрисовка
views/          Экраны
dev_tools/      Отладка и редактор карт, в релиз не входят
assets/         Шрифты
installer/      Сборка .exe и проверка архива
builds/         Готовые архивы для тестирования
tests/          Автотесты
legacy/         Старая версия на Arcade
```

## Тесты

```bash
pip install pytest
python -m pytest
```

Монитор и звуковая карта для них не нужны.

## Сборка

GitHub Actions на каждый push с кодом прогоняет тесты, собирает обе программы и проверяет архив на Windows. Чтобы новый архив попал в `builds/`, добавьте `[build]` в сообщение коммита.

На своём компьютере с Windows:

```bash
pip install pyinstaller pillow
python installer/build.py
```

## Старая версия

Игра на Arcade лежит в `legacy/`, пока её спрайты и звуки не перенесены:

```bash
pip install arcade
cd legacy
python main.py
```
