"""The quiet climb to the dragon: eight ledges, what each path costs in noise, and what is carried.

A climb is saved as JSON in ``Player/peak.txt`` after every step, so it can be
left alone anywhere. Closing the game during a fight starts that fight again.
Falling costs half of everything; going home from a resting ledge costs nothing.
"""
from dataclasses import dataclass
import json
import random

from Scripts import potions
from Scripts.Caves import gems as shop
from Scripts.Caves.gems import Trophy
from Scripts.Caves.trip import win_gold
from Scripts.Peak import dragon as beast
from Scripts.journeys import Journey

LEDGES, NEST = 8, 9
RESTS = (3, 6)
LOUDEST = 100
# What everything costs in noise.
FIGHT, ULTIMATE, GOAT, STONES, TIPTOE = 6, 3, 2, 12, 1
CRACK = (4, 14)
LULLABY, HEAL = 15, 25  # noise taken away, or percent of health, at a resting ledge
GEM_LEDGE, GEMS = 6, 3  # a gem waits on this ledge, and this many in the nest
QUIET = 20  # a summit below this is an achievement
POTIONS = 2
PAY, RISE = 1.0, 1.08  # gold of a fight, counted in ordinary wins, and its growth per ledge
HOARD, WISDOM = 10, 4  # what the dragon pays, in ordinary wins of gold and XP
DROP = 35  # percent chance of something unique after the first time
SCRAPE = 10  # percent of health that loose stones cost
BREATHER = 9  # percent of health that comes back on every new ledge
# Health and attack of the ordinary foes, and how they grow with every ledge.
HEALTH, TOUGHER = .55, .03
FORCE = {1: (1.0, 1.0), 10: (1.0, .85), 25: (1.0, .85), 51: (1.0, .95), 100: (1.0, 1.9)}
VERSION = 1

# On one ledge of each group somebody blocks the way: fight, or climb around them loudly.
BLOCKED = ((1, 2), (4, 5), (7, 8))
# (title, (foe, what it is called), ...) by the first ledge where they live.
LINEUPS = (
    (1, ("Ember Lizard", ("Ember Lizard", ""))),
    (1, ("Mountain Goat", ("Mountain Goat", ""))),
    (4, ("Two warm lizards", ("Ember Lizard", "Fizz"), ("Ember Lizard", "Sizzle"))),
    (4, ("Goat with a pet", ("Mountain Goat", ""), ("Ember Lizard", "Pet lizard"))),
    (6, ("Family of goats", ("Mountain Goat", "Bertha"), ("Mountain Goat", "Bertha's kid"))),
)


@dataclass(frozen=True)
class Answer:
    label: str
    noise: int
    told: str
    # Percent of health, gold in ordinary wins, potions, and whether there is a find.
    heal: int = 0
    gold: float = 0
    potion: int = 0
    find: bool = False


@dataclass(frozen=True)
class Scene:
    title: str
    story: str
    answers: tuple


