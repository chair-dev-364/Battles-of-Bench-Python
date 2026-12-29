"""The playable classes, their moves and their skill trees.

A save keeps the chosen class in ``player_class`` and the learned stars of every
class in ``class_talents``. Each class has the full number of skill points, so
switching is always free.
"""
from dataclasses import dataclass, replace
from types import MappingProxyType

MOVES = ("attack", "skill", "ult")
FIELDS = dict(zip(MOVES, ("skill_main", "skill_skill", "skill_ult")))
BRANCHES = (*MOVES, "power")
MAX_RANK = 10


@dataclass(frozen=True)
class Move:
    """One command. base and step are percent of attack, at rank 1 and per rank."""
    name: str
    base: int
    step: int
    ready: str
    story: str


@dataclass(frozen=True)
class Star:
    """One skill in a tree. text names what one rank adds, with {} for the amount."""
    key: str
    branch: str
    name: str
    text: str
    amount: float
    ranks: int
    cost: int = 1


@dataclass(frozen=True)
class HeroClass:
    key: str
    name: str
    icon: str
    motto: str
    color: tuple
    cape: tuple
    arms: str
    resource: str
    pips: str
    limit: int
    moves: dict
    power: str
    power_story: str
    stars: tuple

    def star(self, key):
        return next(star for star in self.stars if star.key == key)


def _tree(**branches):
    """Build the four diamonds: a first star, two middle stars and a last one."""
    stars = []
    for branch in BRANCHES:
        for place, (name, text, amount, *limits) in zip(("root", "left", "right", "crown"), branches[branch]):
            ranks, cost = limits or {"root": (9, 1), "left": (3, 1), "right": (2, 2), "crown": (1, 3)}[place]
            stars.append(Star(f"{branch}_{place}", branch, name, text, amount, ranks, cost))
    return tuple(stars)


POWER_ROOT = (3, 1)

WARRIOR = HeroClass(
    "warrior", "Warrior", "⚔", "Every blow makes the next one harder.", (255, 176, 120), (166, 58, 72), "sword", "resolve", "◆◇", 8,
    dict(attack=Move("Driving Strike", 100, 5, "Builds resolve and charge", "A steady blow that earns 2 resolve."),
         skill=Move("Shieldbreaker", 120, 5, "Ignores half of its defense", "Cracks the foe's guard and ignores half of its defense."),
         ult=Move("Hammerfall", 220, 10, "", "A hammer of light drops out of the sky.")),
    "Empower", "Spend 8 resolve to strengthen your next move and brace yourself.",
    _tree(
        attack=(("Sword drill", "Driving Strike deals {}% more damage", 5),
                ("Follow-through", "Driving Strike gains {}% after a different move", 5),
                ("Steel nerves", "Driving Strike earns {} more resolve", 1),
                ("Twin strike", "Every third Driving Strike cuts again for {}%", 50)),
        skill=(("Heavy hands", "Shieldbreaker deals {}% more damage", 5),
               ("Sunder", "Shieldbreaker ignores {}% more defense", 15),
               ("Open guard", "Your next move after it deals {}% more", 8),
               ("Second wind", "Shieldbreaker is ready {} turn sooner", 1)),
        ult=(("Weight of light", "Hammerfall deals {}% more damage", 10),
             ("True aim", "Hammerfall gains {}% critical chance", 10),
             ("Aftershock", "Hammerfall throws the foe back {} in turn order", 15),
             ("Endless storm", "Hammerfall leaves {} charge behind", 2)),
        power=(("Discipline", "Empower adds {}% more damage", 3, *POWER_ROOT),
               ("Bulwark", "Brace blocks {}% more", 8),
               ("Counterforce", "Riposte strikes back for {}% more", 30),
               ("Battle cry", "Begin every fight with {} resolve", 4)),
    ))

