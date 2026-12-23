"""Правила и бонусы девяти локаций."""

from battlefield import SELF, Field, card, fighter, hit, status

from core.combat.events import IMMUNE, MISSED
from core.entities.creature import CardCopy

HEAL = {"type": "heal", "amount": 10}


def test_nine_locations(data):
    assert [location.tier for location in data.locations.values()] == [3] * 3 + [2] * 3 + [1] * 3


def _misses(data, attacks, *tags) -> int:
    count = 0
    for seed in range(400):
        field = Field(data, "twilight_forest", fighter(*tags), seed=seed)
        for _ in range(attacks):
            field.use(field.hero, hit(1))
        count += field.kinds().count(MISSED)
    return count


def test_twilight_forest(data):
    assert 70 <= _misses(data, 1) <= 130  # 25% от 400
    assert _misses(data, 3) == _misses(data, 1)  # мрак мешает только первой атаке хода
    assert _misses(data, 1, "beast") == _misses(data, 1, "shadow") == 0
    field = Field(data, "twilight_forest", fighter("elf", "shadow"), fighter("goblin"))
    assert field.hero.stacks("dodge") == 1 and field.enemy.stacks("dodge") == 0


def test_bandit_camp(data):
    field = Field(data, "bandit_camp", fighter("goblin"), fighter(block=4))
    field.use(field.hero, hit(10))
    assert field.enemy.stacks("bleed") == 1 and field.enemy.hp == 93  # 6 прошло, 1 от Кровотечения
    field.use(field.hero, hit(10))
    assert field.enemy.stacks("bleed") == 1 and field.enemy.hp == 83  # Защиты не было, пробивать нечего
    human = Field(data, "bandit_camp", fighter("human"), fighter(block=5))
    human.use(human.hero, hit(3))
    human.use(human.hero, hit(2))
    assert human.enemy.block == 0 and human.enemy.hp == 100
    human.use(human.hero, hit(10))
    assert human.enemy.hp == 89  # +15%


def test_abandoned_village(data):
    field = Field(data, "abandoned_village", fighter("undead", block=10), fighter("undead"))
    assert (field.hero.block, field.enemy.block) == (16, 6)
    field.use(field.hero, {"type": "gain_block", "amount": 10})
    assert field.hero.block == 24  # карты дают на 20% меньше
    field.enemy.hp, field.hero.hp, field.enemy.block = 50, 50, 0
    field.end_turn()
    field.end_turn()
    assert (field.hero.hp, field.enemy.hp) == (50, 53)  # у героя осталась Защита


def test_sand_tomb(data):
    field = Field(data, "sand_tomb", fighter("human"), fighter("construct", "golem"))
    field.hero.hp = 50
    field.use(field.hero, HEAL)
    assert field.hero.hp == 57
    field.apply_status(field.hero, "corruption", 1)
    field.use(field.hero, HEAL)
    assert field.hero.hp == 57 + 3 - 5  # Порча режет до 5 и ранит на 5, зной оставляет 3
    field.use(field.hero, status("poison"))
    assert field.enemy.stacks("poison") == 0 and field.enemy.hp == 100 and IMMUNE in field.kinds()
    for _ in range(4):
        field.end_turn()
    assert field.round == 3 and field.enemy.block == 8
    assert field.hero.stacks("fragile") == field.enemy.stacks("fragile") == 1
    field.end_turn()
    assert field.hero.stacks("fragile") == 0 and field.enemy.block == 10  # Хрупкость урезала прибавку с 4 до 2


def test_ruined_courtyard(data):
    field = Field(data, "ruined_courtyard")
    assert field.hero.stacks("thorns") == field.enemy.stacks("thorns") == 2
    field.use(field.hero, hit(10, pierce=True))
    assert field.enemy.hp == 88 and field.hero.hp == 97  # 12,5 вниз, обратно 30% от 12
    field.end_turn()
    assert field.hero.stacks("thorns") == 2 and field.enemy.stacks("thorns") == 0


