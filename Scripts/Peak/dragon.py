"""The dragon of the Peak: head, wings and tail are three foes in one body. No screen code."""
from Scripts import encounters as rules
from Scripts.Classes.fight import Fight

HEAD, WINGS, TAIL = NAMES = ("Dragon Head", "Dragon Wings", "Dragon Tail")
TITLES = ("Head", "Wings", "Tail")
SHELTER = .5  # what reaches the head while wings and tail are both up
BLANKET = .34  # and what reaches any part of it through its blanket, as long as it sleeps
GROUNDED, FLIGHT = 15, 1.1  # points of defence lost with the wings, and how much faster it is in the air
CALM, ANGRY = .85, 1.2  # its strength after a climb without a sound, and after the loudest one
# (noise below this, turns it sleeps through, ultimate charges of a hero who arrives out of breath)
SLEEP = ((30, 3, 0), (70, 1, 2), (101, 0, 4))
MOOD = .2  # some nights it dreams well, some nights badly
# Health and attack by level, compared to ordinary foes. Found by playing thousands of fights.
FORCE = {
    1: (1.7, .92), 10: (1.7, .98), 25: (1.7, 1.03), 51: (1.7, 1.39),
    70: (1.7, 1.86), 80: (1.7, 2.18), 90: (1.7, 2.53), 99: (1.7, 2.94), 100: (1.7, 3.05),
}


def strength(noise):
    """How strong the dragon is after this much noise, compared to its usual self."""
    return CALM + (ANGRY - CALM) * max(0, min(100, noise)) / 100


def naps(noise):
    """How many of the hero's turns the dragon sleeps through."""
    return next(turns for limit, turns, _ in SLEEP if noise < limit)


def pulse(noise):
    """The ultimate charges of a hero who made this much noise on the way. At least somebody is awake."""
    return next(charges for limit, _, charges in SLEEP if noise < limit)


def between(table, level):
    """The values of a table by level, blended between its steps."""
    steps = sorted(table)
    level = max(steps[0], min(steps[-1], level))
    upper = next(step for step in steps if step >= level)
    lower = max(step for step in steps if step <= level)
    part = (level - lower) / (upper - lower) if upper > lower else 0
    return tuple(a * (1 - part) + b * part for a, b in zip(table[lower], table[upper]))


class Body:
    """Holds the three parts together: who protects whom, and what a beaten part changes."""

    def __init__(self, fight, asleep=0):
        self.head, self.wings, self.tail = fight.foes
        self.asleep, self.turns = asleep, 0
        self.flying = self.grounded = self.flew = False
        if asleep:
            for foe in fight.foes:
                foe.intent = "asleep"

    def shelter(self, foe):
        """What share of a blow reaches a part."""
        if self.asleep:
            return .26 if self.head.level < 100 else BLANKET
        return SHELTER if foe is self.head and self.wings.hp > 0 and self.tail.hp > 0 else 1

    def begin(self, player):
        """Let the hero have as many turns as the dragon sleeps."""
        if self.asleep:
            for foe in (self.head, self.wings, self.tail):
                foe.av -= 100 * self.asleep * foe.speed / max(1, player.speed)

    def turn(self):
        """The hero's turn begins. In the last quiet one the dragon stirs, so its plans can be seen."""
        self.turns += 1
        if self.asleep and self.turns >= self.asleep:
            self.wake()

    def wake(self):
        self.asleep = 0
        for foe in (self.head, self.wings, self.tail):
            if foe.intent == "asleep":
                foe.intent = foe.intent_cycle[foe.intent_index]

    def settle(self, fight):
        """Without its head the dragon gives up."""
        if self.head.hp <= 0:
            for foe in fight.foes:
                foe.hp = 0

    def changes(self, fight):
        """What just became different. Returns (part, title, story) for each."""
        if self.head.hp <= 0:
            return []
        news = []
        whole = sum(foe.max_hp for foe in fight.foes)
        if self.wings.hp <= 0 and not self.grounded:
            self.grounded, self.flew, self.flying = True, self.flying, False
            for foe in fight.alive:
                foe.defense = max(0, foe.defense - GROUNDED)
                if foe.speed != foe.walking:
                    foe.speed = foe.walking
            news.append((self.head, "Grounded", "The dragon folds its wings. They hurt. It loses 15 defense."))
        elif not self.grounded and not self.flying and sum(foe.hp for foe in fight.foes) <= whole / 2:
            self.flying = True
            for foe in fight.alive:
                foe.speed = round(foe.speed * FLIGHT, 1)
            news.append((self.head, "Taking flight", "The dragon takes to the air! Everything it does is faster."))
        return news


def dragon(level, factory, difficulty=1, noise=0, pay=(0, 0), mood=0.0):
    """The whole dragon. Returns its head, whose fight holds the other parts. pay is (gold, xp) for all of it, and mood runs from -1 to 1."""
    health, attack = between(FORCE, level)
    # Half of its strength is health and half is attack.
    power, foes = strength(noise) ** .5, []
    for name, title in zip(NAMES, TITLES):
        foe = rules._foe(rules.boss_row(name), level, factory, difficulty, title=title)
        foe.max_hp = foe.hp = max(1, round(foe.hp * health * power))
        foe.attack = round(foe.attack * attack * power * (1 + MOOD * mood), 2)
        foe.gold_reward, foe.xp_reward = (round(part / 3) for part in pay)
        foe.av, foe.walking = -20 * len(foes), foe.speed
        if name == TAIL and level < 100:
            foe.intent_cycle = ("heavy", "strike")
        foes.append(foe)
    fight = Fight(foes, "The dragon")
    fight.place = "Dragon"
    fight.body = Body(fight, naps(noise))
    return foes[0]
