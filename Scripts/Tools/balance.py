"""Paired, fixed-level playtests. Only spawned workers install the synthetic runtime."""
import argparse
import csv
import itertools
import multiprocessing
import os
import random
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from multiprocessing.util import Finalize
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Actor
from typing import NamedTuple

from Scripts import encounters as rules
from Scripts.Classes import roster
from Scripts.Classes.fight import fight_of
from Scripts.Classes.sparring import choose
from Scripts.journeys import journey_of

FIELDS = 'level class seed mode difficulty build policy opponent win hp_fraction turns potions stages timeout'.split()
CHECKPOINTS = (10, 25, 40, 51, 60, 70, 75, 80, 85, 90, 95, 99, 100)
ORDER = ('attack_root', 'skill_root', 'ult_root', 'skill_left', 'skill_crown', 'attack_left',
         'attack_crown', 'ult_left', 'ult_crown', 'power_root', 'power_left', 'power_crown')


class Result(NamedTuple):
    win: int
    hp_fraction: float
    turns: int
    potions: int
    timeout: int


def quiet(*args, **kwargs):
    pass


def worker():
    global api, battle
    folder = TemporaryDirectory()
    previous = Path.cwd()
    Finalize(None, folder.cleanup, exitpriority=1)
    Finalize(None, os.chdir, (previous,), exitpriority=2)
    os.chdir(folder.name)
    from Scripts import functions as api
    api.PROJECT_ROOT = Path.cwd()
    from Scripts.Screens import battle_screen as battle
    api.sound = api.write_file = quiet
    api.setting = Actor(reduce_motion=True)
    for name in ('animate', '_record_battle_action', '_cue', 'update_health_audio', 'apply_preset',
                 'effect', 'reset_effects', 'battle_show_data'):
        setattr(battle, name, quiet)


@lru_cache(maxsize=32)
def training(level, kind, skill_first):
    player = Actor(level=level, player_class=kind, class_talents={})
    order = list(ORDER)
    if skill_first:
        order[0], order[1] = order[1], order[0]
    for key in order:
        while roster.learn(player, kind, key):
            pass
    return player.class_talents


