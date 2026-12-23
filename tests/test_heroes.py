"""Классовые механики героев на настоящих данных: Призма, Столпы, врождённые способности, фазы боссов."""

import pytest

from core.entities.creature import CardCopy, Creature
from tests.battlefield import SELF, Field, fighter, hit, status
from visuals.sprites.skins import SKINS


def field_of(data, hero, *enemy_tags, hp=300, **fields) -> Field:
    field = Field(data, hero=Creature(data.creatures[hero]), enemy=fighter(*enemy_tags, hp=hp), **fields)
    field.hero.stamina = 10
    return field


def play(field, *names) -> None:
    for name in names:
        copy = CardCopy(field.data.cards[name])
        field.hero.hand.append(copy)
        assert field.play(field.hero, copy), field.why_not(field.hero, copy)


# --- Воин ---


def test_warrior_hits_undead_twice_as_hard(data):
    for tags, damage in (((), 12), (("undead",), 24)):
        field = field_of(data, "warrior", *tags)
        play(field, "warrior_valor")
        assert field.enemy.hp == 300 - damage


def test_warrior_survives_one_lethal_hit_per_battle(data):
    field = field_of(data, "warrior")
    assert field.hero.statuses["undying"].stacks == 1
    field.end_turn()
    field.use(field.enemy, hit(500, target={"selector": "target"}), type="attack")
    assert field.hero.hp == 1 and not field.hero.statuses and not field.finished
    field.use(field.enemy, hit(500, target={"selector": "target"}), type="attack")
    assert field.finished and field.winner == 1


# --- Элементалист ---


def test_three_equal_orbs_make_a_resonance(data):
    field = field_of(data, "elementalist")
    play(field, "elementalist_spark", "elementalist_spark")
    assert field.hero.orbs == ["fire", "fire"] and field.enemy.hp == 294
    play(field, "elementalist_pillar")  # две сферы Огня: 16 урона, третья сфера даёт выброс на 12 и Горение
    assert field.hero.orbs == []
    assert field.enemy.statuses["burning"].stacks == 2
    assert field.enemy.hp == 294 - 16 - 12 - 300 * 4 // 100


def test_prism_pushes_out_the_oldest_orb(data):
    field = field_of(data, "elementalist")
    play(field, "elementalist_gust", "elementalist_spark", "elementalist_cold_mind", "elementalist_stone_spike")
    assert field.hero.orbs == ["fire", "frost", "earth"]


def test_card_without_an_element_repeats_the_last_orb(data):
    field = field_of(data, "elementalist")
    play(field, "neutral_light_strike")
    assert field.hero.orbs == []  # повторять нечего
    play(field, "elementalist_cold_mind", "neutral_light_strike")
    assert field.hero.orbs == ["frost", "frost"]


def test_harmony_pays_once_per_turn(data):
    field = field_of(data, "elementalist")
    field.hero.stamina = 9
    play(field, "elementalist_spark", "elementalist_gust")
    assert field.hero.stamina == 9
    play(field, "elementalist_cold_mind")
    assert field.hero.stamina == 9  # потрачена 1, вернулась 1
    play(field, "elementalist_stone_spike")
    assert field.hero.stamina == 8


def test_cocoon_turns_orbs_into_block(data):
    field = field_of(data, "elementalist")
    play(field, "elementalist_spark", "elementalist_cold_mind")
    field.end_turn()
    field.use(field.enemy, hit(500, target={"selector": "target"}), type="attack")
    assert (field.hero.hp, field.hero.block, field.hero.orbs) == (1, 20, [])


# --- Паладин ---


def test_pillars_change_what_cards_do(data):
    field = field_of(data, "paladin")
    assert field.hero.stance == "steadfast"
    block = field.hero.block
    play(field, "paladin_templar_strike")
    assert field.hero.block == block + 4 + 3 and field.enemy.hp == 293
    play(field, "paladin_call_wrath")
    assert field.hero.stance == "retribution" and field.hero.statuses["rage"].stacks == 1
    assert field.enemy.hp == 293 - 6 - 4  # ещё 4 урона даёт сам Столп
    assert field.cost_of(field.hero, CardCopy(data.cards["paladin_hammer"])) == 1


def test_extra_healing_becomes_block_only_under_steadfast(data):
    field = field_of(data, "paladin")
    field.hero.hp -= 2
    block = field.hero.block
    play(field, "paladin_prayer")  # лечит на 6: 2 в здоровье, 4 в Защиту, ещё 3 за карту
    assert field.hero.hp == field.hero.max_hp and field.hero.block == block + 4 + 3


@pytest.mark.parametrize(("tags", "taken"), [((), 12), (("undead",), 10)])
def test_retribution_is_risky_except_against_the_unholy(data, tags, taken):
    field = field_of(data, "paladin", *tags)
    play(field, "paladin_call_wrath")
    field.hero.block = 0
    field.end_turn()
    before = field.hero.hp
    field.use(field.enemy, hit(10, target={"selector": "target"}), type="attack")
    assert before - field.hero.hp == taken