RANGER = HeroClass(
    "ranger", "Ranger", "➶", "Patience, venom, and one perfect shot.", (150, 226, 140), (58, 122, 78), "bow", "focus", "●○", 6,
    dict(attack=Move("Quick Shot", 90, 5, "Often critical", "A fast arrow with 10% more critical chance. Criticals earn focus."),
         skill=Move("Venom Arrow", 80, 5, "Poisons for 3 turns", "Poison eats at the foe before each of its next 3 turns."),
         ult=Move("Arrow Rain", 210, 10, "", "Five arrows fall. Each one can be critical.")),
    "Eagle Eye", "Spend 6 focus for a sure critical, then sidestep part of the next hit.",
    _tree(
        attack=(("Steady hand", "Quick Shot deals {}% more damage", 5),
                ("Keen eye", "Quick Shot gains {}% critical chance", 4),
                ("Double nock", "Quick Shot has a {}% chance to fire twice", 12),
                ("Hunter's rhythm", "Criticals ready Venom Arrow {} turn sooner", 1)),
        skill=(("Barbed tips", "Venom Arrow deals {}% more damage", 5),
               ("Deadly venom", "Poison deals {}% more of your attack", 3),
               ("Numbing venom", "Poisoned foes hit {}% weaker", 4),
               ("Open wounds", "Poisoned foes take {}% more damage", 8)),
        ult=(("Full quiver", "Arrow Rain deals {}% more damage", 10),
             ("Falling points", "Arrow Rain gains {}% critical chance", 5),
             ("Dense volley", "Arrow Rain drops {} more arrow", 1),
             ("Spare arrows", "Arrow Rain leaves {} charge behind", 2)),
        power=(("Held breath", "Eagle Eye criticals deal {}% more", 4, *POWER_ROOT),
               ("Light feet", "Sidestep avoids {}% more", 6),
               ("On the trail", "Begin every fight with {} focus", 1),
               ("Clear sight", "Eagle Eye readies Venom Arrow at once", 1)),
    ))

MAGE = HeroClass(
    "mage", "Mage", "✶", "Set it alight, then shatter it with frost.", (176, 160, 255), (84, 70, 168), "staff", "mana", "✦✧", 6,
    dict(attack=Move("Firebolt", 88, 5, "Sets the foe alight", "Adds a burn, up to 3. Burns hurt the foe before it acts."),
         skill=Move("Frost Lance", 96, 5, "Slows, and shatters burns", "Throws the foe back in turn order. Every burn shatters for 14% more."),
         ult=Move("Meteor", 205, 10, "", "A burning star that leaves 3 burns behind.")),
    "Arcane Ward", "Spend 6 mana to strengthen your next spell and raise a barrier against damage.",
    _tree(
        attack=(("Bright flame", "Firebolt deals {}% more damage", 5),
                ("Hotter burns", "Each burn deals {}% more of your attack", 1),
                ("Kindling", "Firebolt has a {}% chance to add two burns", 25),
                ("Wildfire", "Frost Lance leaves {} burn alight", 1)),
        skill=(("Sharp ice", "Frost Lance deals {}% more damage", 5),
               ("Deep cold", "Frost Lance throws the foe back {} more", 4),
               ("Brittle", "Shattered burns add {}% more damage", 5),
               ("Quick frost", "Frost Lance is ready {} turn sooner", 1)),
        ult=(("Heavy star", "Meteor deals {}% more damage", 10),
             ("Falling star", "Meteor gains {}% critical chance", 8),
             ("Crater", "Your next move after it deals {}% more", 10),
             ("Twin star", "A second meteor lands for {}% of the first", 25)),
        power=(("Clear mind", "Arcane Ward adds {}% more damage", 3, *POWER_ROOT),
               ("Thick ward", "The barrier holds {}% more of your health", 1.5),
               ("Mana spring", "Begin every fight with {} mana", 1),
               ("Mirror ward", "A struck barrier answers for {}% damage", 45)),
    ))

