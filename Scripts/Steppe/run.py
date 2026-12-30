"""Holding the orc camp: ten waves, the jobs between them, and what is safe.

A run is saved as JSON in ``Player/steppe.txt`` after every wave and every job,
so it can be left alone at any break. Closing the game during a wave starts that
wave again. Loot is loose until a flag stands behind it: falling costs only what
was gathered since then.
"""
from dataclasses import dataclass
import json
import random

from Scripts import potions
from Scripts.Caves import gems as shop
from Scripts.Caves.buffs import Boons
from Scripts.Caves.trip import win_gold
from Scripts.Steppe import cook
from Scripts.journeys import Journey

WAVES, FLAG = 10, 5
# How often the drum falls, by the last wave it counts for.
BEATS = ((4, 7), (7, 5), (WAVES, 3))
STICKS = {FLAG: 3, WAVES: 5}  # every other wave brings one
GEMS = {FLAG: 1, WAVES: 2}
PAY, RISE = .8, 1.12  # gold of the first wave, counted in ordinary wins, and its growth
POTIONS = 2
REST = 50  # percent of health that comes back in every break
HANDS = 2
FENCE, STEW, STONE, BRIBE = 12, 25, 15, 1.2
# Health and attack of the camp's foes: at the first wave, and with every wave after it.
HEALTH, TOUGHER = .45, .035
# Attack before and after the flag, by level.
FORCE = {
    1: (2.8, 1.25), 10: (2.50, 1.32), 25: (3.05, 1.62), 51: (4.4, 2.65),
    70: (5.45, 3.45), 80: (5.9, 3.94), 90: (6.35, 4.42), 99: (6.9, 4.8), 100: (7.95, 4.88),
}
# What the two strong foes are made of, compared to the others.
STRONG = {"Drum Major": (1.15, 1.0), "Orc Warchief": (1.15, .95)}
VERSION = 1

# (title of the wave, (foe, what it is called), ...). Later waves pick one line-up.
LINEUPS = {
    1: (("A lone orc", ("Orc", "")),),
    2: (("Orc with music", ("Orc", ""), ("Drummer", "")),),
    3: (("Orc with cover", ("Orc", ""), ("Shieldbearer", "")),),
    4: (("Orc with soup", ("Orc", ""), ("Brewer", "")),),
    5: (("Drum Major", ("Drum Major", "")),),
    6: (("Second shift", ("Orc", ""), ("Shieldbearer", ""), ("Drummer", "")), ("Night shift", ("Orc", ""), ("Drummer", ""), ("Brewer", ""))),
    7: (("Family visit", ("Orc", "Gruk"), ("Orc", "Gruk's cousin"), ("Drummer", "")), ("Lunch break", ("Orc", ""), ("Brewer", ""), ("Drummer", ""))),
    8: (("Heavy doors", ("Orc", ""), ("Shieldbearer", ""), ("Brewer", "")), ("Two of a kind", ("Orc", "Bruk"), ("Orc", "Also Bruk"))),
    9: (("Everybody else", ("Orc", "Gruk"), ("Orc", "Bruk"), ("Shieldbearer", "")), ("Whole kitchen", ("Orc", "Gruk"), ("Orc", "Bruk"), ("Brewer", ""))),
    10: (("Orc Warchief", ("Orc Warchief", "")),),
}


@dataclass(frozen=True)
class Job:
    icon: str
    name: str
    text: str
    done: str


JOBS = {
    "fence": Job("▲", "Spike fence", "Every foe starts the next wave with {fence}% less health.", "Sharp side out. This time you checked."),
    "oil": Job("●", "Oil", "The first foe of the next wave burns for 3 turns.", "The ground by the gate is very shiny now."),
    "stew": Job("♥", "Stew", "Heals {stew}% of your health at once.", "It has no name. It is delicious."),
    "stone": Job("◆", "Grindstone", "Deal {stone}% more damage in the next wave.", "Now it cuts paper. And the table."),
    "drum": Job("◉", "Loosen the drum", "The first {beats} of the next wave {is_are} skipped.", "It says 'pff' now."),
    "bribe": Job("◈", "Bribe the guard", "One foe fewer in the next wave, for {price} gold.", "“I saw nobody. Because nobody came.”"),
}
FINDS = {
    "Weapons": (("axe", "Orcish Can Opener", "Opens cans, doors, and discussions."), ("hammer", "Tent Peg, Large", "The tent it held is somewhere in the next valley."),
                ("sword", "Bread Knife of Rage", "The bread started it."), ("bow", "Bow Without Instructions", "They were lost. By everybody. Every time.")),
    "Bodywear": (("bodywear", "Campfire Coat", "Smells of smoke and a good evening."), ("bodywear", "Shoulder Pads, Both", "Usually there is only one."), ("bodywear", "Vest of Many Pockets", "All of them hold snacks.")),
    "Helmets": (("helmet", "Soup Bowl, Clean", "Was not always."), ("helmet", "Helmet With Horns", "The horns are for the coat."), ("helmet", "Sun Hat, Iron", "The sun has not complained.")),
}


