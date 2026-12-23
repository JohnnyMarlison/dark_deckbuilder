"""Поход: дорога, награды, сохранение. ИИ врагов и предсказание их хода."""

import copy
import json
from itertools import pairwise

import pytest

from core.combat.battle import Battle
from core.entities.ai_patterns import Pattern, check_pattern, foresee, next_card, pattern_from
from core.entities.creature import CardCopy, Creature
from core.modes.arcade_run import LOST, REWARD, ROAD, WON, ArcadeRun, check_campaign, reward_pool, starting_deck

HEROES = ("warrior", "elementalist", "paladin", "assassin")


@pytest.fixture
def run(data):
    return ArcadeRun.start(data, "warrior", 7)


def win(run, data) -> Battle:
    battle = run.battle(data)
    battle.intervene([{"type": "deal_damage", "target": {"selector": "target"}, "amount": 9999}], battle.sides[0][0], battle.sides[1][0])
    assert battle.winner == 0
    run.finish(data, battle)
    return battle


@pytest.mark.parametrize("hero", HEROES)
def test_every_hero_starts_with_twelve_cards(data, hero):
    assert len(starting_deck(data, hero)) == 12
    assert data.campaign["heroes"] == list(HEROES)


def test_road_follows_the_campaign(data):
    for seed in range(30):
        road = ArcadeRun.start(data, "warrior", seed).road
        assert len(road) == 9 and [level.boss for level in road] == [False, False, True] * 3
        assert road[-1].enemy == "supreme_lich"
        for level in road:
            assert data.locations[level.location].tier == data.campaign["chapters"][level.chapter - 1]["tier"]
        for chapter in (1, 2, 3):
            assert len({level.location for level in road if level.chapter == chapter}) == 3
        assert all(one.enemy != two.enemy for one, two in pairwise(road))


def test_whole_campaign(data, run):
    gold = run.gold
    for number in range(9):
        assert run.step == ROAD and run.level == number
        battle = win(run, data)
        assert battle.location.id == run.current.location
        if number < 8:
            assert run.step == REWARD and len(set(run.offer)) == 3
            assert run.offer[0] in data.loot[run.current.enemy].cards  # трофей врага
            run.take(run.offer[1])
    assert run.step == WON and run.over
    assert len(run.deck) == 12 + 8 and run.gold > gold


def test_wounds_stay_and_rest_heals(data, run):
    battle = run.battle(data)
    battle.sides[0][0].hp = 20
    battle.intervene([{"type": "deal_damage", "target": {"selector": "target"}, "amount": 9999}], *battle.creatures)
    run.finish(data, battle)
    assert run.hp == 20
    assert run.rest_amount(data) == 27  # 30% от 90
    run.rest(data)
    assert run.hp == 47 and run.battle(data).sides[0][0].hp == 47


def test_boss_heals_and_card_must_be_offered(data, run):
    win(run, data)
    with pytest.raises(ValueError):
        run.take("warrior_helm")
    run.take(run.offer[0])
    win(run, data)
    run.take(run.offer[0])
    run.hp = 10
    win(run, data)
    assert run.healed == 31 and run.hp == 41


def test_defeat_ends_the_run(data, run):
    battle = run.battle(data)
    hero, enemy = battle.creatures
    hero.statuses.clear()
    battle.intervene([{"type": "deal_damage", "target": {"selector": "target"}, "amount": 9999}], enemy, hero)
    run.finish(data, battle)
    assert run.step == LOST and run.over and run.hp == 0


def test_later_enemies_are_tougher(data, run):
    run.level = 8
    assert run.battle(data).sides[1][0].stats.max_hp == data.creatures["supreme_lich"].max_hp * 120 // 100


def test_assassin_earns_more_for_people_and_goblins(data):
    run = ArcadeRun.start(data, "assassin", 1)
    level = run.road[2]
    assert level.enemy == "goblin_king" and run._bounty(data, level, 100) == 115
    assert run._bounty(data, run.road[8], 100) == 100


def test_same_seed_gives_the_same_battle(data, run):
    hands = [[copy.card.id for copy in run.battle(data).sides[0][0].hand] for _ in range(2)]
    assert hands[0] == hands[1]
    other = ArcadeRun.start(data, "warrior", 8)
    assert [level.enemy for level in other.road] != [level.enemy for level in run.road] or other.road != run.road


def test_run_survives_saving(data, run):
    win(run, data)
    saved = json.loads(json.dumps(run.to_dict()))
    assert ArcadeRun.from_dict(saved, data) == run


@pytest.mark.parametrize(
    ("field", "value"),
    [("hero", "nobody"), ("deck", ["no_such_card"]), ("deck", []), ("hp", 0), ("level", 9), ("step", "won"), ("extra", 1), ("road", [{}])],
)
def test_broken_saves_are_refused(data, run, field, value):
    assert ArcadeRun.from_dict({**run.to_dict(), field: value}, data) is None


def test_reward_pool_has_no_foreign_cards(data):
    pool = reward_pool(data, "warrior")
    assert len(pool) == 14 and all("neutrals" in data.cards[card].pools for card in pool)


