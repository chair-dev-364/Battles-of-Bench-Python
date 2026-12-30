"""Every potion: what it does, what it costs and which one is at hand. No screen code."""
from dataclasses import dataclass

TURNS = 3
MIGHT, STONE, HASTE, AIM, RENEWAL, SPARKS = 20, 25, 25, 30, 7, 2


@dataclass(frozen=True)
class Potion:
    key: str
    icon: str
    # The short name fits below a flask. The full name is what the bag and the shop say.
    short: str
    name: str
    tint: tuple
    effect: str
    # The same in two or three words.
    brief: str
    # What an order costs, compared to healing potions.
    worth: float = 1.0
    sound: str = "duel_heal"
    # Lasting potions work for a few turns, the others at once.
    lasting: bool = True


HEAL = Potion("heal", "✚", "Healing", "Healing Potion", (236, 84, 104), "Restores part of your health at once.", "Restores health", lasting=False)
POTIONS = {potion.key: potion for potion in (
    HEAL,
    Potion("might", "⚔", "Strength", "Strength Potion", (255, 150, 70), f"Your moves deal {MIGHT}% more damage for {TURNS} turns.", f"+{MIGHT}% damage", 1.3, "duel_might"),
    Potion("stone", "◇", "Defense", "Defense Potion", (120, 176, 240), f"You take {STONE}% less damage for {TURNS} turns.", f"-{STONE}% damage taken", 1.3, "duel_stone"),
    Potion("haste", "➟", "Swiftness", "Swiftness Potion", (116, 232, 214), f"You are {HASTE}% faster for {TURNS} turns.", f"+{HASTE}% speed", 1.3, "duel_haste"),
    Potion("aim", "◎", "Focus", "Focus Potion", (250, 214, 96), f"Critical chance +{AIM}% for {TURNS} turns.", f"+{AIM}% critical chance", 1.2, "duel_aim"),
    Potion("renewal", "♥", "Renewal", "Renewal Potion", (136, 224, 120), f"Restores {RENEWAL}% health at the start of your next {TURNS + 1} turns.", f"+{RENEWAL}% health a turn", 1.3, "duel_renewal"),
    Potion("spark", "✦", "Spark", "Spark Potion", (198, 146, 255), f"Your ultimate gains {SPARKS} charges at once.", f"+{SPARKS} ultimate charges", 1.5, "duel_spark", lasting=False),
)}
SPECIAL = tuple(key for key in POTIONS if key != "heal")


def validate_brews(value):
    """Counts of the special potions as they are saved."""
    if not isinstance(value, dict):
        return {}
    return {key: value[key] for key in SPECIAL if type(value.get(key)) is int and value[key] > 0}


def owned(player, key):
    """How many the hero has at home and in the bag."""
    if key == "heal":
        return max(0, int(getattr(player, "healing_potions", 0)))
    return (getattr(player, "brews", None) or {}).get(key, 0)


def total(player):
    return sum(owned(player, key) for key in POTIONS)


def add(player, key, amount=1):
    """Put potions into the bag, or take them out with a negative amount."""
    if key == "heal":
        player.healing_potions = max(0, player.healing_potions + amount)
        return
    # A new dictionary, so a failed save can go back to the old one.
    player.brews = validate_brews({**(getattr(player, "brews", None) or {}), key: owned(player, key) + amount})


def at_hand(player, journey):
    """The potion the heal key drinks. It stays the same until another one is picked."""
    chosen = getattr(player, "potion_choice", "heal")
    return POTIONS[chosen if chosen in journey.potion_kinds else "heal"]


def active(player, key):
    """The turns left of a lasting potion."""
    return (getattr(player, "tonics", None) or {}).get(key, 0)


def obstacle(player, state, key, count):
    """Why a potion cannot be drunk right now, in a few words. Empty when it can."""
    if not count:
        return "None left"
    if key == "heal":
        return "Health full" if player.hp >= player.total_hp else ""
    if key == "spark":
        return "Fully charged" if state.ultimate >= state.full else ""
    return "Still working" if active(player, key) else ""


def drink(player, state, key, free):
    """Start what a special potion does. Drinking that costs the turn does not shorten the effect."""
    if key == "spark":
        state.ultimate = min(state.full, state.ultimate + SPARKS)
        return
    turns = TURNS + 1 if key == "renewal" else TURNS + (not free)
    player.tonics = {**(getattr(player, "tonics", None) or {}), key: turns}


def turn(player):
    """The hero's turn begins. Returns the percent of health that a Renewal Potion restores now."""
    tonics = getattr(player, "tonics", None) or {}
    if not tonics:
        return 0
    player.tonics = {key: left - 1 for key, left in tonics.items() if left > 1}
    return RENEWAL if "renewal" in tonics else 0


def might(player):
    """What the damage of a move is multiplied with."""
    return 1 + MIGHT / 100 if active(player, "might") else 1


def shelter(player):
    """What the damage of a foe is multiplied with."""
    return 1 - STONE / 100 if active(player, "stone") else 1


def aim(player):
    return AIM if active(player, "aim") else 0


def pace(player, turns=0):
    """What the hero's speed is multiplied with, now or some of their turns later."""
    return 1 + HASTE / 100 if active(player, "haste") > turns else 1
