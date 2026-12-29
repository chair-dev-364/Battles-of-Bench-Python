"""What special weapons bring into a fight: helpers and lasting effects.

The weapon in the hero's hand decides. Helpers cannot be hit, and they act
after every attack of the hero.
"""
from dataclasses import dataclass
import random

GIFTS = {
    "befriend a shark in 30 days": "shark",
    "wand of galanb iii.": "pigeons",
    "krita user manual": "dizzy",
    "the en passanter": "passant",
    "diary of inner thoughts": "diary",
    "somebody's left shoe": "shoe",
    "ladder, barely used": "ladder",
    "sorry stick": "sorry",
    "drumstick of war": "drum",
    "second opinion": "opinion",
}
HELPERS = ("shark", "pigeons")
SHARK_BITE = 30  # percent of attack
FLOCK, BLEED_TURNS = 3, 2
BLEED_PERCENT = 2  # maximum percent of the foe's full health per wound
DIZZY_LIMIT = 25
PASSANT = 30  # percent more skill damage
SHOE = 25  # percent of main attacks that stop a plan
SORRY = 5  # percent of health for stopping a plan
DRUM = 50  # percent more damage of every fourth move
OPINION = 15  # percent of health after the first deadly hit of a fight
LADDER = 80  # percent of an ultimate that reaches the other foes


@dataclass
class Help:
    """What a helper did after the hero's move."""
    kind: str
    damage: int = 0
    note: str = ""


def gift_of(item):
    """The gift of a weapon, or an empty string for ordinary ones."""
    return GIFTS.get(str(getattr(item, "name", "")).strip().lower(), "")


def assist(state, player, enemy):
    """Let the helper act on a foe that is still standing."""
    if state.gift == "shark":
        friend = state.edge is not None and state.edge.key == "shark"
        bite = max(1, round(state.reach(player, enemy) * SHARK_BITE / 100)) * (1 + friend)
        return Help("shark", bite, f"The {'sharks' if friend else 'shark'} bit for {bite} damage.")
    if state.gift == "pigeons":
        marks = state.marks_of(enemy)
        marks.bleeding += [BLEED_TURNS] * (FLOCK + 2 * (state.edge is not None and state.edge.key == "pigeons"))
        return Help("pigeons", 0, f"The pigeons pecked. Bleeding ×{len(marks.bleeding)}.")
    return None


def thrown(state, move, roll=random.random):
    """Whether the shoe hits a foe right between its plans."""
    return state.gift == "shoe" and move == "attack" and roll() * 100 < SHOE * (1 + (state.edge is not None and state.edge.key == "right"))


def bleed(state, enemy, roll=random.random):
    """Wounds tick against full health, so bleeding stays useful on injured foes."""
    marks = state.marks_of(enemy)
    if not marks.bleeding:
        return 0
    damage = max(1, round(sum(roll() for _ in marks.bleeding) * enemy.max_hp * BLEED_PERCENT / 100))
    marks.bleeding = [turns - 1 for turns in marks.bleeding if turns > 1]
    return damage