SCENES = {
    "goat": Scene("Right of way", "A goat stands on the path and chews. It has all day. It has had all day since Tuesday.", (
        Answer("Wait until it is done", 3, "It takes an hour. The goat nods, and leaves."),
        Answer("Squeeze past", 6, "“MEEEH.” You find a coin purse in its beard.", gold=.8),
        Answer("Give it your sandwich", 0, "It eats the sandwich, the paper, and a little of your sleeve.", heal=-6),
    )),
    "bell": Scene("The doorbell", "Somebody put a doorbell on the mountain. Below it hangs a note: “Please don't.”", (
        Answer("Don't", 2, "You feel very grown up."),
        Answer("Ring it", 13, "DING DONG. A basket comes down on a rope. Nobody asks who you are.", find=True),
        Answer("Unscrew it very slowly", 4, "It is solid brass. It is yours now.", gold=.9),
    )),
    "socks": Scene("Laundry day", "Four enormous socks hang on a line across the path. They are still warm. They are very, very warm.", (
        Answer("Duck under them", 3, "You will never talk about the smell."),
        Answer("Put one on", 5, "It fits all of you. You climb a while in a sock, and feel wonderful.", heal=18),
        Answer("Pull the line down", 10, "The clothes pegs were silver. Of course they were.", gold=1.5),
    )),
    "echo": Scene("A slow echo", "“...ello? ...ello?” The echo of the last visitor is not finished yet. That was in spring.", (
        Answer("Tiptoe through it", 2, "You walk between two “ello”s."),
        Answer("Answer it", 9, "“HELLO!” It is so happy that it tells you where the last visitor lost their bag.", gold=.6, potion=1),
        Answer("Shush it", 5, "“...shhh? ...shhh?” It will keep doing that. It was sitting on a potion.", potion=1),
    )),
    "dream": Scene("Talking in its sleep", "The snoring stops. “Five more centuries, mum,” says the mountain.", (
        Answer("“All right, dear.”", -4, "“...thanks, mum.” The snoring goes on, deeper than before."),
        Answer("Hold your breath", 0, "You hold it for so long that you see small stars.", heal=-8),
        Answer("Search its pockets", 7, "The mountain has pockets. You do not think about that.", gold=1.2),
    )),
    "snow": Scene("One small snowflake", "A snowflake sits on the edge. Below it is a very large slope. A sign says: “It is thinking about it.”", (
        Answer("Talk it out of it", 3, "You talk about spring. It melts, a little moved."),
        Answer("Let it happen", 11, "The avalanche uncovers a sledge, a hat, and somebody's savings.", gold=1.0, find=True),
        Answer("Sit down beside it", 4, "It is nice to sit. You both look at the view.", heal=10),
    )),
}
FINDS = {
    "Weapons": (("axe", "Ice Axe, Slightly Warm", "It was an ice axe for a very short time."), ("sword", "Toasting Fork", "Reach: one dragon."), ("spear", "Summit Flagpole", "The flag gave up on the third ledge."),
                ("bow", "Bow of Thin Air", "The air up here is thin. The bow is fine.")),
    "Bodywear": (("bodywear", "Climber's Second Coat", "The first one is still up there."), ("bodywear", "Fireplace Apron", "Do not ask how close the fireplace was."), ("bodywear", "Goat-Tested Vest", "The goat gave it two stars.")),
    "Helmets": (("helmet", "Helmet With a Lamp", "The lamp is also a lizard."), ("helmet", "Woolly Helmet", "Knitted from steel wool. It itches."), ("helmet", "Bucket, Upside Down", "Rain-proof. Mostly soup-proof.")),
}
NEST_GEAR = (
    Trophy("Dragon Head", "Weapons", "toothpick", "Dragon Toothpick", "First Bite", "Used once. Rinsed never."),
    Trophy("Dragon Head", "Bodywear", "mitts", "Oven Mitts, Full Body", "Hot Potato", "For a cake nobody has been told about."),
    Trophy("Dragon Head", "Helmets", "nightcap", "Night Cap", "Early Night", "The bobble alone is the size of a chicken."),
)


@dataclass(frozen=True)
class Path:
    """One way on from a ledge."""
    kind: str
    icon: str
    name: str
    text: str
    noise: int
    # How good a crack is, from 0 to 1.
    worth: float = 0


def _path():
    from Scripts.functions import PROJECT_ROOT
    return PROJECT_ROOT / "Player" / "peak.txt"


def _feats(player):
    return getattr(player, "feats", None) or {}


def _fair(gear):
    return all(category in ("Weapons", "Bodywear", "Helmets") and all(isinstance(part, str) and ";;" not in part and "\n" not in part for part in parts)
               and len(parts) == (13 if category == "Weapons" else 9) for category, parts in gear)