def test_scourge_does_not_blind(data):
    """Решение автора: против нежити Паладин силён, но Ослепление даёт только «Ослепляющая вспышка»."""
    field = field_of(data, "paladin", "undead")
    play(field, "paladin_templar_strike", "paladin_hammer")
    assert "blind" not in field.enemy.statuses
    play(field, "paladin_flash", "paladin_truth")
    assert field.enemy.stacks("blind") == 1 and field.enemy.stacks("weak") == 1


def test_last_bulwark(data):
    field = field_of(data, "paladin")
    play(field, "paladin_call_wrath")
    field.end_turn()
    field.use(field.enemy, hit(500, target={"selector": "target"}), type="attack")
    assert field.hero.hp == 1 and field.hero.stance == "steadfast"
    assert field.hero.block == (5 + 18) * 2  # смена Столпа даёт 5, потом ещё 18, и Оплот удваивает всё


# --- Ассасин ---


def test_every_fourth_card_hides_the_assassin(data):
    field = field_of(data, "assassin")
    block = field.hero.block
    for number in range(1, 5):
        field.use(field.hero, id=f"empty_{number}")
        assert ("dodge" in field.hero.statuses) is (number == 4)
    assert field.hero.block == block + 4


def test_second_chance_changes_the_hand_once(data):
    hero = Creature(data.creatures["assassin"])
    hero.draw_pile = [CardCopy(data.cards["assassin_lunge"]) for _ in range(20)]
    field = Field(data, hero=hero, enemy=fighter(hp=300))
    hero.block = 0
    field.end_turn()
    old = list(hero.hand)
    field.use(field.enemy, hit(40, target={"selector": "target"}), type="attack")
    assert len(hero.hand) == 5 and not set(map(id, old)) & set(map(id, hero.hand))
    new = list(hero.hand)
    field.use(field.enemy, hit(1, target={"selector": "target"}), type="attack")
    assert hero.hand == new


def test_blood_taste_needs_block(data):
    field = field_of(data, "assassin")
    copy = CardCopy(data.cards["assassin_blood_taste"])
    field.hero.block = 4
    field.hero.hand.append(copy)
    assert field.why_not(field.hero, copy) == "requires" and not field.play(field.hero, copy)
    field.hero.block = 5
    assert field.play(field.hero, copy) and field.hero.block == 0


# --- статусы, которые понадобились героям ---


@pytest.mark.parametrize(("ward", "caster_gets"), [("grace", 0), ("reflection", 2)])
def test_wards_stop_the_next_negative_status(data, ward, caster_gets):
    field = Field(data)
    field.use(field.enemy if field.active_side else field.hero, status(ward, target=SELF))
    field.end_turn()
    poison = status("weak", 2, target={"selector": "target"})
    field.use(field.enemy, poison)
    assert "weak" not in field.hero.statuses and ward not in field.hero.statuses
    assert field.enemy.stacks("weak") == caster_gets
    field.use(field.enemy, poison)
    assert field.hero.stacks("weak") == 2


def test_blind_misses_half_of_the_attacks(data):
    missed = 0
    for seed in range(200):
        field = Field(data, seed=seed)
        field.use(field.hero, status("blind", target=SELF))
        field.use(field.hero, hit(10, target={"selector": "target"}), type="attack")
        missed += field.enemy.hp == 100
        assert "blind" not in field.hero.statuses
    assert 70 < missed < 130


def test_missed_card_does_nothing_but_dodge_stops_only_the_blow(data):
    aim = {"selector": "target"}
    for seed in range(20):
        field = Field(data, seed=seed)
        field.use(field.hero, status("blind", target=SELF))
        field.use(field.hero, hit(10, target=aim), status("weak", target=aim), status("rage", target=SELF), type="attack")
        assert ("weak" in field.enemy.statuses) is (field.enemy.hp < 100)
        assert "rage" in field.hero.statuses  # себе карта помогает и при промахе
    field = Field(data)
    field.intervene([status("dodge", target=SELF)], field.enemy, field.hero)
    field.use(field.hero, hit(10, target=aim), status("weak", target=aim), type="attack")
    assert field.enemy.hp == 100 and "weak" in field.enemy.statuses


# --- боссы ---


def test_boss_changes_phase_once_per_threshold(data):
    field = Field(data, hero=fighter(), enemy=Creature(data.creatures["goblin_king"]))
    king = field.enemy
    field.use(field.hero, hit(king.max_hp // 2, target={"selector": "target"}), type="attack")
    assert king.phase == 2 and king.block == 12
    field.intervene([{"type": "heal", "target": SELF, "amount": 60}], king, field.hero)
    assert king.phase == 2
    king.block = 0
    field.use(field.hero, hit(king.hp - 5, target={"selector": "target"}), type="attack")
    assert king.phase == 3


def test_everyone_in_the_campaign_has_a_look(data):
    foes = {enemy for chapter in data.campaign["chapters"] for level in chapter["levels"] for enemy in level}
    assert set(data.campaign["heroes"]) | foes <= set(SKINS)
    assert all(data.creatures[creature].skeleton in data.skeletons for creature in {*data.campaign["heroes"], *foes})