class Case:
    def __init__(self, level, kind, seed):
        self.level, self.kind, self.seed = level, kind, seed
        self.full = level in CHECKPOINTS
        self.combat = 100000 * level + 100 * seed
        self.drops = {}

    def equipment(self, build):
        from Scripts.wares import item_of
        rng = random.Random(self.seed)
        gear = dict.fromkeys(('Weapons', 'Bodywear', 'Helmets'))
        if build in ('drops', 'skill-first'):
            for level in range(2, self.level + 1):
                category, fields = rules.gear_drop(level, rng)
                gear[category] = fields
        elif self.level > 1 or build == 'strong':
            age = max(1, self.level - 10) if build == 'old' else self.level
            while None in gear.values():
                category, fields = rules.gear_drop(age, rng)
                if gear[category] is None:
                    gear[category] = fields
        return tuple(item_of(key, fields) if fields else Actor() for key, fields in gear.items())

    def hero(self, potions=0, build='current'):
        from copy import copy
        random.seed(self.seed)
        if build not in self.drops:
            self.drops[build] = self.equipment(build)
        pieces = tuple(map(copy, self.drops[build]))
        fragments = {}
        if build == 'strong':
            cap = api.max_item_level_for_player('Fragments', self.level)
            fragments = {slot: api.create_fragment(slot, level=cap) for slot in api.FRAGMENT_SLOTS}

        def load(index):
            api.item, api.armor, api.head = pieces
            api.FRAGMENT_EQUIPPED_OBJECTS = fragments

        api.load_item = load
        api.d, api.game = Actor(), Actor(expedition=None)
        ranks = training(self.level, self.kind, build == 'skill-first')
        api.player = player = Actor(level=self.level, player_class=self.kind, feats={}, save=quiet,
                                    class_talents={k: v.copy() for k, v in ranks.items()}, healing_potions=potions)
        api.refresh_player_core_stats()
        player.hp = player.total_hp
        player.life_steal = round((getattr(api.item, 'level', 0) // 10) * .1, 1)
        random.seed(self.combat)
        return player

    def fight(self, foe, run=None, policy='tactical', carry=False, chooser=None):
        player, game = api.player, api.game
        api.enemy, game.expedition = foe, run
        battle.prepare_combat_state(carry)
        state, fight, journey = player.duel_state, fight_of(foe), journey_of(run)
        game.goto = battle.battle_loop
        used = 0
        while game.goto not in (battle.battle_win, battle.battle_lose):
            if game.goto == battle.battle_loop and player.duel_turn >= 120:
                return Result(0, 0, 120, used, 1)
            if game.goto != battle.player_turn:
                game.goto()
                continue
            if (player.hp < player.total_hp * .65 and journey.potions_for(player)
                    and (player.duel_turn >= player.next_free_drink or player.boons and player.boons.best('snack'))):
                battle.drink_potion()
                used += 1
            move = 'attack'
            if policy != 'basic':
                state.armed = state.available('empower')
                if chooser:
                    api.enemy, move = chooser(player, state, fight)
                else:
                    api.enemy, move = choose(player, state, fight, random.random, .2 if policy == 'casual' else 0)
            if move == 'guard':
                battle.raise_guard()
            else:
                battle.battle_attack(move)
        return Result(int(game.goto == battle.battle_win), max(0, player.hp) / player.total_hp,
                      player.duel_turn, used, 0)

    def row(self, mode, opponent, result, stages=1, policy='tactical', build='current', difficulty=1):
        return (self.level, self.kind, self.seed, mode, rules.DIFFICULTIES[difficulty], build, policy,
                opponent, *result[:4], stages, result.timeout)

    def expedition(self):
        rng = random.Random(900000 * self.level + self.seed)
        run = rules.Expedition(5, [rng.randrange(7) for _ in range(5)],
                               ['Clear skies'] + [rng.choice(tuple(rules.CONDITIONS)) for _ in range(4)],
                               gangs={i for i in range(1, 5) if rng.random() < rules.GANG_CHANCE})
        player = self.hero(1, 'drops')
        turns = used = cleared = 0
        for stage, index in enumerate(run.route):
            random.seed(self.combat + index)
            result = self.fight(run.foe(stage, self.level, Actor), run, carry=bool(stage))
            turns += result.turns
            used += result.potions
            if not result.win:
                break
            cleared += 1
            run.reward(0)
            if not run.advance():
                break
            percent = rules.rest_percent(self.level) if hasattr(rules, 'rest_percent') else 30
            player.hp = min(player.total_hp, player.hp + round(player.total_hp * percent / 100))
            player.healing_potions += 1
        return self.row('expedition', 'Five stages', result._replace(turns=turns, potions=used), cleared, build='drops')

    def road(self):
        variants = [('single', d, 'drops', p) for d in range(4) for p in ('basic', 'tactical')]
        variants.append(('single', 1, 'drops', 'casual'))
        variants.extend(('single', 1, build, 'tactical') for build in ('current', 'old', 'strong', 'skill-first'))
        variants.extend((mode, 1, 'drops', 'tactical') for mode in ('group', 'supply'))
        for mode, difficulty, build, policy in variants:
            for index, row in enumerate(rules.ROSTER):
                self.hero(int(mode == 'supply'), build)
                random.seed(self.combat + index)
                if hasattr(rules, 'road_foe'):
                    foe = rules.road_foe(index, self.level, Actor, difficulty, group=mode == 'group')
                else:
                    make = rules.scaled_gang if mode == 'group' else rules.scaled_enemy
                    foe = make(index, self.level, Actor, difficulty)
                result = self.fight(foe, policy=policy)
                yield self.row(mode, row[0], result, 1, policy, build, difficulty)
        yield self.expedition()


def trials(task):
    level, kind, seed, suite = task
    case = Case(level, kind, seed)
    rows = list(case.road()) if suite != 'regions' else []
    if suite != 'road':
        from Scripts.Tools import balance_regions, balance_caves, balance_peak
        for module in (balance_regions, balance_peak, balance_caves):
            rows.extend(module.trials(case))
    return rows


def levels(text):
    values = []
    for part in text.split(','):
        ends = part.split('-')
        if not 1 <= len(ends) <= 2 or not all(n.isdecimal() for n in ends):
            raise argparse.ArgumentTypeError('expected comma-separated levels or ranges')
        first, last = int(ends[0]), int(ends[-1])
        if not 1 <= first <= last <= 100:
            raise argparse.ArgumentTypeError('expected ascending levels from 1 to 100')
        values.extend(range(first, last + 1))
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--levels', type=levels, required=True)
    parser.add_argument('--seeds', type=int, required=True)
    parser.add_argument('--suite', choices=('all', 'road', 'regions'), default='all')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error('seeds must be positive')
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error('write results outside the repository')
    try:
        stream = args.output.open('x', newline='', encoding='utf-8')
    except OSError as error:
        parser.error(str(error))
    tasks = itertools.product(args.levels, roster.CLASSES, range(args.seeds), [args.suite])
    workers = min(9, os.cpu_count() or 1, len(args.levels) * len(roster.CLASSES) * args.seeds)
    with stream, ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context('spawn'), initializer=worker) as pool:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        for rows in pool.map(trials, tasks):
            writer.writerows(rows)


if __name__ == '__main__':
    main()
