"""Правила боя. Ожидаемые числа посчитаны вручную по tasks/new_concept.md."""

import pytest
from battlefield import SELF, Field, card, fighter, hit, status

from core.combat.battle import MAX_TRIGGER_DEPTH
from core.combat.events import MISSED, REACTION, UNSUPPORTED
from core.entities.creature import CardCopy

# --- урон и Защита ---


def test_block_absorbs_and_pierce_ignores(data):
    field = Field(data, enemy=fighter(block=6))
    field.use(field.hero, hit(10))
    assert (field.enemy.hp, field.enemy.block) == (96, 0)
    assert field.kinds().count("on_block_broken") == 1
    field.enemy.block = 6
    field.use(field.hero, hit(10, pierce=True))
    assert (field.enemy.hp, field.enemy.block) == (86, 6)


def test_damage_formula_order(data):
    """Прибавка, сумма множителей, Уязвимость, округление вниз: (10 + 7) × (1 + 2 × 0,25) × 1,25 = 31,875."""
    field = Field(data, hero=fighter(block=7))
    field.apply_status(field.hero, "rage", 2)
    field.apply_status(field.enemy, "vulnerable", 1)
    field.use(field.hero, hit(10, bonus={"stat": "self.block", "mult": 1.0}))
    assert field.enemy.hp == 100 - 31


def test_rage_needs_target_without_block_and_ends_with_turn(data):
    field = Field(data, enemy=fighter(block=10))
    field.apply_status(field.hero, "rage", 5)
    assert field.hero.stacks("rage") == 3
    field.use(field.hero, hit(10))
    assert (field.enemy.hp, field.enemy.block) == (100, 0)
    field.end_turn()
    assert field.hero.stacks("rage") == 0


def test_block_stays_between_turns_and_stamina_returns(data):
    field = Field(data, hero=fighter(stamina=4, block=3))
    field.use(field.hero, {"type": "gain_block", "amount": 5}, cost=3)
    assert (field.hero.stamina, field.hero.block) == (1, 8)
    assert field.why_not(field.hero, CardCopy(card(cost=2))) == "stamina"
    field.end_turn()
    assert field.why_not(field.hero, CardCopy(card())) == "turn"
    field.end_turn()
    assert (field.hero.stamina, field.hero.block, field.round) == (4, 8, 2)


def test_killing_ends_battle(data):
    field = Field(data, enemy=fighter(hp=9))
    field.use(field.hero, hit(10))
    assert field.enemy.dead and field.finished and field.winner == 0
    assert field.kinds()[-1] == "on_combat_end" and "on_death" in field.kinds()
    field.end_turn()
    assert field.active_side == 0  # после конца боя ходов больше нет


# --- карты ---


def test_hand_refills_from_reshuffled_discard(data):
    field = Field(data, hero=fighter(cards=6))
    assert len(field.hero.hand) == 5
    for copy in list(field.hero.hand):
        assert field.play(field.hero, copy)
    assert not field.play(field.hero, field.hero.discard_pile[0])  # карта уже не в руке
    field.end_turn()
    field.end_turn()
    assert len(field.hero.hand) == 5 and len(field.hero.draw_pile) == 1 and not field.hero.discard_pile
    assert "on_shuffle" in field.kinds()


def test_card_limits_and_exhaust(data):
    field = Field(data)
    field.use(field.hero, per_turn=1, exhaust=True)
    assert len(field.hero.exhausted) == 1 and not field.hero.discard_pile
    assert field.why_not(field.hero, CardCopy(card(per_turn=1))) == "limit"
    field.end_turn()
    field.end_turn()
    assert field.why_not(field.hero, CardCopy(card(per_turn=1))) == ""


def test_discounts(data):
    field = Field(data)
    copy = CardCopy(card(cost=3))
    field.use(field.hero, {"type": "reduce_cost", "amount": 1, "scope": "next_card", "until": "end_of_turn"})
    assert field.cost_of(field.hero, copy) == 2
    field.use(field.hero)
    assert field.cost_of(field.hero, copy) == 3  # скидка ушла на сыгранную карту
    field.hero.hand.append(copy)
    field.use(field.hero, {"type": "reduce_cost", "amount": 5, "scope": "all_in_hand", "until": "end_of_turn"})
    assert field.cost_of(field.hero, copy) == 0
    field.end_turn()
    assert field.cost_of(field.hero, copy) == 3