def test_campaign_mistakes_are_named(data):
    heroes, foes = set(HEROES), set(data.loot)
    assert check_campaign(data.campaign, heroes, foes, {1, 2, 3}) == []
    broken = copy.deepcopy(data.campaign)
    broken["heroes"] = ["nobody"]
    broken["chapters"][0]["tier"] = 9
    broken["chapters"][1]["levels"][0] = ["crystal_dragon"]
    broken["chapters"][2]["levels"] = []
    assert len(check_campaign(broken, heroes, foes, {1, 2, 3})) == 4
    assert check_campaign({}, heroes, foes, {1}) == ["chapters: нужен список глав"]


# --- ИИ ---


def duel(data, enemy_id, hero="warrior", seed=0, location=None) -> Battle:
    fighter, enemy = Creature(data.creatures[hero]), Creature(data.creatures[enemy_id])
    fighter.draw_pile = [CardCopy(card) for card in starting_deck(data, hero)]
    enemy.draw_pile = data.deck_of(enemy_id)
    return Battle(data, [fighter], [enemy], data.locations[location] if location else None, seed)


def enemy_turn(battle) -> list[str]:
    enemy, played = battle.sides[1][0], []
    while not battle.finished and battle.active_side == 1:
        chosen = next_card(battle, enemy)
        if chosen:
            played.append(chosen.card.id)
            battle.play(enemy, chosen)
        else:
            battle.end_turn()
    return played


@pytest.mark.parametrize("freeze", [False, True])
def test_foresight_comes_true_and_changes_nothing(data, freeze):
    """Намерения совпадают с тем, что враг сделает, даже под Заморозкой, а сам бой от подглядывания не меняется."""
    for enemy_id in sorted(data.loot):
        battle = duel(data, enemy_id, seed=enemy_id)
        for _ in range(6):
            if freeze:
                battle.apply_status(battle.sides[1][0], "freeze", 1)
            before = [creature.snapshot() for creature in battle.creatures]
            intents = foresee(battle)
            assert [creature.snapshot() for creature in battle.creatures] == before
            battle.end_turn()
            if battle.finished:
                break
            battle.events.drain()
            assert enemy_turn(battle) == [intent.card.id for intent in intents]
            hits = [event.amount for event in battle.events.drain() if event.kind == "on_damage_taken" and event.is_attack]
            assert sum(hits) == sum(intent.damage for intent in intents)
            if battle.finished:
                break


def test_rotation_walks_the_loop(data):
    battle = duel(data, "dark_knight")
    battle.data = copy.copy(data)
    enemy = battle.sides[1][0]
    enemy.hand = [CardCopy(card) for card in data.cards.values() if "dark_knight" in card.pools]
    battle.end_turn()
    enemy.stamina = 10
    order = [next_card(battle, enemy).card.id]
    battle.play(enemy, next_card(battle, enemy))
    order.append(next_card(battle, enemy).card.id)
    assert order == ["knight_will", "knight_flame"]


def test_reactive_rule_goes_first(data):
    battle = duel(data, "bone_guard")
    hero, enemy = battle.creatures
    enemy.hand = [CardCopy(card) for card in data.cards.values() if "bone_guard" in card.pools]
    battle.end_turn()
    enemy.last_played = data.cards["guard_cleave"]  # по списку следующий — «Казнящий замах»
    hero.block = 0
    assert next_card(battle, enemy).card.id == "guard_execute"
    hero.block = 12
    assert next_card(battle, enemy).card.id == "guard_cleave"


def test_pattern_mistakes_are_named(data):
    names = data.library
    assert check_pattern({"ai": {"type": "chaotic"}}, set(), names) == []
    assert check_pattern([], set(), names)
    wrong = {"ai": {"type": "clever", "loop": ["a"], "phases": {"x": []}}}
    assert len(check_pattern(wrong, {"a"}, names)) == 2
    assert check_pattern({"ai": {"type": "rotation"}}, set(), names) == ["ai.loop: нужен список карт"]
    assert "нет такой карты" in check_pattern({"copies": {"b": 1}}, {"a"}, names)[0]
    assert pattern_from({}) == Pattern()


@pytest.mark.parametrize("hero", HEROES)
def test_random_players_always_reach_an_end(data, hero):
    """Любой поход чем-то кончается, и ни одна карта не ломает бой."""
    import random

    rng = random.Random(hero)
    for seed in range(4):
        run = ArcadeRun.start(data, hero, seed)
        while not run.over:
            battle = run.battle(data)
            fighter = battle.sides[0][0]
            while not battle.finished:
                assert battle.round < 200
                playable = [held for held in fighter.hand if not battle.why_not(fighter, held)]
                if playable:
                    battle.play(fighter, rng.choice(playable))
                else:
                    battle.end_turn()
                    enemy_turn(battle)
                battle.events.drain()
            run.finish(data, battle)
            if run.step == REWARD:
                run.take(rng.choice(run.offer)) if rng.random() < 0.7 else run.rest(data)