class Climb(Journey):
    # What the file holds. spot is what is going on: nothing, "fight", "dragon" or "scene:" and its name.
    FIELDS = {"seed": int, "ledge": int, "level": int, "health": float, "noise": int, "potions": int, "gold": int, "gems": int, "gear": list,
              "spot": str, "seen": list, "over": bool}

    def __init__(self, **state):
        for name, kind in self.FIELDS.items():
            setattr(self, name, state.get(name, kind()))
        self.fight, self.state, self.shouts = None, None, 0
        self.active, self.news = True, ""

    # ------------------------------------------------------- start and save

    @classmethod
    def start(cls, player, seed=None):
        return cls(seed=random.randrange(1 << 40) if seed is None else seed, ledge=1, level=int(player.level), health=1.0)

    def to_text(self):
        return json.dumps({"version": VERSION, **{name: getattr(self, name) for name in self.FIELDS}}, separators=(",", ":"))

    @classmethod
    def from_text(cls, text):
        """Read a saved climb. Raises ValueError when anything in it makes no sense."""
        try:
            state = json.loads(text)
            if not isinstance(state, dict) or state.pop("version", None) != VERSION or set(state) != set(cls.FIELDS):
                raise ValueError("not a climb")
            for name, kind in cls.FIELDS.items():
                value = state[name]
                if kind is float and type(value) is int:
                    value = state[name] = float(value)
                if type(value) is not kind or kind is int and value < 0:
                    raise ValueError(name)
            climb = cls(**state)
            spot = climb.spot
            fine = (
                1 <= climb.ledge <= NEST and 1 <= climb.level <= 100 and 0 < climb.health <= 1 and climb.noise <= LOUDEST and climb.potions <= POTIONS
                and (spot in ("", "fight", "dragon") or spot.startswith("scene:") and spot[6:] in SCENES)
                and not (climb.over and spot) and set(climb.seen) <= set(SCENES) and _fair(climb.gear)
            )
            if not fine:
                raise ValueError("not a climb")
            return climb
        except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as error:
            raise ValueError("not a climb") from error

    def save(self):
        from Scripts.functions import write_file
        write_file(_path(), self.to_text())

    def rng(self, *words):
        return random.Random("|".join(map(str, (self.seed, self.ledge, *words))))

    # ------------------------------------------------------------ the paths

    @property
    def resting(self):
        return self.ledge in RESTS and not self.spot

    def blocked(self):
        """Whether somebody stands in the only easy way on."""
        plan = random.Random(f"{self.seed}|blocked")
        return self.ledge in [plan.choice(group) for group in BLOCKED]

    def lineup(self):
        """(title, ((foe, what it is called), ...)) of the foes on this ledge."""
        title, *crew = self.rng("lineup").choice([crew for first, crew in LINEUPS if first <= self.ledge and (len(crew) > 2 or self.ledge < 6)])
        return title, tuple(crew)

    def paths(self):
        """The two or three ways on. The same ledge always offers the same ones."""
        if self.ledge >= NEST or self.resting:
            return []
        rng, title = self.rng("paths"), self.lineup()[0]
        goats = any(name == "Mountain Goat" for name, _ in self.lineup()[1])
        noise = rng.randint(*CRACK)
        worth = (noise - CRACK[0]) / (CRACK[1] - CRACK[0])
        found = "a little gold" if worth < .35 else "a good amount of gold" if worth < .75 else "gold, and a piece of gear"
        ways = {
            "fight": Path("fight", "⚔", title, f"Fight for gold and XP. Every ultimate adds {ULTIMATE} noise" + (f", every hit of a goat {GOAT}." if goats else "."), FIGHT),
            "stones": Path("stones", "▲", "Loose stones", f"Steep, wobbly, and quick. You skip a whole ledge, for {SCRAPE}% health.", STONES),
            "crack": Path("crack", "◆", "Treasure crack", f"Reach in and take {found}.", noise, worth),
            "tiptoe": Path("tiptoe", "☾", "Tiptoe", "Nothing happens, and nobody hears it.", TIPTOE),
        }
        left = [name for name in SCENES if name not in self.seen]
        if left:
            scene = rng.choice(left)
            ways["scene"] = Path(f"scene:{scene}", "?", SCENES[scene].title, "Something is in the way. You decide how loud it gets.", 0)
        if self.blocked():
            return [ways["fight"], ways["stones"]]
        # Somebody always wants to fight. The rest depends on the mountain.
        chances = {"stones": 1.5, "crack": 4, "tiptoe": 1.6, "scene": 3}
        names, count = ["fight"], rng.choice((2, 3, 3))
        while len(names) < count:
            rest = [name for name in ways if name not in names]
            names.append(rng.choices(rest, [chances[name] for name in rest])[0])
        rng.shuffle(names)
        return [ways[name] for name in names]

    def louder(self, noise):
        self.noise = max(0, min(LOUDEST, self.noise + noise))

    @property
    def heard(self):
        """The noise including what the running fight has added so far."""
        return min(LOUDEST, self.noise + self._fuss())

    def _fuss(self):
        if self.fight is None or self.spot != "fight":
            return 0
        return self.shouts * GOAT + (getattr(self.state, "ultimates", 0) if self.state is not None else 0) * ULTIMATE

    def _climb_on(self, ledges=1):
        before, self.ledge, self.spot = self.ledge, min(NEST, self.ledge + ledges), ""
        self.health = min(1.0, self.health + BREATHER / 100)
        if before < GEM_LEDGE <= self.ledge:
            self.gems += 1
        self._listen()

    def _listen(self):
        """At a hundred the dragon does not wait in its nest."""
        if self.noise >= LOUDEST and not self.over:
            self.spot = "dragon"

    def take(self, path):
        """Go one way. Returns (words, notes) about what happened, or nothing when something begins there."""
        if path not in self.paths() or self.spot or self.over:
            raise ValueError("there is no such path")
        self.louder(path.noise)
        if path.kind == "fight" or path.kind.startswith("scene:"):
            self.spot = path.kind
            self._listen()
            return "", ()
        words, notes = {"stones": "Clack. Clack. Clackclackclack. You are up, and so is the noise.", "tiptoe": "Heel, toe, heel, toe. The mountain keeps snoring.",
                        "crack": "Your arm just fits. Something in there was glad to be found."}[path.kind], []
        if path.kind == "crack":
            notes = self._gather(.5 + 1.5 * path.worth, path.worth >= .75)
        if path.kind == "stones":
            # No time to breathe on the way, either.
            self.health = max(.05, self.health - (SCRAPE + BREATHER) / 100)
            notes = [f"-{SCRAPE}% health"]
        self._climb_on(2 if path.kind == "stones" else 1)
        return words, tuple(notes)

    def _gather(self, wins, find=False):
        gold, notes = round(win_gold(self.level) * wins), []
        if gold:
            self.gold += gold
            notes.append(f"+{gold:,} gold")
        if find:
            self.gear.append(self.find("ledge"))
            notes.append("A piece of gear")
        return notes

    def answer(self, index):
        """Answer the scene on this ledge. Returns (words, notes)."""
        if not self.spot.startswith("scene:"):
            raise ValueError("nobody asked")
        name = self.spot[6:]
        reply = SCENES[name].answers[index]
        self.seen.append(name)
        self.louder(reply.noise)
        notes = self._gather(reply.gold, reply.find)
        before = self.health
        self.health = max(.05, min(1.0, self.health + reply.heal / 100))
        if reply.heal:
            change = round((self.health - before) * 100)
            notes.append(f"{'+' if change >= 0 else '-'}{abs(change)}% health")
        if reply.potion:
            # A potion found on the way is one that does not come out of the hero's own bag.
            self.potions = max(0, self.potions - reply.potion)
            notes.append("One more potion can be used on this climb")
        self._climb_on()
        return reply.told, tuple(notes)

    def rest(self, how):
        """Spend a resting ledge: "heal" or "hum". Returns words about it."""
        if not self.resting or how not in ("heal", "hum"):
            raise ValueError("no time to rest")
        if how == "heal":
            before = self.health
            self.health = min(1.0, self.health + HEAL / 100)
            words = f"You sit down. Only on a stone, but still.  +{round((self.health - before) * 100)}% health"
        else:
            before = self.noise
            self.louder(-LULLABY)
            words = f"You hum. The mountain hums back, and sleeps deeper.  -{before - self.noise} noise"
        self._climb_on()
        return words

    # ----------------------------------------------------------- the fights

    def foes(self, factory, difficulty=1):
        """Whoever waits here: the foes of the ledge, or the dragon."""
        from Scripts import encounters as rules
        from Scripts.Classes.fight import Fight

        if self.spot == "dragon" or self.ledge >= NEST:
            self.spot = "dragon"
            wins = win_gold(self.level)
            return beast.dragon(self.level, factory, difficulty, self.noise, (wins * HOARD, (12 + self.level * 3) * WISDOM), self.rng("mood").uniform(-1, 1))
        title, crew = self.lineup()
        share, rise = rules.SHARES.get(len(crew), (1, 1, 1)), 1 + TOUGHER * (self.ledge - 1)
        health, attack = beast.between(FORCE, self.level)
        foes = []
        for place, (name, called) in enumerate(crew):
            foe = rules._foe(rules.boss_row(name), self.level, factory, difficulty, share=share, title=called)
            foe.max_hp = foe.hp = max(1, round(foe.hp * HEALTH * health * rise))
            foe.attack = round(foe.attack * attack * rise, 2)
            foe.gold_reward = round(win_gold(self.level) * PAY * RISE ** (self.ledge - 1) / len(crew))
            foe.intent_index = place % len(foe.intent_cycle)
            foe.intent, foe.av = foe.intent_cycle[foe.intent_index], -18 * place
            foes.append(foe)
        fight = Fight(foes, title)
        fight.place = "Dragon"
        return foes[0]

    # ------------------------------------------------- what a battle asks

    word, length = "Noise", NEST

    @property
    def stage(self):
        return self.ledge - 1

    def counted(self):
        return str(self.heard)

    def announced(self):
        if self.spot != "dragon" and self.ledge < NEST:
            return f"Ledge {self.ledge} of {LEDGES}"
        naps = beast.naps(self.noise)
        return f"It sleeps for {naps} more turn{'s' if naps != 1 else ''}" if naps else "It is very much awake"

    def warning(self):
        return "Falling costs half of everything you carry.", super().warning()[1]

    def potions_for(self, player, kind="heal"):
        return min(potions.owned(player, kind), POTIONS - self.potions)

    def use_potion(self, player, kind="heal"):
        potions.add(player, kind, -1)
        self.potions += 1
        self.save()

    def begin(self, player, fight):
        self.fight, self.state, self.shouts = fight, player.duel_state, 0
        player.hp = max(1, round(player.total_hp * self.health))
        if fight.body is not None:
            fight.body.begin(player)
            self.state.ultimate = max(self.state.ultimate, beast.pulse(self.noise))

    def turn(self, player):
        if self.fight is not None and self.fight.body is not None:
            self.fight.body.turn()

    def hit(self, player, foe, damage):
        self.shouts += foe.name == "Mountain Goat"

    def fall(self):
        """Half of everything stays on the mountain."""
        gold, gear = self.gold - self.gold // 2, len(self.gear) // 2
        self.gold -= gold
        self.gems -= (self.gems + 1) // 2
        self.gear = self.gear[:len(self.gear) - gear]
        return gold, gear

    def carried_home(self, player):
        self.bank(player)
        return True

    def reward(self, gold):
        if self.fight is None or self.over:
            return False
        self.gold += max(0, int(gold))
        return True

    def settled(self, player, share):
        """A fight was won. The noise it made stays."""
        from Scripts.achievements import record_feat

        if self.fight is None:
            return
        fuss, big = self._fuss(), self.spot == "dragon"
        self.fight, self.state = None, None
        self.health, self.level = max(.01, min(1.0, share)), int(player.level)
        self.louder(fuss)
        if big:
            first = not _feats(player).get("dragon_wins")
            self.over, self.spot = True, ""
            self.gems += GEMS
            self.gear.append(self.prize(first))
            quiet = self.ledge >= NEST and self.noise < QUIET
            record_feat(player, dragon_wins=1, **({"quiet_peaks": 1} if quiet else {}))
        else:
            self._climb_on()
        self.save()

    def onward(self):
        from Scripts.Screens.peak import ledge
        return ledge

    def after_defeat(self):
        from Scripts.Screens.peak import dragon_peak
        return dragon_peak

    # ------------------------------------------------------------ the loot

    def loot(self):
        """(gold, gems, gear) of everything carried."""
        return self.gold, self.gems, self.gear

    def find(self, *words):
        """Something other climbers left behind."""
        from Scripts import wares

        rng = self.rng("gear", *words)
        rarity = rng.choices(wares.ORDER, (.05, .4, .42, .13))[0]
        category = rng.choice(wares.CATEGORIES)
        kind, name, story = rng.choice(FINDS[category])
        category, parts = shop.item_parts(category, kind, rarity, name, story, rng.choice(wares._traits()), self.level)
        return [category, list(parts)]

    def prize(self, first):
        """What the dragon gives away. The first time it is always one of its own things."""
        rng = self.rng("nest")
        if first or rng.random() * 100 < DROP:
            category, parts = shop.trophy_parts(rng.choice(NEST_GEAR), self.level)
            return [category, list(parts)]
        return self.find("nest")

    def bank(self, player):
        """Hand everything over and end the climb. Nothing changes when saving fails."""
        from Scripts import functions as api
        from Scripts.achievements import record_feat
        from Scripts.encounters import store_gear
        from Scripts.save_backups import backup_transaction

        path, created = _path(), []
        before = vars(player).copy()
        content = path.read_text(encoding="utf-8") if path.exists() else None
        try:
            with backup_transaction(api.PROJECT_ROOT):
                allocation = {}
                for category, parts in self.gear:
                    created.append(store_gear(api.PROJECT_ROOT, (category, tuple(parts)), getattr(api.setting, "backup_count", 3), allocation=allocation))
                player.money += self.gold
                player.gems = getattr(player, "gems", 0) + self.gems
                api.record_lifetime(player, battle_gold_earned=self.gold)
                best = _feats(player).get("peak_best", 0)
                record_feat(player, peak_climbs=1, **({"peak_best": self.ledge - best} if self.ledge > best else {}))
                # The file goes first: a climb must never be paid out twice.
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
    """The climb that waits to be continued, or None. A damaged file is no climb."""
    try:
        return Climb.from_text(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