def test_adaptive_card_and_counters(data):
    """Действие по условию и «каждая 4-я карта за ход» из примеров спецификации."""
    reflexes = {
        "trigger": "on_card_played_by_owner",
        "condition": {"cards_played_this_turn": "multiple_of 4"},
        "actions": [{"type": "gain_block", "amount": 4}, status("dodge", 1, SELF)],
    }
    field = Field(data, hero=fighter(abilities=(reflexes,)))
    for played in range(1, 9):
        field.use(field.hero)
        assert field.hero.block == played // 4 * 4 and field.hero.stacks("dodge") == played // 4


def test_later_actions_are_reported_not_hidden(data):
    field = Field(data)
    field.use(field.hero, {"type": "summon", "summon_id": "wolf"}, hit(5))
    assert [event.status for event in field.events if event.kind == UNSUPPORTED] == ["summon"]
    assert field.enemy.hp == 95  # остальные действия карты сработали


# --- статусы ---


def test_bleed_hurts_on_apply_and_at_turn_end(data):
    field = Field(data, enemy=fighter(block=50))
    field.use(field.hero, status("bleed", 3))
    assert field.enemy.hp == 97 and field.enemy.block == 50  # урон статусов не задерживает Защита
    field.end_turn()
    assert field.enemy.stacks("bleed") == 3
    field.end_turn()
    assert field.enemy.hp == 94 and field.enemy.stacks("bleed") == 2
    field.apply_status(field.enemy, "bleed", 99)
    assert field.enemy.stacks("bleed") == 10


def frozen(creature) -> list:
    return [copy for copy in creature.hand if copy.frozen]


def test_freeze_locks_one_card_a_turn(data):
    """Урон при наложении, одна замороженная карта за ход, каждый ход минус стак."""
    field = Field(data, enemy=fighter(block=50, cards=12))
    field.use(field.hero, status("freeze", 2))
    assert field.enemy.hp == 98 and field.enemy.block == 50 and not frozen(field.enemy)
    for left in (1, 0):
        field.end_turn()
        (locked,) = frozen(field.enemy)  # карта одна, сколько бы ни было стаков
        assert field.why_not(field.enemy, locked) == "frozen" and not field.play(field.enemy, locked)
        assert all(field.play(field.enemy, copy) for copy in list(field.enemy.hand) if copy is not locked)
        field.end_turn()
        assert field.enemy.stacks("freeze") == left
        assert locked in field.enemy.hand and not locked.frozen
    field.end_turn()
    assert not frozen(field.enemy)


def test_freeze_is_capped_and_thaws_when_cleansed(data):
    field = Field(data, hero=fighter(cards=12))
    field.end_turn()
    field.use(field.enemy, status("freeze", 99))
    assert field.hero.stacks("freeze") == 5 and field.hero.hp == 95
    field.end_turn()
    assert len(frozen(field.hero)) == 1
    cleanse = {"type": "remove_status", "target": SELF, "status": "freeze"}
    field.use(field.hero, {**cleanse, "stacks": 1})
    assert len(frozen(field.hero)) == 1  # статус ещё держится
    field.use(field.hero, cleanse)
    assert not frozen(field.hero)


def test_burning_burns_cards(data):
    field = Field(data, enemy=fighter(cards=5))
    field.end_turn()
    field.apply_status(field.enemy, "burning", 2)
    field._resolve()
    assert field.enemy.hp == 96 and len(field.enemy.hand) == 5
    field.end_turn()
    assert field.enemy.hp == 96 and len(field.enemy.hand) == 4 and len(field.enemy.exhausted) == 1


def test_poison_takes_cards_until_hand_is_empty(data):
    field = Field(data, hero=fighter(cards=2))
    field.apply_status(field.hero, "poison", 2)
    field._resolve()
    assert field.hero.hp == 98 and len(field.hero.hand) == 1 and field.hero.stacks("poison") == 2
    field.end_turn()
    assert field.hero.hp == 96 and not field.hero.hand and field.hero.stacks("poison") == 0