def _path():
    from Scripts.functions import PROJECT_ROOT
    return PROJECT_ROOT / "Player" / "steppe.txt"


def force(level, wave):
    """How hard the camp's foes hit at a level, compared to ordinary ones."""
    half, steps = wave > FLAG, sorted(FORCE)
    level = max(steps[0], min(steps[-1], level))
    upper = next(step for step in steps if step >= level)
    lower = max((step for step in steps if step <= level))
    part = (level - lower) / (upper - lower) if upper > lower else 0
    return FORCE[lower][half] * (1 - part) + FORCE[upper][half] * part


def beat_of(wave):
    """Every how many turns the drum falls in a wave."""
    return next(every for last, every in BEATS if wave <= last)


class Run(Journey):
    # What the file holds. kept_ values are safe behind the flag.
    FIELDS = {
        "seed": int, "wave": int, "level": int, "health": float, "potions": int, "gold": int, "sticks": int, "gems": int, "gear": list,
        "kept_gold": int, "kept_sticks": int, "kept_gems": int, "kept_gear": list, "jobs": list, "over": bool,
    }

    def __init__(self, **state):
        for name, kind in self.FIELDS.items():
            setattr(self, name, state.get(name, kind()))
        self.fight = None
        self.active = True

    # ------------------------------------------------------- start and save

    @classmethod
    def start(cls, player, seed=None):
        return cls(seed=random.randrange(1 << 40) if seed is None else seed, wave=1, level=int(player.level), health=1.0)

    def to_text(self):
        return json.dumps({"version": VERSION, **{name: getattr(self, name) for name in self.FIELDS}}, separators=(",", ":"))

    @classmethod
    def from_text(cls, text):
        """Read a saved run. Raises ValueError when anything in it makes no sense."""
        try:
            state = json.loads(text)
            if not isinstance(state, dict) or state.pop("version", None) != VERSION or set(state) != set(cls.FIELDS):
                raise ValueError("not a run")
            for name, kind in cls.FIELDS.items():
                value = state[name]
                if kind is float and type(value) is int:
                    value = state[name] = float(value)
                if type(value) is not kind or kind is int and value < 0:
                    raise ValueError(name)
            run = cls(**state)
            fine = (
                1 <= run.wave <= WAVES + 1 and run.over == (run.wave > WAVES) and 0 < run.health <= 1 and run.potions <= POTIONS
                and set(run.jobs) <= set(JOBS) and len(set(run.jobs)) == len(run.jobs)
                and all(category in ("Weapons", "Bodywear", "Helmets") and all(isinstance(part, str) and ";;" not in part and "\n" not in part for part in parts)
                        and len(parts) == (13 if category == "Weapons" else 9) for category, parts in [*run.gear, *run.kept_gear])
            )
            if not fine:
                raise ValueError("not a run")
            return run
        except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as error:
            raise ValueError("not a run") from error

    def save(self):
        from Scripts.functions import write_file
        write_file(_path(), self.to_text())

    def rng(self, *words):
        return random.Random("|".join(map(str, (self.seed, self.wave, *words))))

    # ----------------------------------------------------------- the break

    def hands(self, player):
        """How many jobs there is time for before the next wave."""
        owned = cook.owned(player)
        if self.wave == 1 and "early" not in owned:
            return 0
        return HANDS + (self.wave > FLAG) + ("hand" in owned)

    def left(self, player):
        return max(0, self.hands(player) - len(self.jobs))

    def price(self, player):
        """What the guard wants for looking away."""
        return max(1, round(win_gold(self.level) * BRIBE * (.5 if "face" in cook.owned(player) else 1)))

    def words(self, player, key):
        """What a job does, with the numbers that count right now."""
        owned = cook.owned(player)
        skips = 2 if "skin" in owned else 1
        return JOBS[key].text.format(
            fence=20 if "spikes" in owned else FENCE, stew=40 if "pot" in owned else STEW, stone=STONE, price=f"{self.price(player):,}",
            beats="two beats" if skips > 1 else "beat", is_are="are" if skips > 1 else "is")

    def refusal(self, player, key):
        """Why a job cannot be done now, or an empty string."""
        if key in self.jobs:
            return "That is done already."
        if self.left(player) < 1:
            return "There is no time left. They are at the gate." if self.hands(player) else "There is no time before the first wave."
        if key == "stew" and self.health >= 1:
            return "You are not hungry. You are fine."
        if key == "bribe":
            if self.wave in (FLAG, WAVES):
                return "Nobody can bribe that one."
            if len(self.lineup()[1]) < 2:
                return "Only one is coming. He is the guard."
            if self.gold + self.kept_gold < self.price(player):
                return "You do not carry enough gold for that."
        return ""

    def work(self, player, key):
        """Do a job. Returns the percent healed, for the stew."""
        reason = self.refusal(player, key)
        if reason:
            raise ValueError(reason)
        gained = 0
        if key == "stew":
            before = self.health
            self.health = min(1.0, self.health + (40 if "pot" in cook.owned(player) else STEW) / 100)
            gained = round((self.health - before) * 100)
        elif key == "bribe":
            # Loose gold goes first. It is the part that can still be lost.
            loose = min(self.gold, self.price(player))
            self.gold -= loose
            self.kept_gold -= self.price(player) - loose
        self.jobs.append(key)
        return gained

    # ------------------------------------------------------------ the wave

    def lineup(self):
        """(title, ((foe, what it is called), ...)) of the coming wave, before anybody was bribed."""
        title, *crew = self.rng("lineup").choice(LINEUPS[self.wave])
        return title, tuple(crew)

    def coming(self):
        title, crew = self.lineup()
        return title, crew[:-1] if "bribe" in self.jobs else crew

    def foes(self, factory, difficulty=1, owned=()):
        """The next wave. Returns its leader, whose fight holds everyone and the drum."""
        from Scripts import encounters as rules
        from Scripts.Classes.fight import Beat, Fight

        title, crew = self.lineup()
        share = rules.SHARES.get(len(crew), (1, 1, 1))
        rise = 1 + TOUGHER * (self.wave - 1)
        gold = win_gold(self.level) * PAY * RISE ** (self.wave - 1) / len(crew)
        foes = []
        for place, (name, called) in enumerate(self.coming()[1]):
            foe = rules._foe(rules.boss_row(name), self.level, factory, difficulty, share=share, title=called)
            health, attack = STRONG.get(name, (1, 1))
            foe.max_hp = max(1, round(foe.hp * HEALTH * rise * health))
            foe.hp = max(1, round(foe.max_hp * (1 - (20 if "spikes" in owned else FENCE) / 100))) if "fence" in self.jobs else foe.max_hp
            foe.attack = round(foe.attack * force(self.level, self.wave) * rise * attack, 2)
            foe.gold_reward, foe.xp_reward = round(gold), round(foe.xp_reward * (1.5 if name in STRONG else 1))
            foe.intent_index = place % len(foe.intent_cycle)
            foe.intent, foe.av = foe.intent_cycle[foe.intent_index], -18 * place
            foes.append(foe)
        fight = Fight(foes, title)
        fight.place = "Orc"
        if self.wave > FLAG and len(foes) > 1:
            fight.march()
        fight.beat = Beat(beat_of(self.wave), (2 if "skin" in owned else 1) if "drum" in self.jobs else 0)
        return foes[0]

    # ------------------------------------------------- what a battle asks

    word, length = "Wave", WAVES

    @property
    def stage(self):
        return self.wave - 1

    def warning(self):
        lost = f"You lose {self.gold:,} gold and {self.sticks} drumstick{'s' if self.sticks != 1 else ''}."
        return lost + (" The rest is safe behind the flag." if self.wave > FLAG else ""), super().warning()[1]

    def potions_for(self, player, kind="heal"):
        return min(potions.owned(player, kind), POTIONS - self.potions)

    def use_potion(self, player, kind="heal"):
        potions.add(player, kind, -1)
        self.potions += 1
        self.save()

    def sight(self):
        return Boons(attack=STONE) if "stone" in self.jobs else None

    def begin(self, player, fight):
        from Scripts.Classes.duel import OIL_TURNS

        self.fight = fight
        player.hp = max(1, round(player.total_hp * self.health))
        if "oil" in self.jobs:
            player.duel_state.marks_of(fight.foes[0]).oil = OIL_TURNS

    def fall(self):
        lost = self.gold, len(self.gear)
        self.gold = self.sticks = self.gems = 0
        self.gear = []
        return lost

    def carried_home(self, player):
        self.bank(player)
        return True

    def reward(self, gold):
        """A wave was held. It only counts once."""
        if self.fight is None or self.over:
            return False
        self.gold += max(0, int(gold))
        return True

    def settled(self, player, share):
        from Scripts.achievements import record_feat

        if self.fight is None:
            return
        fight, wave = self.fight, self.wave
        self.fight = None
        self.health, self.level = max(.01, min(1.0, share + REST / 100)), int(player.level)
        self.sticks += STICKS.get(wave, 1)
        self.gems += GEMS.get(wave, 0)
        if wave in GEMS:
            self.gear.append(self.find(wave))
        feats = {}
        if fight.beat is not None and fight.beat.now and fight.actor is None:
            feats["beat_wins"] = 1
        if wave == FLAG:
            feats["steppe_flags"] = 1
            self.raise_flag()
        if wave == WAVES:
            feats["steppe_won"] = 1
            self.over = True
        self.wave, self.jobs = wave + 1, []
        best = (getattr(player, "feats", None) or {}).get("steppe_best", 0)
        if wave > best:
            feats["steppe_best"] = wave - best
        if feats:
            record_feat(player, **feats)
        self.save()

    def onward(self):
        from Scripts.Screens.steppe import camp
        return camp

    def after_defeat(self):
        from Scripts.Screens.steppe import orc_steppe
        return orc_steppe

    # ------------------------------------------------------------ the loot

    def raise_flag(self):
        """Everything gathered so far is safe from now on."""
        self.kept_gold += self.gold
        self.kept_sticks += self.sticks
        self.kept_gems += self.gems
        self.kept_gear += self.gear
        self.gold = self.sticks = self.gems = 0
        self.gear = []

    def loot(self):
        """(gold, drumsticks, gems, gear) of everything carried."""
        return self.gold + self.kept_gold, self.sticks + self.kept_sticks, self.gems + self.kept_gems, [*self.kept_gear, *self.gear]

    def find(self, wave):
        """Equipment from the orcs' pile. The last wave has the better things."""
        from Scripts import wares

        rng = self.rng("gear")
        rarity = rng.choices(wares.ORDER, (.1, .45, .38, .07) if wave < WAVES else (0, .15, .6, .25))[0]
        category = rng.choice(wares.CATEGORIES)
        kind, name, story = rng.choice(FINDS[category])
        category, parts = shop.item_parts(category, kind, rarity, name, story, rng.choice(wares._traits()), self.level)
        return [category, list(parts)]

    def bank(self, player):
        """Hand everything over and end the run. Nothing changes when saving fails."""
        from Scripts import functions as api
        from Scripts.achievements import record_feat
        from Scripts.encounters import store_gear
        from Scripts.save_backups import backup_transaction

        gold, sticks, gems, gear = self.loot()
        path, created = _path(), []
        before = vars(player).copy()
        content = path.read_text(encoding="utf-8") if path.exists() else None
        try:
            with backup_transaction(api.PROJECT_ROOT):
                allocation = {}
                for category, parts in gear:
                    created.append(store_gear(api.PROJECT_ROOT, (category, tuple(parts)), getattr(api.setting, "backup_count", 3), allocation=allocation))
                player.money += gold
                player.gems += gems
                api.record_lifetime(player, battle_gold_earned=gold)
                record_feat(player, steppe_runs=1, **({"sticks": sticks} if sticks else {}))
                # The file goes first: a run must never be paid out twice.
                path.unlink(missing_ok=True)
                player.save()
        except OSError:
            vars(player).clear()
            vars(player).update(before)
            for item in created:
                item.unlink(missing_ok=True)
            if content is not None:
                path.write_text(content, encoding="utf-8")
            raise
        self.active = False


def paused():
    """The run that waits to be continued, or None. A damaged file is no run."""
    try:
        return Run.from_text(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
