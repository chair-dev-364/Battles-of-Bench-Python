"""What a won battle offers: three finds of different kinds, and the hero takes one. No screen code."""
from dataclasses import dataclass
import random

from Scripts import potions
from Scripts.encounters import TRAIT_DESCRIPTIONS, gear_drop, rest_percent

# How good a find is: its name, how often it comes up, and what amounts are multiplied with.
TIERS = (("", 72, 1.0), ("Fine", 22, 1.5), ("Splendid", 6, 2.5))
# How often each kind is among the three.
ODDS = {"gold": 24, "gear": 26, "potion": 22, "dust": 16, "supplies": 14, "fragment": 9, "sack": 12, "gem": 4}
# What can hide in a sack. It is worth more than what lies in the open, but nobody knows what it is.
SACK = {"gold": 40, "dust": 24, "potion": 26, "gem": 10}
SACK_WORTH = 1.6


@dataclass(frozen=True)
class Spoil:
    kind: str
    title: str
    words: str
    tier: int = 0
    amount: int = 0
    # The potion inside, or the category of a piece of gear.
    detail: str = ""
    # A piece of gear as (category, parts), just as it is stored.
    drop: tuple = ()
    # What a sack turns into.
    inside: object = None

    @property
    def brief(self):
        """What it is worth, in a few words."""
        if self.kind == "gear":
            return self.words.split(". ")[0]
        if self.kind == "potion":
            return potions.POTIONS[self.detail].brief
        if self.kind == "supplies":
            return f"+{self.amount}% health, +1 potion" if self.amount else "+1 Healing Potion"
        if self.kind == "fragment":
            return f"{self.drop[1][3]} fragment"
        return "???" if self.kind == "sack" else self.gained

    @property
    def gained(self):
        """What to call it once it is taken."""
        if self.kind == "gold":
            return f"+{self.amount:,} gold"
        if self.kind == "dust":
            return f"+{self.amount:,} magic dust"
        if self.kind == "gem":
            return f"+{self.amount} gem{'s' if self.amount > 1 else ''}"
        if self.kind == "potion":
            return f"+{self.amount} {potions.POTIONS[self.detail].name}{'s' if self.amount > 1 else ''}"
        if self.kind == "supplies":
            return "+1 Healing Potion" + (f" and {self.amount}% health" if self.amount else "")
        return self.title


def _tier(rng):
    return rng.choices(range(len(TIERS)), [odds for _, odds, _ in TIERS])[0]


def _find(kind, level, spoils, in_run, rng, worth=1.0, tier=None):
    tier = _tier(rng) if tier is None else tier
    grade, more = TIERS[tier][0], TIERS[tier][2] * worth
    named = lambda words: f"{grade} {words}" if grade else words[:1].upper() + words[1:]
    if kind == "gold":
        amount = max(1, round(spoils * .5 * more * rng.uniform(.9, 1.15)))
        return Spoil(kind, named("pouch of gold"), f"{amount:,} extra gold" + (", carried with you." if in_run else "."), tier, amount)
    if kind == "dust":
        amount = max(1, round((8 + .7 * level) * more * rng.uniform(.9, 1.15)))
        return Spoil(kind, named("jar of dust"), f"{amount:,} magic dust for your fragments.", tier, amount)
    if kind == "gem":
        amount = 1 + (tier == 2)
        return Spoil(kind, "Loose gems" if amount > 1 else "A loose gem", f"{amount} gem{'s' if amount > 1 else ''}. Somebody will miss {'them' if amount > 1 else 'it'}.", max(1, tier), amount)
    if kind == "potion":
        potion, amount = potions.POTIONS[rng.choice(potions.SPECIAL)], max(1, round((1, 2, 3)[tier] * worth))
        return Spoil(kind, f"{amount} {potion.name}s" if amount > 1 else potion.name, potion.effect, tier, amount, potion.key)
    if kind == "supplies":
        # Health only carries over on an expedition. After a lone fight, everybody rests anyway.
        rest = rest_percent(level) if in_run else 0
        return Spoil(kind, "Rest and supplies" if rest else "Supplies", (f"Restores {rest}% health. " if rest else "") + "Comes with a Healing Potion.", 0, rest)
    if kind == "fragment":
        from Scripts.functions import create_fragment, format_fragment_stat, fragment_item_parts
        piece = create_fragment()
        return Spoil(kind, piece.name, f"A new {piece.slot.lower()} with {format_fragment_stat(piece.main_stat, piece.main_stat_value, signed=True)}.", 1,
                     detail=piece.slot.lower(), drop=("Fragments", tuple(map(str, fragment_item_parts(piece)))))
    if kind == "gear":
        category, parts = drop = gear_drop(level, rng)
        trait = parts[10] if category == "Weapons" else parts[6]
        return Spoil(kind, parts[2], f"Level {parts[3]} · {'ATK' if category == 'Weapons' else 'DEF'} {parts[4]}. {TRAIT_DESCRIPTIONS[trait]}",
                     detail=category, drop=drop)
    inside = _find(rng.choices(list(SACK), list(SACK.values()))[0], level, spoils, in_run, rng, SACK_WORTH)
    return Spoil("sack", "Mystery sack", "Could be anything. It is worth more than it looks, and it just moved.", 0, inside=inside)


def roll(level, spoils, in_run=False, rng=random):
    """Three finds of three different kinds. spoils is the gold the foes were worth."""
    kinds, odds = list(ODDS), dict(ODDS)
    if not spoils:
        odds["gold"] = 0
    chosen = []
    while len(chosen) < 3:
        kind = rng.choices(kinds, [odds[name] for name in kinds])[0]
        chosen.append(kind)
        odds[kind] = 0
    return tuple(_find(kind, level, spoils, in_run, rng) for kind in chosen)