def test_ruined_courtyard_favours_marauders(data):
    """У гоблинов и орков Шипы от обломков не кончаются, у остальных спадают после первого раунда."""
    field = Field(data, "ruined_courtyard", fighter("human"), fighter("orc"))
    for _ in range(3):
        field.end_turn()
        assert field.enemy.stacks("thorns") == 2
        field.end_turn()
        assert field.hero.stacks("thorns") == 0 and field.enemy.stacks("thorns") == 2
    field.use(field.hero, hit(20))
    assert field.hero.hp == 94  # обратно 30%


def test_every_location_has_a_bonus(data):
    for location in data.locations.values():
        first, *rest = location.bonus.split(":")[0].split(" и ")
        named = {data.text(f"tag.{tag}") for tag in data.tags}
        assert {first, *rest} <= named, location.id


def test_ruined_coliseum(data):
    field = Field(data, "ruined_coliseum", fighter("human", "warrior"))
    probe = CardCopy(card(cost=2))
    field.use(field.hero, hit(1))
    assert field.cost_of(field.hero, probe) == 2 and field.hero.stacks("rage") == 1
    field.use(field.hero)
    assert field.cost_of(field.hero, probe) == 1 and field.hero.stacks("rage") == 1
    field.use(field.hero, cost=2)
    assert field.hero.stamina == 9 and field.hero.stacks("vulnerable") == 1
    field.end_turn()
    assert field.hero.stacks("vulnerable") == 1  # враг успевает воспользоваться
    field.use(field.enemy, hit(10))
    assert field.hero.hp == 88


def test_obsidian_citadel(data):
    field = Field(data, "obsidian_citadel", fighter(block=1), fighter("demon"))
    field.enemy.hp = 50
    field.end_turn()
    assert field.hero.stacks("burning") == 0 and field.enemy.stacks("burning") == 2 and field.enemy.hp == 54
    burnt = Field(data, "obsidian_citadel")
    burnt.end_turn()
    assert burnt.hero.hp == burnt.enemy.hp == 96


def test_dungeon_of_dead(data):
    field = Field(data, "dungeon_of_dead", fighter("human", cards=9), fighter("undead", hp=50))
    assert field.enemy.max_hp == field.enemy.hp == 60
    assert field.hero.stacks("corruption") == 1 and field.enemy.stacks("corruption") == 0
    field.use(field.hero, {"type": "remove_status", "status": "all_negative"})
    for _ in range(6):
        field.end_turn()
        assert field.hero.stacks("corruption") == 1  # фон не проходит
    field.end_turn()
    field.use(field.enemy, hit(5))
    assert field.hero.stacks("poison") == 1


def test_dungeon_death_feeds_the_living(data):
    outcomes = set()
    for seed in range(20):
        field = Field(data, "dungeon_of_dead", fighter("undead", stamina=4), fighter(hp=5), seed)
        field.sides[1].append(second := fighter("undead"))
        field.use(field.hero, hit(5))
        outcomes.add((field.hero.stamina, field.hero.stacks("rage"), second.stamina, second.stacks("rage")))
    assert outcomes == {(5, 0, 10, 0), (4, 1, 10, 1)}  # у второго стамина уже на пределе в 10


def test_ice_crown(data):
    field = Field(data, "ice_crown", fighter("human"), fighter("elemental", "frost"))
    field.end_turn()
    field.hero.block = 5
    field.use(field.enemy, hit(3))
    assert field.hero.stacks("fragile") == 1
    field.end_turn()
    assert field.round == 2 and field.hero.stacks("chill") == 1 and field.enemy.stacks("chill") == 0
    field.use(field.hero, {"type": "gain_block", "amount": 1, "target": SELF}, cost=1)
    assert field.hero.stamina == 8 and field.hero.stacks("chill") == 0