PALADIN = HeroClass(
    "paladin", "Paladin", "☀", "Stand in the light and never fall.", (255, 224, 140), (224, 214, 190), "mace", "light", "✹·", 7,
    dict(attack=Move("Sunlit Strike", 92, 5, "Heals you a little", "A warm blow that restores 1% of your health."),
         skill=Move("Judgement", 108, 5, "Weakens its next 2 hits", "A beam of light. The foe's next 2 hits are 10% weaker."),
         ult=Move("Dawnbreaker", 200, 9, "", "The sun rises over the arena and heals 5% of your health.")),
    "Blessing", "Spend 7 light to strengthen your next move, double its healing and soften the next hit.",
    _tree(
        attack=(("Oath of dawn", "Sunlit Strike deals {}% more damage", 5),
                ("Warm light", "Sunlit Strike heals {}% more", .3),
                ("Zeal", "Sunlit Strike earns {} more light", 1),
                ("Radiant echo", "Every third Sunlit Strike shines again for {}%", 50)),
        skill=(("Firm verdict", "Judgement deals {}% more damage", 5),
               ("Heavy verdict", "Weakened hits lose {}% more", 3),
               ("Long sentence", "Judgement weakens {} more hit", 1),
               ("Swift justice", "Judgement is ready {} turn sooner", 1)),
        ult=(("High noon", "Dawnbreaker deals {}% more damage", 9),
             ("Daybreak", "Dawnbreaker heals {}% more", 2),
             ("Blinding dawn", "Dawnbreaker throws the foe back {} in turn order", 15),
             ("Last light", "Once per fight, survive a deadly hit with {}% health", 20)),
        power=(("Devotion", "Blessing adds {}% more damage", 3, *POWER_ROOT),
               ("Shelter", "Blessing blocks {}% more", 5),
               ("Morning prayer", "Begin every fight with {} light", 1),
               ("Shining answer", "A blessed block strikes back for {}%", 60)),
    ))

CLASSES = {hero.key: hero for hero in (WARRIOR, RANGER, MAGE, PALADIN)}
# Stars that must be learned first: the first star at rank 3, then one full middle star.
OPENING = 3


TRAINING = {
    "mage": replace(MAGE, stars=tuple(replace(star, amount=1) if star.key == "power_left" else star
                                      for star in MAGE.stars)),
    "paladin": replace(PALADIN, moves=MappingProxyType({
        **PALADIN.moves,
        "attack": replace(PALADIN.moves["attack"], story="A warm blow that restores 0.7% of your health."),
        "ult": replace(PALADIN.moves["ult"], story="The sun rises over the arena and heals 4% of your health."),
    })),
}


def hero_at(kind, level):
    if level < 100 and kind in TRAINING:
        return TRAINING[kind]
    return CLASSES.get(kind, WARRIOR)


def class_of(player):
    return hero_at(getattr(player, "player_class", None), getattr(player, "level", 1))


def points_earned(level):
    """One skill point for every second level."""
    return max(0, int(level)) // 2


def cost_of(kind, ranks):
    return sum(star.cost * ranks.get(star.key, 0) for star in CLASSES[kind].stars)


def unlocked(kind, key, ranks):
    """Whether the stars before this one are learned."""
    hero = CLASSES[kind]
    branch, place = key.rsplit("_", 1)
    if place == "root":
        return True
    if place == "crown":
        return any(ranks.get(f"{branch}_{side}", 0) >= hero.star(f"{branch}_{side}").ranks for side in ("left", "right"))
    return ranks.get(f"{branch}_root", 0) >= min(OPENING, hero.star(f"{branch}_root").ranks)


def validate_talents(value):
    """Keep only known classes, stars and ranks from a save."""
    result = {}
    if isinstance(value, dict):
        for kind, ranks in value.items():
            if kind not in CLASSES or not isinstance(ranks, dict):
                continue
            kept = {}
            for star in CLASSES[kind].stars:
                rank = ranks.get(star.key)
                if isinstance(rank, int) and not isinstance(rank, bool) and rank > 0:
                    kept[star.key] = min(rank, star.ranks)
            if kept:
                result[kind] = kept
    return result


