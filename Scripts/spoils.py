"""What a won battle offers: three finds of different kinds, and the hero takes one. No screen code."""
from dataclasses import dataclass, replace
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
class Chest:
    name: str
    # The code gear uses for the same rarity.
    code: str
    odds: float
    # Gold, dust and health are multiplied with worth, everything that comes in pieces with count.
    worth: float
    count: float
    # The rarity code of gear inside, how strong it is, and the level of a fragment.
    gear: str
    power: float
    fragment: int


# A rare chest is the measure of all others.
CHESTS = (
    Chest("Common", "08", 20, .6, 1, "02", .88, 1),
    Chest("Rare", "02", 10, 1, 1, "03", 1, 1),
    Chest("Special", "03", 5, 1.5, 1.5, "03", 1.04, 5),
    Chest("Legendary", "0d", 2, 2.5, 2, "0d", 1.08, 10),
    Chest("Divine", "0e", .5, 5, 3, "0e", 1.16, 13),
    Chest("Ultra-divine", "0f", .25, 10, 5, "0e", 1.25, 15),
)
RARE = 1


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
    # The chest it came from, as a place in CHESTS.
    rarity: int = RARE
    # Healing Potions that come with supplies.
    count: int = 1

    @property
    def brief(self):
        """What it is worth, in a few words."""
        if self.kind == "gear":
            return self.words.split(". ")[0]
        if self.kind == "potion":
            return potions.POTIONS[self.detail].brief
        if self.kind == "supplies":
            return f"+{self.amount}% health, +{self.count} potion{'s' if self.count > 1 else ''}" if self.amount else self.gained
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
            return f"+{self.count} Healing Potion{'s' if self.count > 1 else ''}" + (f" and {self.amount}% health" if self.amount else "")
        return self.title


def _tier(rng):
    return rng.choices(range(len(TIERS)), [odds for _, odds, _ in TIERS])[0]


def find(kind, level, spoils, in_run, rng, rarity=RARE, *, worth=1.0, tier=None):
    """One find from a chest of this rarity."""
    return replace(_find(kind, level, spoils, in_run, rng, CHESTS[rarity], worth, tier), rarity=rarity)


def _find(kind, level, spoils, in_run, rng, chest, worth, tier):
    tier = _tier(rng) if tier is None else tier
    grade, more = TIERS[tier][0], TIERS[tier][2] * worth * chest.worth
    named = lambda words: f"{grade} {words}" if grade else words[:1].upper() + words[1:]
    if kind == "gold":
        amount = max(1, round(spoils * .5 * more * rng.uniform(.9, 1.15)))
        return Spoil(kind, named("pouch of gold"), f"{amount:,} extra gold" + (", carried with you." if in_run else "."), tier, amount)
    if kind == "dust":
        amount = max(1, round((8 + .7 * level) * more * rng.uniform(.9, 1.15)))
        return Spoil(kind, named("jar of dust"), f"{amount:,} magic dust for your fragments.", tier, amount)
    if kind == "gem":
        amount = round((1 + (tier == 2)) * chest.count)
        return Spoil(kind, "Loose gems" if amount > 1 else "A loose gem", f"{amount} gem{'s' if amount > 1 else ''}. Somebody will miss {'them' if amount > 1 else 'it'}.", max(1, tier), amount)
    if kind == "potion":
        potion, amount = potions.POTIONS[rng.choice(potions.SPECIAL)], max(1, round((1, 2, 3)[tier] * worth * chest.count))
        return Spoil(kind, f"{amount} {potion.name}s" if amount > 1 else potion.name, potion.effect, tier, amount, potion.key)
    if kind == "supplies":
        # Health only carries over on an expedition. After a lone fight, everybody rests anyway.
        rest = min(100, round(rest_percent(level) * chest.worth)) if in_run else 0
        count = round(chest.count)
        return Spoil(kind, "Rest and supplies" if rest else "Supplies", (f"Restores {rest}% health. " if rest else "") + ("Comes with a Healing Potion." if count == 1 else f"Comes with {count} Healing Potions."), 0, rest, count=count)
    if kind == "fragment":
        from Scripts.functions import create_fragment, format_fragment_stat, fragment_item_parts, max_item_level_for_player
        piece = create_fragment(level=max(1, min(chest.fragment, max_item_level_for_player("Fragments", level))))
        return Spoil(kind, piece.name, f"A new {piece.slot.lower()} with {format_fragment_stat(piece.main_stat, piece.main_stat_value, signed=True)}.", 1,
                     detail=piece.slot.lower(), drop=("Fragments", tuple(map(str, fragment_item_parts(piece)))))
    if kind == "gear":
        category, parts = gear_drop(level, rng)
        # Weapons have whole numbers, and everything else keeps two decimals.
        power = str(round(int(parts[4]) * chest.power)) if category == "Weapons" else str(round(float(parts[4]) * chest.power, 2))
        parts = (parts[0], chest.gear, *parts[2:4], power, *parts[5:])
        trait = parts[10] if category == "Weapons" else parts[6]
        return Spoil(kind, parts[2], f"Level {parts[3]} · {'ATK' if category == 'Weapons' else 'DEF'} {parts[4]}. {TRAIT_DESCRIPTIONS[trait]}",
                     detail=category, drop=(category, parts))
    inside = _find(rng.choices(list(SACK), list(SACK.values()))[0], level, spoils, in_run, rng, chest, SACK_WORTH, None)
    return Spoil("sack", "Mystery sack", "Could be anything. It is worth more than it looks, and it just moved.", 0, inside=inside)


def roll(level, spoils, in_run=False, rng=random, rarity=None):
    """Three finds of three different kinds from one chest. spoils is the gold the foes were worth."""
    if rarity is None:
        rarity = rng.choices(range(len(CHESTS)), [chest.odds for chest in CHESTS])[0]
    kinds, odds = list(ODDS), dict(ODDS)
    if not spoils:
        odds["gold"] = 0
    chosen = []
    while len(chosen) < 3:
        kind = rng.choices(kinds, [odds[name] for name in kinds])[0]
        chosen.append(kind)
        odds[kind] = 0
    return tuple(find(kind, level, spoils, in_run, rng, rarity) for kind in chosen)