def test_weak_halves_stamina_for_its_turns(data):
    field = Field(data, hero=fighter(stamina=5))
    field.end_turn()
    field.use(field.enemy, status("weak", 2))
    expected = [(2, 2), (2, 1), (5, 0)]
    for stamina, stacks in expected:
        field.end_turn()
        assert (field.hero.stamina, field.hero.stacks("weak")) == (stamina, stacks)
        field.end_turn()
    tired = Field(data, hero=fighter(stamina=1))
    tired.end_turn()
    tired.use(tired.enemy, status("weak"))
    tired.end_turn()
    assert tired.hero.stamina == 1


def test_vulnerable_lasts_through_owners_turn(data):
    field = Field(data)
    field.use(field.hero, status("vulnerable", 1))
    field.use(field.hero, hit(10))
    assert field.enemy.hp == 88  # 12,5 вниз
    field.end_turn()
    field.end_turn()
    assert field.enemy.stacks("vulnerable") == 0


def test_dodge_cancels_whole_card_once_per_turn(data):
    field = Field(data)
    field.apply_status(field.enemy, "dodge", 2)
    field.use(field.hero, hit(5, times=3), hit(5))
    assert field.enemy.hp == 100 and field.enemy.stacks("dodge") == 1 and field.kinds().count(MISSED) == 1
    field.use(field.hero, hit(5))
    assert field.enemy.hp == 95 and field.enemy.stacks("dodge") == 1


def test_thorns_answer_even_blocked_hits_until_next_turn(data):
    field = Field(data, hero=fighter(block=30))
    field.use(field.hero, status("thorns", 2, SELF))
    field.end_turn()
    field.use(field.enemy, hit(10, times=2))
    assert field.enemy.hp == 94 and field.hero.hp == 100  # 30% от 10, дважды
    field.end_turn()
    assert field.hero.stacks("thorns") == 0


def test_corruption_turns_half_of_healing_into_damage(data):
    field = Field(data)
    field.hero.hp = 50
    field.apply_status(field.hero, "corruption", 1)
    field.use(field.hero, {"type": "heal", "amount": 10})
    heal = next(event for event in field.events if event.kind == "on_heal")
    assert heal.amount == 5 and heal.after.hp == 55
    assert field.hero.hp == 50


def test_fragile_shackles_and_chill(data):
    field = Field(data)
    for name in ("fragile", "shackles", "chill"):
        field.apply_status(field.hero, name, 1)
    guard = CardCopy(card({"type": "gain_block", "amount": 5}, type="defense"))
    assert field.why_not(field.hero, guard) == "forbidden"
    assert field.cost_of(field.hero, CardCopy(card(cost=2))) == 3
    field.use(field.hero, {"type": "gain_block", "amount": 5})
    assert field.hero.block == 2 and field.hero.stamina == 9 and field.hero.stacks("chill") == 0


def test_cleanse_removes_only_negative(data):
    field = Field(data)
    for name in ("weak", "fragile", "rage"):
        field.apply_status(field.hero, name, 1)
    field.use(field.hero, {"type": "remove_status", "status": "any_negative"})
    assert len(field.hero.statuses) == 2 and field.hero.stacks("rage") == 1
    field.use(field.hero, {"type": "remove_status", "status": "all_negative"})
    assert list(field.hero.statuses) == ["rage"]


def test_transfer_moves_stacks_to_enemy(data):
    field = Field(data)
    field.apply_status(field.hero, "weak", 3)
    field.use(field.hero, {"type": "transfer_status", "status": "weak"})
    assert field.hero.stacks("weak") == 0 and field.enemy.stacks("weak") == 3


def test_status_with_own_duration(data):
    field = Field(data)
    field.use(field.hero, {"type": "apply_status", "status": "dodge", "stacks": 2, "duration": 1})
    field.end_turn()
    assert field.enemy.stacks("dodge") == 2
    field.end_turn()
    assert field.enemy.stacks("dodge") == 0


