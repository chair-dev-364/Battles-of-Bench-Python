"""The duel at the Black Keep: vows, equal strength, rewards and verses. No screen code."""
from dataclasses import dataclass
import math
import random

from Scripts import daily, encounters as rules
from Scripts.Classes.companions import HELPERS
from Scripts.Classes.duel import DuelState
from Scripts.Classes.sparring import bout
from Scripts.journeys import Journey

QUIET, PAINFUL = 25, 35  # percent more reward for each vow of a kind
PAY = 1.5  # an ordinary win, before any vow
BRAVE = 5  # vows that earn a gem, a few times a day
POISON = 2  # percent of health per turn
# How the knight takes the hero's measure: how many usual turns he lasts, and how
# hard he hits by the number of vows, compared to an even fight.
TURNS = 9.5
EASE = {0: .89, 3: .98, 8: 1.11}
FORM = .12  # some evenings he slept badly, some evenings well
BOUTS, STEPS = 6, 7
PACE = .92  # his speed, compared to the hero's


@dataclass(frozen=True)
class Vow:
    icon: str
    name: str
    text: str
    pay: int


VOWS = {
    "guard": Vow("◇", "No guarding", "You never raise your guard.", QUIET),
    "ult": Vow("✦", "No ultimate", "Your strongest move stays at home.", QUIET),
    "crit": Vow("✶", "No critical hits", "None of your blows is ever critical.", QUIET),
    "again": Vow("↺", "No repeats", "Never the same move twice in a row.", QUIET),
    "half": Vow("♥", "Half a heart", "You begin with half of your health.", PAINFUL),
    "first": Vow("➟", "After you", "He has the first move.", PAINFUL),
    "heavy": Vow("✹", "No holding back", "Each of his hits is a heavy one, and he is not stopped twice in a row.", PAINFUL),
    "poison": Vow("●", "Bad mushrooms", "You lose 2% health every turn, but never the last point.", PAINFUL),
}

# He speaks one line per turn. Two lines rhyme. Mostly.
VERSES = {
    "guard": (("My shield is up, my stance is wide,", "I have a little tea inside."), ("Knock all you like upon this plate,", "It is polite. It makes you wait."),
              ("Behind this shield I hum a tune.", "I practise it from noon to noon.")),
    "heavy": (("I raise my sword, I count to three,", "I only got to two. Oh me."), ("Now comes a blow of dreadful weight.", "I wrote it down. It took till eight."),
              ("The sky grows dark, the ravens call,", "I own one raven. He is small.")),
    "strike": (("A gentle cut, a modest poke,", "I spent all winter on this joke."), ("My blade is long, my verse is longer,", "Together they are slightly stronger."),
               ("Have at thee, guest, and mind the floor.", "I waxed it, and the time before."), ("A hundred years I trained this arm.", "The other one has all the charm.")),
}
UNARMED = ("Farewell, my armour, plate by plate!", "It never fit. It's getting late.")
STAGGERED = ("You broke my rhythm and my rhyme.", "I had it right the second time.")


def sworn_pay(vows):
    """What the reward is multiplied with."""
    return 1 + sum(VOWS[key].pay for key in vows) / 100


def kept(player):
    """The vows this player has ever kept. Each of them lights a candle."""
    feats = getattr(player, "feats", None) or {}
    return {key for key in VOWS if feats.get(f"vow:{key}")}


def usual_turn(player, foe):
    """Damage of an average turn against the knight, from the hero's own numbers."""
    state = DuelState(player)
    mixed = .5 * state.power("attack") + .33 * state.power("skill") + .17 * state.power("ult") * (state.arrows / 5 if state.kind == "ranger" else 1)
    critical = 1 + min(100, max(0, state.chance(player, "attack"))) / 100 * getattr(player, "crit_damage", 0) / 100
    return player.total_dmg * mixed / 100 * critical * (1 - foe.defense / 100)