def learned(player, kind=None):
    """The stars that count right now.

    A save can hold more than its level allows after an edit. The surplus stays
    in the save and simply rests until the level is high enough.
    """
    kind = kind or class_of(player).key
    wanted = validate_talents(getattr(player, "class_talents", None)).get(kind, {})
    left, ranks = points_earned(getattr(player, "level", 1)), {}
    for star in CLASSES[kind].stars:
        if unlocked(kind, star.key, ranks):
            rank = min(wanted.get(star.key, 0), left // star.cost)
            if rank:
                ranks[star.key] = rank
                left -= rank * star.cost
    return ranks


def points_left(player, kind=None):
    kind = kind or class_of(player).key
    return points_earned(getattr(player, "level", 1)) - cost_of(kind, learned(player, kind))


def obstacle(player, kind, key):
    """Why the next rank cannot be learned, or an empty string."""
    hero, ranks = CLASSES[kind], learned(player, kind)
    star = hero.star(key)
    if ranks.get(key, 0) >= star.ranks:
        return "Fully learned"
    if not unlocked(kind, key, ranks):
        branch, place = key.rsplit("_", 1)
        first = hero.star(f"{branch}_root")
        if place == "crown":
            return f"Complete {hero.star(f'{branch}_left').name} or {hero.star(f'{branch}_right').name} first"
        return f"Needs {first.name} at rank {min(OPENING, first.ranks)}"
    left = points_left(player, kind)
    if left < star.cost:
        need = star.cost - left
        return f"Needs {need} more skill point{'s' if need > 1 else ''}"
    return ""


def learn(player, kind, key):
    """Learn one rank. The caller saves the player."""
    if obstacle(player, kind, key):
        return False
    ranks = learned(player, kind)
    ranks[key] = ranks.get(key, 0) + 1
    player.class_talents = {**validate_talents(getattr(player, "class_talents", None)), kind: ranks}
    return True


def holds_others(kind, key, ranks):
    """Whether taking a rank back would cut off a star that is still learned."""
    after = {**ranks, key: ranks.get(key, 0) - 1}
    return any(rank > 0 and not unlocked(kind, other, after) for other, rank in after.items())


def unlearn(player, kind, key):
    ranks = learned(player, kind)
    if not ranks.get(key) or holds_others(kind, key, ranks):
        return False
    ranks[key] -= 1
    player.class_talents = {**validate_talents(getattr(player, "class_talents", None)), kind: {star: rank for star, rank in ranks.items() if rank}}
    return True


def reset_talents(player, kind):
    player.class_talents = {name: ranks for name, ranks in validate_talents(getattr(player, "class_talents", None)).items() if name != kind}


def rank(player, move, ranks=None):
    """Rank 1 to 10 of a move: the save's own rank plus its first star."""
    ranks = learned(player) if ranks is None else ranks
    return min(MAX_RANK, getattr(player, FIELDS[move], 1) + ranks.get(f"{move}_root", 0))


def mastery(player, ranks=None):
    ranks = learned(player) if ranks is None else ranks
    return max(1, min(10, (10 * sum(rank(player, move, ranks) for move in MOVES) + getattr(player, "level", 1)) // 40))


def bindings(bind):
    """Keys of the three moves and the class power."""
    keys = [getattr(bind, move, default).lower() for move, default in zip(MOVES, ("space", "s", "w"))]
    used = {*keys, *(getattr(bind, field, "").lower() for field in ("heal", "forfeit", "back", "confirm", "deny"))}
    empower = next(key for key in ("e", "r", "g", "v", "f", "t", "z", "f6", "f7", "f8") if key not in used)
    return dict(zip((*MOVES, "empower"), (*keys, empower)))
