"""Фоны локаций, показ боя и полигон."""

import inspect
import random
import shutil
from dataclasses import replace

import pygame
import pytest

from core.combat.battle import Battle
from core.data_loader.game_data import GameData
from core.entities.ai_patterns import next_card
from core.entities.creature import CardCopy, Creature
from core.locale import _current
from dev_tools.battle_sandbox.journal import line_of
from dev_tools.battle_sandbox.view import HandCard, SandboxView, missing_in
from tests.conftest import DATA
from visuals.battle.stage import BattleStage
from visuals.locations.props import PROPS
from visuals.locations.scenery import Scenery

LOCATIONS = sorted(path.name for path in (DATA / "locations").iterdir())
STEP = 1 / 30


@pytest.fixture
def screen(player):
    return player.engine.display.surface


def test_scenery_uses_only_known_props(data):
    for location in data.locations.values():
        for layer in location.visual["layers"]:
            options = {key: value for key, value in layer.items() if key not in ("kind", "color")}
            inspect.signature(PROPS[layer["kind"]]).bind(None, None, None, **options)
        assert {item["kind"] for item in location.visual["ambient"]} <= {"fog", "motes"}


@pytest.mark.parametrize("location", LOCATIONS)
def test_scenery_draws_the_same_picture_every_time(data, screen, location):
    pictures = []
    for _ in range(2):
        scenery = Scenery(data.locations[location])
        scenery.update(STEP)
        scenery.draw(screen)
        scenery.draw_front(screen)
        pictures.append(pygame.image.tobytes(screen, "RGB"))
    assert pictures[0] == pictures[1]
    assert len(set(pictures[0][::997])) > 40


def duel(data, location, enemy_id, seed):
    hero, enemy = Creature(data.creatures["warrior"]), Creature(data.creatures[enemy_id])
    hero.draw_pile = [CardCopy(card) for card in data.cards.values()]
    enemy.draw_pile = data.deck_of(enemy_id)
    return Battle(data, [hero], [enemy], data.locations[location], seed)


def show_all(stage, screen):
    for _ in range(3000):
        if not stage.busy:
            return
        stage.update(STEP)
    raise AssertionError("показ событий завис")


@pytest.mark.parametrize("animated", [True, False])
@pytest.mark.parametrize("location", LOCATIONS)
def test_stage_ends_up_with_the_real_state(data, screen, location, animated):
    """Весь бой до конца: показанное здоровье, Защита и статусы совпадают с расчётом."""
    rng = random.Random(location)
    battle = duel(data, location, rng.choice(sorted(data.loot)), rng.randrange(1000))
    stage = BattleStage(battle, data, animated)
    seen = []
    stage.on_event = lambda event: seen.append(line_of(event, data))
    for turn in range(400):
        show_all(stage, screen)
        for creature in battle.creatures:
            shown = stage.shown[creature]
            assert (shown.hp, shown.max_hp, shown.block) == (creature.hp, creature.max_hp, creature.block)
            assert shown.statuses == {key: status.stacks for key, status in creature.statuses.items()}
        if turn % 10 == 0:
            stage.draw(screen)
        if battle.finished:
            break
        actor, target = battle.sides[battle.active_side][0], battle.sides[1 - battle.active_side][0]
        copy = next_card(battle, actor)
        if copy:
            battle.play(actor, copy, target)
        else:
            battle.end_turn()
    assert battle.finished
    dead = next(creature for creature in battle.creatures if creature.dead)
    assert stage.puppets[dead].ragdoll
    if not animated:
        assert stage.puppets[dead].ragdoll.asleep
    assert any("погибает" in line for line in seen)


def test_attack_waits_for_the_blow(data, screen):
    """Здоровье убывает не при розыгрыше карты, а когда меч дошёл до цели."""
    battle = duel(data, "ruined_courtyard", "goblin", 1)
    stage = BattleStage(battle, data)
    show_all(stage, screen)
    hero, enemy = battle.creatures
    copy = CardCopy(data.cards["warrior_valor"])
    hero.hand.append(copy)
    battle.play(hero, copy, enemy)
    stage.update(STEP)
    before = stage.shown[enemy].hp
    assert before > enemy.hp
    frames = 0
    while stage.shown[enemy].hp == before:
        stage.update(STEP)
        frames += 1
    assert 5 < frames < 25


def test_every_creature_faces_its_opponent(data, screen):
    stage = BattleStage(duel(data, "bandit_camp", "goblin", 1), data)
    hero, enemy = stage.battle.creatures
    assert stage.puppets[hero].spot(stage.spots[hero], "weapon")[0] > stage.spots[hero][0]
    assert stage.puppets[enemy].spot(stage.spots[enemy], "weapon")[0] < stage.spots[enemy][0]


# --- полигон ---


@pytest.fixture
def sandbox(player, tmp_path):
    root = shutil.copytree(DATA, tmp_path / "data")
    view = SandboxView(player.engine, GameData(root))
    player.engine.push_view(view)
    return view


def wait(player, view):
    for _ in range(2000):
        if not view.stage.busy and (view.battle.finished or view.battle.active_side == 0):
            return
        player.frames()
    raise AssertionError("бой завис")


def test_sandbox_card_is_played_by_click(player, sandbox):
    wait(player, sandbox)
    sword = CardCopy(sandbox.data.cards["warrior_sword"])
    sandbox.hero.hand.append(sword)
    sandbox._deal()
    widget = next(widget for widget in sandbox.ui.widgets if isinstance(widget, HandCard) and widget.copy is sword)
    before = sandbox.enemy.hp
    player.click((widget.rect.x + 20, 1060))
    assert sandbox.enemy.hp < before
    assert sword not in sandbox.hero.hand
    wait(player, sandbox)


