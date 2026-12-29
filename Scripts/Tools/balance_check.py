"""Run with python -m Scripts.Tools.balance_check [upstream.csv candidate.csv]."""
import argparse
import csv
from itertools import zip_longest
from pathlib import Path
from types import SimpleNamespace as Actor

from Scripts import encounters as rules, keep
from Scripts.Classes.fight import fight_of
from Scripts.Tools import balance


def compare(before, after):
    with before.open(newline='') as left, after.open(newline='') as right:
        for a, b in zip_longest(csv.DictReader(left), csv.DictReader(right)):
            assert a and b and all(a[key] == b[key] for key in balance.FIELDS[:8]), (a, b)
            assert a['timeout'] == b['timeout'] == '0', (a, b)
            if a['level'] == '100':
                assert a == b, (a, b)


def road():
    for level in range(1, 101):
        for index in range(len(rules.ROSTER)):
            for group in (False, True):
                make = rules.scaled_gang if group else rules.scaled_enemy
                old = fight_of(make(index, level, Actor))
                new = fight_of(rules.road_foe(index, level, Actor, group=group))
                for a, b in zip(old.foes, new.foes, strict=True):
                    assert (a.hp, a.av, a.xp_reward) == (b.hp, b.av, getattr(b, 'loss_xp', b.xp_reward))
                    if level == 100:
                        assert (a.attack, a.speed, a.gold_reward) == (b.attack, b.speed, b.gold_reward)
                if new.together:
                    assert len({foe.speed for foe in new.foes}) == 1
            if level < 100:
                foe = rules.road_foe(index, level, Actor, condition='Rising heat')
                foe.hp, foe.actions_taken, foe.intent = 1, 10, 'heavy'
                assert foe.attack * rules.plan_power(foe) <= .90 * rules.base_health(level) + 1e-8
    foe = rules.road_foe(5, 99, Actor)
    foe.hp, foe.intent = foe.max_hp // 2, 'mend'
    assert rules.interrupt(foe, 'skill')
    adds = rules.enter_phase(foe)
    assert len(adds) == 2 and not any(add.xp_reward or add.gold_reward for add in adds)
    assert foe.intent == 'staggered' and not rules.next_phase(foe)
    rules.finish_action(foe)
    assert foe.intent_index == 0 and foe.intent == foe.intent_cycle[0]


def settlement():
    api, screen = balance.api, balance.battle
    for difficulty in range(4):
        for group in (False, True):
            player = balance.Case(19, 'warrior', 0).hero()
            player.money, player.xpneeded, player.xp = 0, 1000, 999
            api.enemy = rules.road_foe(3, 19, Actor, difficulty, group=group)
            fight = fight_of(api.enemy)
            preview = fight.total('xp_reward'), fight.total('gold_reward')
            screen.prepare_combat_state()
            win = screen.settle_victory()
            assert (win.battle_xp, win.battle_gold) == preview
            assert player.level == 20
            player.hp -= 12
            player.duel_state.ultimate = 3
            screen.prepare_combat_state(carry=True)
            assert player.total_hp - player.hp == 12 and player.duel_state.ultimate == 3
            for foe in fight.foes:
                foe.hp = foe.max_hp // 2
            fraction = 1 - fight.total('hp') / fight.total('max_hp')
            assert screen.settle_defeat().xp == round(fight.total('loss_xp') * .5 * fraction)
    player.av = 100
    keep.swear(player, api.enemy, ('first',))
    assert (player.av, api.enemy.av) == (0, 100)
    assert rules.potion_rules(99, None) == (20, 3)
    assert rules.potion_rules(100, None) == rules.potion_rules(99, keep.Duel()) == (24, 2)


def equipment():
    api = balance.api
    sword = Actor(level=24, atk=11, level_power=.04)
    assert api.get_actual_atk(sword) == api.item_stat_preview(sword, 'Weapons', 24) == 607
    assert sword.atk == 11 and api.get_actual_atk(sword, 1) == 11
    sword.atk = 305
    assert api.get_actual_atk(sword) == round(305 * 1.04 ** 24)
    hero = balance.Case(1, 'mage', 0).hero()
    piece = api.create_fragment('Ring', 'HP', level=1)
    original = api.fragment_item_parts(piece)
    api.FRAGMENT_EQUIPPED_OBJECTS['Ring'] = piece
    for level in (1, 10, 19, 20, 99, 100):
        hero.level = level
        api.refresh_player_core_stats()
        shown = api.item_stat_preview(piece, 'Fragments', piece.level, hero_level=level)
        assert hero.fragment_bonuses['hp_flat'] == shown
        assert api.fragment_item_parts(piece) == original
    assert api.scale_fragment_bonus('hp_flat', 100, 1) == 10
    assert api.scale_fragment_bonus('hp_flat', 100, 20) == 50


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pair', type=Path, nargs='*')
    args = parser.parse_args()
    if args.pair:
        if len(args.pair) != 2:
            parser.error('expected upstream and candidate CSV paths')
        compare(*args.pair)
    balance.worker()
    from Scripts.Tools.balance_prices import check_prices
    road()
    settlement()
    equipment()
    check_prices()
    print('Balance checks passed.')


if __name__ == '__main__':
    main()
