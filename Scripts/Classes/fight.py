"""Who takes part in a fight, who acts next, and which foe is being fought.

A ``Fight`` holds every foe of one encounter. ``functions.enemy`` stays the foe
that is aimed at, and ``fight_of`` finds its companions from there.
"""
from Scripts import potions

SPLASH = 60  # percent of an ultimate that reaches the foes beside its target
BEAT_POWER = 50  # percent that a blow on the beat hits harder
HURRY, QUICKEST = 2, 3  # turns a Drummer takes off the wait, and the shortest wait there is


class Beat:
    """A war drum behind the fight. It falls on every so many turns, whoever has them."""

    def __init__(self, every, skip=0):
        self.every, self.skip = every, skip
        # Turns since the last beat, and whether the running turn is on one.
        self.count, self.now = 0, False

    def wait(self, foes):
        """Turns from one beat to the next. A living Drummer shortens it."""
        hurry = HURRY if any(getattr(foe, "personality", "") == "Drummer" for foe in foes) else 0
        return max(min(self.every, QUICKEST), self.every - hurry)

    def step(self, foes):
        """A new turn begins. Returns whether the drum falls on it."""
        self.now = self.count + 1 >= self.wait(foes)
        self.count = 0 if self.now else self.count + 1
        if self.now and self.skip:
            self.skip, self.now = self.skip - 1, False
        return self.now

    def ahead(self, foes, turns):
        """Which of the coming turns the drum falls on, without changing anything."""
        copy = Beat(self.every, self.skip)
        copy.count = self.count
        return [copy.step(foes) for _ in range(turns)]


class Fight:
    def __init__(self, foes, name=""):
        self.foes = list(foes)
        self.name = name or title(self.foes[0])
        # The foe whose turn it is.
        self.actor = None
        # The ids of foes that already left the arena after losing.
        self.gone = set()
        # Whether they strike one after another, see march.
        self.together = False
        # The war drum of the orc camp. Everywhere else there is none.
        self.beat = None
        # What the ground of a cave region does, see Caves.regions. Everywhere else it does nothing.
        self.ground = None
        # Foes that come in once everybody here has fallen.
        self.waiting = []
        # What holds several foes together as one creature, see Peak.dragon. Mostly nothing does.
        self.body = None
        for foe in self.foes:
            foe.fight = self

    @property
    def alive(self):
        return [foe for foe in self.foes if foe.hp > 0]

    @property
    def crowded(self):
        return len(self.foes) > 1

    def march(self):
        """Make everybody equally fast and ready, so their turns follow each other.

        Pushing one of them back breaks the row.
        """
        pace = round(sum(foe.speed for foe in self.foes) / len(self.foes), 1)
        for foe in self.foes:
            foe.speed, foe.av = pace, 0
        self.together = self.crowded

    def relieve(self):
        """Let the next foe in, once nobody is left standing. Returns it, or None."""
        if self.alive or not self.waiting:
            return None
        foe = self.waiting.pop(0)
        self.join(foe)
        foe.av = 0
        return foe

    def others(self, enemy):
        return [foe for foe in self.alive if foe is not enemy]

    def join(self, foe):
        foe.fight = self
        self.foes.append(foe)

    def after(self, enemy, step=1):
        """The next living foe to aim at, going round."""
        order = [foe for foe in self.foes if foe.hp > 0 or foe is enemy]
        if not self.alive:
            return enemy
        index = order.index(enemy)
        while True:
            index = (index + step) % len(order)
            if order[index].hp > 0:
                return order[index]

    def total(self, field):
        """The sum of a value over every foe, such as hp or gold_reward."""
        return sum(getattr(foe, field, 0) for foe in self.foes)


def title(enemy):
    """What a foe is called on screen. Its name also picks its picture."""
    return getattr(enemy, "title", "") or getattr(enemy, "name", "")


def fight_of(enemy):
    """The fight an enemy belongs to. A lone enemy is a fight of one."""
    fight = getattr(enemy, "fight", None)
    return fight if fight is not None and enemy in fight.foes else Fight([enemy])


def on_beat(enemy, actor=None):
    """Whether the drum falls on the running turn, and the turn is the actor's. None is the hero."""
    fight = fight_of(enemy)
    return fight.beat is not None and fight.beat.now and fight.actor is actor


def cover_of(enemy):
    """The Shieldbearer who catches half of what is meant for this foe, or None."""
    fight = fight_of(enemy)
    return None if not fight.crowded else next((foe for foe in fight.others(enemy) if getattr(foe, "personality", "") == "Shieldbearer"), None)


def meets_beat(player, enemy, state=None):
    """Whether the next turn of a foe will be on the beat."""
    fight = fight_of(enemy)
    if fight.beat is None:
        return False
    if fight.actor is enemy:
        return fight.beat.now
    order, turns = forecast(player, fight.alive, state, 12), fight.beat.ahead(fight.alive, 12)
    return next((beat for foe, beat in zip(order, turns) if foe is enemy), False)


def advance(gauges, speeds):
    """Fill every gauge until one reaches 100. Returns who acts and the new gauges.

    On a tie the earlier one goes first, so the hero comes before the foes.
    """
    waits = [max(0, (100 - gauge) / max(1, speed)) for gauge, speed in zip(gauges, speeds)]
    elapsed = min(waits)
    first = next(index for index, wait in enumerate(waits) if wait <= elapsed + 1e-10)
    return first, [gauge + elapsed * max(1, speed) - 100 * (index == first) for index, (gauge, speed) in enumerate(zip(gauges, speeds))]


def _hero_speed(player, turns=0):
    """The hero's speed now, or some of their turns later, when potions wear off."""
    slow = .85 if getattr(player, "potion_slow", 0) > turns else 1
    return getattr(player, "speed", 100) * slow * potions.pace(player, turns)


def speeds(player, foes, state=None, turns=0):
    """The hero's speed, then the speed of every foe, with everything that slows them."""
    pace = [_hero_speed(player, turns), *(getattr(foe, "speed", 100) * (1 - (state.marks_of(foe).dizzy if state else 0) / 100) for foe in foes)]
    ground = getattr(getattr(foes[0], "fight", None), "ground", None) if foes else None
    return pace if ground is None else [ground.wade(speed) for speed in pace]


def next_turn(player, foes, state=None):
    """Move time forward to the next turn. Returns the foe that acts, or None for the hero."""
    first, gauges = advance([player.av, *(foe.av for foe in foes)], speeds(player, foes, state))
    player.av = gauges[0]
    for foe, gauge in zip(foes, gauges[1:]):
        foe.av = gauge
    return foes[first - 1] if first else None


def forecast(player, foes, state=None, count=6):
    """Who acts in the coming turns, without changing anything. None is the hero."""
    gauges = [getattr(player, "av", 0), *(getattr(foe, "av", 0) for foe in foes)]
    pace, order, turns = speeds(player, foes, state), [], 0
    changing = getattr(player, "potion_slow", 0) or potions.active(player, "haste")
    for _ in range(count):
        first, gauges = advance(gauges, pace)
        order.append(foes[first - 1] if first else None)
        if not first and changing:
            # Potions wear off by one when a turn of the hero begins.
            turns += 1
            pace = speeds(player, foes, state, turns)
    return order