def test_zeal_gives_half_of_max_stamina_at_once(data):
    field = Field(data, hero=fighter(stamina=5))
    field.use(field.hero, status("zeal", target=SELF), cost=4)
    assert field.hero.stamina == 1 + 2  # половина от 5 вниз
    assert not field.hero.statuses  # мгновенный статус не остаётся
    field.use(field.hero, status("zeal", target=SELF), status("zeal", target=SELF))
    assert field.hero.stamina == 7  # каждое наложение срабатывает


def test_warrior_plate_and_stance(data):
    """Карты воина из data/: латы дают 1 + половину от 4, стойка удваивает Защиту вместе со своими 4."""
    field = Field(data, hero=fighter(stamina=4, block=10))
    for name in ("warrior_plate", "warrior_stance"):
        field.hero.hand.append(copy := CardCopy(data.cards[name]))
        assert field.play(field.hero, copy)
    assert field.hero.stamina == 4 + 3 - 3 and field.hero.block == (10 + 4) * 2


def test_bulwark_doubles_current_block(data):
    field = Field(data, hero=fighter(block=7))
    field.use(field.hero, status("bulwark", target=SELF))
    assert field.hero.block == 14 and not field.hero.statuses
    field.apply_status(field.hero, "fragile", 1)
    field.use(field.hero, status("bulwark", target=SELF))
    assert field.hero.block == 21  # Хрупкость режет прибавку вдвое
    empty = Field(data)
    empty.use(empty.hero, status("bulwark", target=SELF))
    assert empty.hero.block == 0


@pytest.mark.parametrize(("stacks", "damage"), [(1, 15), (2, 20), (3, 30), (9, 30)])
def test_deep_wound_boosts_one_attack(data, stacks, damage):
    field = Field(data)
    field.use(field.hero, status("deep_wound", stacks))
    field.use(field.hero, hit(10))
    assert field.enemy.hp == 100 - damage and not field.enemy.statuses
    field.use(field.hero, hit(10))
    assert field.enemy.hp == 100 - damage - 10
    assert not any(event.critical for event in field.events)


def test_deep_wound_covers_every_hit_of_the_card(data):
    field = Field(data)
    field.use(field.hero, status("deep_wound"))
    field.use(field.hero, hit(10, times=2), hit(4))
    assert field.enemy.hp == 100 - 15 - 15 - 6


def test_deep_wound_survives_dodge_and_status_damage(data):
    field = Field(data)
    field.use(field.hero, status("deep_wound"), status("dodge"))
    field.use(field.hero, hit(10))
    field.use(field.hero, status("bleed"))
    assert field.enemy.hp == 99 and field.enemy.stacks("deep_wound") == 1
    field.end_turn()
    field.end_turn()
    assert field.enemy.stacks("deep_wound") == 1  # держится, пока не ударят или не вылечат


def test_attack_leaves_its_own_new_wound(data):
    """Карта «удар и Глубокая рана» тратит старую рану, но не ту, что нанесла сама."""
    field = Field(data)
    field.use(field.hero, hit(10), status("deep_wound", 2))
    assert field.enemy.hp == 90 and field.enemy.stacks("deep_wound") == 2
    field.use(field.hero, hit(10), status("deep_wound"))
    assert field.enemy.hp == 70 and field.enemy.stacks("deep_wound") == 1


def test_deep_wound_adds_up_with_rage(data):
    """Раздел 7: 10 × (1 + 0,5 + 0,25) × 1,25 от Уязвимости = 21,875."""
    field = Field(data)
    field.apply_status(field.hero, "rage", 1)
    field.apply_status(field.enemy, "vulnerable", 1)
    field.apply_status(field.enemy, "deep_wound", 1)
    field.use(field.hero, hit(10))
    assert field.enemy.hp == 100 - 21


# --- реакции ---


@pytest.mark.parametrize(("first", "second", "on_apply"), [("poison", "burning", 3 + 4), ("burning", "poison", 4 + 3)])
def test_gas_explosion_in_any_order(data, first, second, on_apply):
    """3 Яда и 2 Горения: сначала урон при наложении, потом (3 + 2) × 2 = 10."""
    stacks = {"poison": 3, "burning": 2}
    field = Field(data)
    field.use(field.hero, status(first, stacks[first]))
    field.use(field.hero, status(second, stacks[second]))
    assert field.enemy.hp == 100 - on_apply - 10 and not field.enemy.statuses
    assert [event.status for event in field.events if event.kind == REACTION] == ["gas_explosion"]


