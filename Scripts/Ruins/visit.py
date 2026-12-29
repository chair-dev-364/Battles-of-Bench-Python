"""One visit to the Elder Ruins: six doors, the machine that is being worked on, and the stars.

A visit is saved as JSON in ``Player/ruins.txt`` after every step. A machine is
built again from its seed, so only the moves are kept. Stars are paid the
moment a machine is solved, so leaving never costs anything.
"""
from functools import cached_property
import json
import random

from Scripts.Caves.trip import win_gold
from Scripts.Peak.dragon import between
from Scripts.Ruins import machines, relics
from Scripts.journeys import Journey

DOORS = 6
PAY, RISE, GEMS = 1.1, .22, 2  # gold of the first door in ordinary wins, its growth per door, and gems for all six
# Health and attack of a guardian by level.
FORCE = {1: (1.5, 3.2), 10: (1.5, 3.2), 25: (1.5, 3.9), 51: (1.5, 5.0),
         80: (1.5, 7.7), 99: (1.5, 10.1), 100: (1.5, 5.8)}
VERSION = 1
LONGEST = 400  # nobody makes this many moves on purpose


def _path():
    from Scripts.functions import PROJECT_ROOT
    return PROJECT_ROOT / "Player" / "ruins.txt"


class Visit(Journey):
    # done holds the stars of every door. log are the moves since the last fresh start; count includes the ones before.
    FIELDS = {"seed": int, "level": int, "done": list, "door": int, "log": list, "count": int, "hints": int, "whisper": bool, "swapped": int, "guard": str}
    word, length = "Door", DOORS

    def __init__(self, **state):
        for name, kind in self.FIELDS.items():
            setattr(self, name, state.get(name, kind()))
        self.active, self.news = False, ""

    # ------------------------------------------------------- start and save

    @classmethod
    def start(cls, player, seed=None):
        return cls(seed=random.randrange(1 << 40) if seed is None else seed, level=int(player.level), done=[0] * DOORS, door=-1, swapped=-1)

    def to_text(self):
        return json.dumps({"version": VERSION, **{name: getattr(self, name) for name in self.FIELDS}}, separators=(",", ":"))

    @classmethod
    def from_text(cls, text):
        """Read a saved visit. Raises ValueError when anything in it makes no sense."""
        try:
            state = json.loads(text)
            if not isinstance(state, dict) or state.pop("version", None) != VERSION or set(state) != set(cls.FIELDS):
                raise ValueError("not a visit")
            if any(type(state[name]) is not kind for name, kind in cls.FIELDS.items()):
                raise ValueError("not a visit")
            visit = cls(**state)
            fine = (
                visit.seed >= 0 and 1 <= visit.level <= 100 and len(visit.done) == DOORS and all(type(star) is int and 0 <= star <= 3 for star in visit.done)
                and -1 <= visit.door < DOORS and -1 <= visit.swapped < DOORS and visit.guard in ("", "fight", "won", "passed") and 0 <= visit.hints
                and len(visit.log) <= visit.count <= LONGEST and (visit.door >= 0 or not visit.count and not visit.hints)
                and (visit.door < 0 or not visit.done[visit.door] and visit.open_to(visit.door))
            )
            if not fine or visit.door >= 0 and any(type(move) is not int or move not in visit.machine.moves() for move in visit.log):
                raise ValueError("not a visit")
            return visit
        except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as error:
            raise ValueError("not a visit") from error

    def save(self):
        from Scripts.functions import write_file
        write_file(_path(), self.to_text())

    # ------------------------------------------------------------ the doors

    @cached_property
    def kinds(self):
        """What is behind each door. All four machines appear in every visit."""
        rng = random.Random(f"{self.seed}|doors")
        kinds = rng.sample(machines.KINDS, 4)
        return kinds + rng.sample([kind for kind in machines.KINDS if kind != kinds[-1]], 2)

    def kind(self, door):
        return machines.KINDS[(machines.KINDS.index(self.kinds[door]) + (door == self.swapped)) % 4]

    @property
    def guarded(self):
        """The door with the stone guardian."""
        return random.Random(f"{self.seed}|guard").randrange(2, DOORS)

    @property
    def solved(self):
        return sum(star > 0 for star in self.done)

    @property
    def over(self):
        return self.solved == DOORS

    def open_to(self, door):
        """Two doors are always open, so nobody has to be stuck."""
        return bool(self.done[door]) or door <= self.solved + 1

    def enter(self, door):
        if self.done[door] or not self.open_to(door):
            raise ValueError("this door is closed")
        if door != self.door:
            self.door, self.log, self.count, self.hints = door, [], 0, 0

    def swap(self, player, door):
        """Let the loose hinge change what is behind a door. Returns whether it did."""
        if "hinge" not in relics.owned(player) or self.swapped >= 0 or self.done[door] or not self.open_to(door):
            return False
        self.swapped = door
        if self.door == door:
            self.door, self.log, self.count, self.hints = -1, [], 0, 0
        return True

    # ---------------------------------------------------------- the machine

    @property
    def machine(self):
        return machines.build(self.kind(self.door), self.door, self.seed)

    def state(self, machine):
        state = machine.start
        for move in self.log:
            state = machine.after(state, move)
        return state

    def move(self, move):
        if self.count >= LONGEST:
            self.again()
            self.count = LONGEST - 1
        self.log.append(move)
        self.count += 1

    def undo(self):
        """Take the last move back. It gives the move back, too: a slip of the finger is no mistake."""
        if not self.log:
            return False
        self.log.pop()
        self.count -= 1
        return True

    def again(self):
        """Begin again. What was tried so far stays counted."""
        self.log = []

    def hint(self, player, machine):
        """The next right move. Returns (move, whether it was free)."""
        free = "whisper" in relics.owned(player) and not self.whisper
        if free:
            self.whisper = True
        else:
            self.hints += 1
        return machine.way(self.state(machine))[0], free

    def worth(self, machine):
        """The stars that solving it with the next moves would give right now."""
        return machine.stars(self.count, self.hints)

    def solve(self, player, machine):
        """Pay for a solved machine. Returns (stars, gold, gems). Nothing changes when saving fails."""
        from Scripts import functions as api
        from Scripts.achievements import record_feat
        from Scripts.save_backups import backup_transaction

        if self.door < 0 or not machine.solved(self.state(machine)):
            raise ValueError("it is not solved")
        stars, before, mine = self.worth(machine), vars(player).copy(), {name: getattr(self, name) for name in self.FIELDS}
        gold = round(win_gold(self.level) * PAY * (1 + RISE * self.door) * (1 + stars) / 4)
        path = _path()
        content = path.read_text(encoding="utf-8") if path.exists() else None
        try:
            with backup_transaction(api.PROJECT_ROOT):
                self.done = [stars if door == self.door else star for door, star in enumerate(self.done)]
                self.door, self.log, self.count, self.hints = -1, [], 0, 0
                gems = GEMS if self.over else 0
                # The file goes first: a door must never pay twice.
                self.save()
                player.money += gold
                player.gems = getattr(player, "gems", 0) + gems
                record_feat(player, ruin_stars=stars, machines=1, **({"perfect_rooms": 1} if stars == 3 else {}), **({"ruin_visits": 1} if self.over else {}))
                player.save()
        except OSError:
            vars(player).clear()
            vars(player).update(before)
            vars(self).update(mine)
            if content is not None:
                path.write_text(content, encoding="utf-8")
            raise
        return stars, gold, gems

    # --------------------------------------------------------- the guardian

    def foes(self, factory, difficulty=1):
        from Scripts import encounters as rules
        from Scripts.Classes.fight import Fight

        self.guard = "fight"
        foe = rules._foe(rules.boss_row("Stone Guardian"), self.level, factory, difficulty)
        health, attack = between(FORCE, self.level)
        foe.max_hp = foe.hp = max(1, round(foe.hp * health))
        foe.attack = round(foe.attack * attack, 2)
        fight = Fight([foe], "Stone Guardian")
        fight.place = "Ancient Dragon"
        return foe

    @property
    def stage(self):
        return self.guarded

    def warning(self):
        return "The guardian sits down again. It costs you nothing.", super().warning()[1]

    def carried_home(self, player):
        return False

    def settled(self, player, share):
        from Scripts.achievements import record_feat

        if self.guard != "fight":
            return
        self.guard = "won"
        prize = 2 if "chisel" in relics.owned(player) else 1
        record_feat(player, ruin_stars=prize, guardians=1)
        self.news = f"The guardian salutes, very slowly.  +{prize} star{'s' if prize > 1 else ''}"
        self.save()

    def onward(self):
        from Scripts.Screens.ruins import elder_ruins
        return elder_ruins

    def after_defeat(self):
        from Scripts.Screens.ruins import elder_ruins
        self.guard, self.news = "", "“You may try again,” says the guardian. That takes it a minute."
        return elder_ruins

    def step_out(self, player):
        self.after_defeat()
        self.news = "The guardian nods. It has seen worse decisions."
        from Scripts.Screens.ruins import elder_ruins
        return elder_ruins


def paused():
    """The visit that is still going on, or None. A damaged file is no visit."""
    try:
        visit = Visit.from_text(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    if visit.guard == "fight":
        visit.guard = ""
    return visit


def leave():
    """The next visit gets new doors."""
    _path().unlink(missing_ok=True)