def swear(player, foe, vows):
    """Bind both fighters to the vows."""
    player.duel_state.vows = frozenset(vows)
    player.hp = max(1, player.total_hp // 2) if "half" in vows else player.total_hp
    if "first" in vows:
        player.av, foe.av = 0, 100


def sicken(player, vows):
    """What bad mushrooms do at the start of a turn. They never take the last point."""
    if "poison" in vows:
        player.hp = max(min(1, player.hp), player.hp - max(1, round(player.total_hp * POISON / 100)))


def _fair_attack(player, foe, vows):
    """The attack that makes it an even fight for a sensible hero who swore the vows."""
    def spare(attack):
        foe.attack, left = attack, 0
        for seed in range(BOUTS):
            mine, his, _ = bout(player, foe, random.Random(seed).random, prepare=lambda hero, other: swear(hero, other, vows), turn=lambda hero: sicken(hero, vows))
            left += mine - his
        return left / BOUTS

    softened = (1 - max(0, min(75, float(player.total_def))) / 100) * getattr(player, "damage_taken_multiplier", 1)
    plain = player.total_hp / max(.05, softened)
    low, high = plain / 60, plain / 1.5
    for _ in range(STEPS):
        middle = math.sqrt(low * high)
        low, high = (middle, high) if spare(middle) > 0 else (low, middle)
    return math.sqrt(low * high)


def ease(count):
    """How hard he hits after a number of vows."""
    steps = sorted(EASE)
    upper = next(step for step in steps if step >= count)
    lower = max(step for step in steps if step <= count)
    part = (count - lower) / (upper - lower) if upper > lower else 0
    return EASE[lower] * (1 - part) + EASE[upper] * part


def measure(player, foe, vows=(), form=0.0):
    """Make the knight as strong as the hero in front of him, vows included.

    He fights a few quick bouts in his head. form is his mood, from -1 to 1.
    """
    foe.max_hp = foe.hp = max(4, round(usual_turn(player, foe) * TURNS))
    foe.speed = round(player.speed * PACE, 1)
    relief = .925 if not vows and player.level < 100 else ease(len(vows))
    foe.attack = max(1, round(_fair_attack(player, foe, vows) * relief * (1 + FORM * form), 2))


class Duel(Journey):
    """One duel. Nothing in it can cost gold, and nothing of it is saved before it is won."""
    word, way_out, question = "Vows", "Yield", "Yield to the knight?"
    active = False  # Rewards go straight to the player.

    def __init__(self, vows=(), day=0):
        self.vows, self.day = frozenset(vows), day
        self.verse, self.speech, self.news = (), "", ()
        self.foe = None

    def counted(self):
        return str(len(self.vows))

    def announced(self):
        count = len(self.vows)
        return f"{count} vow{'s' if count != 1 else ''}" if count else "No vows"

    def warning(self):
        return "It costs you nothing.", "He will write a poem about it."

    def potions_for(self, player, kind="heal"):
        return 0

    def gift(self, gift):
        """The shark and the pigeons may watch."""
        return "" if gift in HELPERS else gift

    def opponent(self, player, factory):
        """The knight before he takes the hero's measure."""
        from Scripts.Classes.fight import Fight

        foe = rules._foe(rules.boss_row("Dark Knight"), player.level, factory, 1, title="Black Knight")
        more = PAY * sworn_pay(self.vows)
        foe.gold_reward, foe.xp_reward = round(foe.gold_reward * more), round(foe.xp_reward * more)
        if "heavy" in self.vows:
            foe.stubborn = True
            foe.intent_cycle = rules.harden(foe.intent_cycle)
        Fight([foe])
        return foe

    def begin(self, player, fight):
        self.foe = fight.foes[0]
        measure(player, self.foe, self.vows, random.uniform(-1, 1))
        swear(player, self.foe, self.vows)
        self.speech = "Good evening, guest. Or is it morn?"

    def turn(self, player):
        sicken(player, self.vows)
        self.recite()

    def recite(self):
        """Say the next line. A new pair begins when the last one is finished."""
        foe, turn = self.foe, getattr(self.foe, "actions_taken", 0)
        if len(self.verse) > 1:
            self.verse = self.verse[1:]
        elif getattr(foe, "phase", 0) and not getattr(foe, "undressed", False):
            foe.undressed, self.verse = True, UNARMED
        elif getattr(foe, "shaken", False):
            self.verse = STAGGERED
        else:
            pairs = VERSES.get(getattr(foe, "intent", "strike"), VERSES["strike"])
            self.verse = pairs[turn % len(pairs)]
        self.speech = self.verse[0]

    def step_out(self, player):
        from Scripts.Screens.keep import black_keep

        self.news = ("yielded",)
        return black_keep

    def after_defeat(self):
        from Scripts.Screens.keep import black_keep

        self.news = ("lost",)
        return black_keep

    def onward(self):
        from Scripts.Screens.keep import black_keep
        return black_keep

    def settled(self, player, share):
        """Light the candles of every vow that was kept, and hand over the gems."""
        from Scripts.achievements import record_feat

        fresh = [key for key in VOWS if key in self.vows and key not in kept(player)]
        gems = len(fresh)
        feats = {f"vow:{key}": 1 for key in self.vows}
        brave = len(self.vows) >= BRAVE and daily.left(player, "keep", self.day) > 0
        gems += brave
        player.gems = getattr(player, "gems", 0) + gems
        best = (getattr(player, "feats", None) or {}).get("keep_vows", 0)
        record_feat(player, keep_wins=1, **feats, **({"keep_vows": len(self.vows) - best} if len(self.vows) > best else {}))
        if brave:
            player.feats = daily.spent(player, "keep", self.day)
        self.news = ("won", tuple(fresh), brave, gems)


def verse_lines():
    """Every line he can say, for tests."""
    return [line for pairs in VERSES.values() for pair in pairs for line in pair] + [*UNARMED, *STAGGERED]