def test_thermal_shock(data):
    field = Field(data, enemy=fighter(block=21))
    field.use(field.hero, status("chill"))
    field.use(field.hero, status("burning"))
    assert field.enemy.block == 11 and {key: state.stacks for key, state in field.enemy.statuses.items()} == {"fragile": 2}


def test_infected_blood_grows_bleed(data):
    field = Field(data)
    field.use(field.hero, status("poison"), status("bleed"))
    assert field.enemy.hp == 98
    field.end_turn()
    field.end_turn()
    assert field.enemy.stacks("bleed") == 2  # +1 от реакции, в этот же ход он не слабеет
    assert field.enemy.hp == 95  # Яд, Кровотечение и новый стак Кровотечения


def test_execution_is_single_critical_pierce(data):
    field = Field(data)
    field.use(field.hero, status("shackles"), status("vulnerable"))
    field.use(field.hero, hit(10))
    assert field.enemy.hp == 88  # обычный удар: только Уязвимость
    field.use(field.hero, hit(10, pierce=True))
    assert field.enemy.hp == 88 - 25 and field.enemy.stacks("shackles") == 0
    field.use(field.hero, hit(10, pierce=True))
    assert field.enemy.hp == 63 - 12


# --- шина триггеров ---


def test_triggers_run_breadth_first(data):
    """Ответы на событие идут за всеми, кто уже стоит в очереди."""
    abilities = (
        {"trigger": "on_turn_start", "actions": [{"type": "gain_block", "amount": 1}]},
        {"trigger": "on_turn_start", "priority": 5, "actions": [{"type": "gain_block", "amount": 2}]},
        {"trigger": "on_block_gained", "condition": {"stat": "event.amount", "op": "<", "value": 3}, "limit": {"per_turn": 2},
         "actions": [{"type": "gain_block", "amount": 3}]},
    )  # fmt: skip
    field = Field(data, hero=fighter(abilities=abilities))
    assert [event.amount for event in field.events if event.kind == "on_block_gained"] == [2, 1, 3, 3]


def test_endless_chain_is_cut(data):
    echo = {"trigger": "on_block_gained", "actions": [{"type": "gain_block", "amount": 1}]}
    field = Field(data, hero=fighter(abilities=(echo,)))
    field.use(field.hero, {"type": "gain_block", "amount": 1})
    depths = [event.depth for event in field.events if event.kind == "on_block_gained"]
    assert depths == list(range(1, MAX_TRIGGER_DEPTH + 2))  # последнее событие уже никого не будит


def test_limits(data):
    once = {
        "trigger": "on_card_played_by_owner",
        "limit": {"per_turn": 1, "per_battle": 2},
        "actions": [{"type": "gain_block", "amount": 1}],
    }
    field = Field(data, hero=fighter(abilities=(once,)))
    for expected in (1, 2, 2):
        field.use(field.hero)
        field.use(field.hero)
        assert field.hero.block == expected
        field.end_turn()
        field.end_turn()


def test_same_seed_same_battle(data):
    def story(seed):
        field = Field(data, "twilight_forest", fighter(cards=9), fighter(cards=9), seed)
        for _ in range(6):
            active = field.hero if field.active_side == 0 else field.enemy
            field.use(active, hit(5), status("poison"), {"type": "discard", "count": 1, "selector": "random"})
            field.end_turn()
        return [(event.kind, event.amount, event.after) for event in field.events]

    assert story(5) == story(5)
    assert any(story(5) != story(seed) for seed in range(6, 12))


def test_dead_creatures_stay_out_of_it(data):
    field = Field(data, enemy=fighter(hp=5))
    field.sides[1].append(second := fighter())
    everyone = {"selector": "all_enemies"}
    field.use(field.hero, hit(5, target=everyone), status("bleed", 1, everyone))
    assert field.enemy.dead and not field.finished and not field.enemy.statuses
    assert second.hp == 94
    field.use(field.hero, hit(1))  # цель по умолчанию — первый живой враг
    assert second.hp == 93
