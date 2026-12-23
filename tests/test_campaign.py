"""Экраны похода: от меню до итога, как это делает игрок."""

import pytest

from core.modes.arcade_run import SAVE_NAME
from views.battle.hand import HandCard

KILL = [{"type": "deal_damage", "target": {"selector": "target"}, "amount": 9999}]


@pytest.fixture
def traveller(player):
    player.press("Поход")
    assert player.screen == "HeroSelectView"
    player.press("В поход")
    assert player.screen == "BattleView"
    return player


def wait(player) -> None:
    """Ждёт, пока экран снова ответит игроку."""
    view = player.engine.view
    for _ in range(3000):
        player.frames()
        if not view.stage.busy and (view.battle.finished or view.battle.active_side == 0):
            player.frames(2)
            return
    raise AssertionError("бой завис")


def finish(player, hero_wins=True) -> None:
    view = player.engine.view
    wait(player)
    pair = (view.hero, view.enemy) if hero_wins else (view.enemy, view.hero)
    view.hero.statuses.clear()
    view.battle.intervene(KILL, *pair)
    view._refresh()
    wait(player)


def test_hero_is_chosen_by_click(player):
    player.press("Поход")
    view = player.engine.view
    assert view.hero == "warrior"
    for hero, tile in view.tiles.items():
        player.click(tile.rect.center)
        assert view.hero == hero and tile.chosen
    player.press("Карты героя")
    assert player.screen == "CardsView" and player.engine.view.total == 12
    player.press("Назад")
    player.press("В поход")
    assert player.engine.view.hero.stats.id == view.hero


def test_battle_by_hand(traveller):
    view = traveller.engine.view
    wait(traveller)
    assert len(view.hero.hand) == 5 and view.intents
    card = next(widget for widget in view.ui.widgets if isinstance(widget, HandCard) and not view.battle.why_not(view.hero, widget.copy))
    traveller.click((card.rect.x + 20, 1060))
    assert card.copy not in view.hero.hand
    wait(traveller)
    planned = [intent.card.id for intent in view.intents]
    traveller.press("Закончить ход")
    wait(traveller)
    assert view.battle.round == 2
    assert [intent.card.id for intent in view.last_turn] == planned
    view.hero.stamina = 0
    view.play(view.hero.hand[0]) if view.battle.cost_of(view.hero, view.hero.hand[0]) else None
    traveller.frames(2)


def test_piles_are_shown(traveller):
    wait(traveller)
    traveller.press("Колода 7")
    assert traveller.screen == "CardsView" and traveller.engine.view.total == 7
    traveller.press("Назад")
    traveller.press("Сброс 0")
    assert traveller.engine.view.total == 0


def test_victory_reward_and_next_battle(traveller):
    run = traveller.engine.view.trip.run
    finish(traveller)
    assert run.step == "reward"
    traveller.press("Дальше")
    assert traveller.screen == "RewardView"
    traveller.press("Колода: 12")
    assert traveller.screen == "CardsView"
    traveller.press("Назад")
    offer = traveller.engine.view.ui.widgets[1]
    traveller.click(offer.rect.center)
    assert traveller.screen == "BattleView" and len(run.deck) == 13 and run.level == 1


def test_rest_instead_of_a_card(traveller):
    run = traveller.engine.view.trip.run
    traveller.engine.view.hero.hp = 40
    finish(traveller)
    traveller.press("Дальше")
    traveller.press("Привал: +27 здоровья")
    assert run.hp == 67 and len(run.deck) == 12


def test_defeat_forgets_the_run(traveller, storage):
    assert (storage.root / f"{SAVE_NAME}.json").exists()
    finish(traveller, hero_wins=False)
    assert not list(storage.root.glob(f"{SAVE_NAME}*"))
    traveller.press("Дальше")
    assert traveller.screen == "RunEndView" and not traveller.engine.view.won
    traveller.press("Новый поход")
    assert traveller.screen == "BattleView"


def test_last_victory(traveller):
    run = traveller.engine.view.trip.run
    run.level = 8
    traveller.engine.view.trip.show()
    traveller.frames()
    finish(traveller)
    traveller.press("Дальше")
    assert traveller.screen == "RunEndView" and traveller.engine.view.won
    traveller.press("В меню")
    assert traveller.screen == "MainMenuView" and len(traveller.engine._views) == 1


def test_run_is_continued_from_the_menu(traveller):
    run = traveller.engine.view.trip.run
    finish(traveller)
    traveller.press("Дальше")
    traveller.engine.view.on_back()
    traveller.press("В меню")
    assert traveller.screen == "MainMenuView"
    traveller.press("Поход")
    traveller.press("Продолжить")
    assert traveller.screen == "RewardView" and traveller.engine.view.trip.run == run
    traveller.engine.view.on_back()
    traveller.press("В меню")
    assert len(traveller.engine._views) == 1
    traveller.press("Поход")
    traveller.press("Новый поход")
    assert traveller.screen == "HeroSelectView"


def test_pause_keeps_the_battle(traveller):
    view = traveller.engine.view
    wait(traveller)
    traveller.press("Пауза")
    traveller.press("Остаться в бою")
    assert traveller.engine.view is view
    traveller.press("Пауза")
    traveller.press("В меню")
    assert traveller.screen == "MainMenuView"