def test_sandbox_enemy_answers_and_returns_the_turn(player, sandbox):
    wait(player, sandbox)
    player.press("Закончить ход")
    assert sandbox.battle.active_side == 1
    wait(player, sandbox)
    assert sandbox.battle.round == 2
    assert any("ход: Гоблин" in line for line in sandbox._journal)


def test_sandbox_buttons(player, sandbox):
    wait(player, sandbox)
    player.press("Врагу")
    assert "poison" in sandbox.enemy.statuses
    wait(player, sandbox)
    player.press("Герою")
    assert "poison" in sandbox.hero.statuses
    cards = len(sandbox.hero.hand)
    wait(player, sandbox)
    player.press("В руку")
    assert len(sandbox.hero.hand) == cards + 1
    old = sandbox.battle
    player.press("Новый бой")
    assert sandbox.battle is not old


def test_sandbox_switches_location_and_enemy(player, sandbox):
    sandbox._set_location("ice_crown")
    sandbox._set_enemy("skeleton_warrior")
    player.frames(3)
    assert sandbox.battle.location.id == "ice_crown"
    assert sandbox.enemy.stats.id == "skeleton_warrior"


def test_sandbox_explains_every_refusal(player, sandbox):
    wait(player, sandbox)
    battle, hero = sandbox.battle, sandbox.hero
    sword = CardCopy(sandbox.data.cards["warrior_sword"])
    hero.hand.append(sword)
    seen = set()

    def refused():
        cards = len(hero.hand)
        sandbox._message = ""
        sandbox.play(sword)
        assert sandbox._message and len(hero.hand) == cards
        seen.add(battle.why_not(hero, sword))

    hero.stamina = 0
    refused()
    hero.stamina = 10
    unlimited, sword.card = sword.card, replace(sword.card, per_turn=1)
    hero.copies_played[sword.card.id] = 1
    refused()
    sword.card = unlimited
    ban = next(key for key, rules in sandbox.data.statuses.items() if rules.forbids)
    sword.card = replace(unlimited, type=sandbox.data.statuses[ban].forbids)
    sandbox.status_pick.value = ban
    sandbox._add_status(hero)
    wait(player, sandbox)
    if sword not in hero.hand:
        hero.hand.append(sword)
    refused()
    battle.end_turn()
    while sandbox.stage.busy:
        sandbox.stage.update(STEP)
    refused()
    assert {f"battle.why.{reason}" for reason in seen} <= set(_current().texts)
    assert seen == {"stamina", "limit", "forbidden", "turn"}


def test_frozen_card_looks_frozen_and_stays(player, sandbox):
    wait(player, sandbox)
    sandbox.status_pick.value = "freeze"
    player.press("Герою")
    wait(player, sandbox)
    player.press("Закончить ход")
    wait(player, sandbox)
    (locked,) = [copy for copy in sandbox.hero.hand if copy.frozen]
    widget = next(widget for widget in sandbox.ui.widgets if isinstance(widget, HandCard) and widget.copy is locked)
    player.move((20, 700))
    player.frames(20)
    spot = (widget.rect.x + 8, widget.rect.y + 40)
    assert player.engine.display.surface.get_at(spot).b > 120  # лёд светлее самой карты
    player.click((widget.rect.x + 20, 1060))
    assert locked in sandbox.hero.hand and sandbox._message == "Карта заморожена до конца хода"
    assert any("заморожена" in line for line in sandbox._journal)


def test_sandbox_shows_what_a_status_does(player, sandbox):
    wait(player, sandbox)
    sandbox._add_status(sandbox.enemy)
    wait(player, sandbox)
    area = next(area for area, status in sandbox.stage.chips if status == "poison")
    below = pygame.Rect(area.centerx - 60, area.bottom + 12, 120, 60)
    player.move((20, 700))
    before = pygame.image.tobytes(player.engine.display.surface.subsurface(below), "RGB")
    player.move(area.center)
    assert pygame.image.tobytes(player.engine.display.surface.subsurface(below), "RGB") != before


def test_sandbox_instant_status_has_no_chip(player, sandbox):
    wait(player, sandbox)
    sandbox.status_pick.value = "bulwark"
    before = sandbox.hero.block
    player.press("Герою")
    wait(player, sandbox)
    assert sandbox.hero.block == before * 2 > 0
    assert "bulwark" not in [status for _, status in sandbox.stage.chips]
    assert list(sandbox._journal)[-2:] == ["Воин: Оплот", f"› Воин: +{before} Защиты (Оплот)"]


def test_sandbox_hero_can_lose(player, sandbox):
    """Поражение от статуса. Анимации выключены: показ не должен растягиваться."""
    player.engine.settings.animations = False
    wait(player, sandbox)
    sandbox.hero.hp = 1
    del sandbox.hero.statuses["undying"]
    player.press("Герою")
    wait(player, sandbox)
    assert sandbox.battle.winner == 1 and sandbox.hero.dead
    assert not sandbox.end_button.enabled
    player.frames(3)
    player.press("Новый бой")
    assert not sandbox.battle.finished and sandbox.hero.hp == sandbox.hero.max_hp


def test_sandbox_survives_broken_data(player, sandbox):
    """Файл испортили между боями: прежний бой остаётся, причина видна."""
    old = sandbox.battle
    path = sandbox.data.root / "enemies" / "mobs" / "goblin" / "goblin_main.json"
    path.write_text("{", encoding="utf-8")
    player.press("Новый бой")
    assert sandbox.modal and sandbox.battle is old
    player.press("Понятно")
    player.frames(5)


def test_missing_data_is_named(tmp_path):
    missing = missing_in(GameData(tmp_path))
    assert missing == ["герой с картами", "враг с картами", "локация"]
