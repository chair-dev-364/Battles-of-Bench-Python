"""What the goblins sell and what Barrow Field trades. No screen code.

Everything offered on a day follows from the date, the player and the item, so
leaving and coming back never changes an offer.
"""
from dataclasses import dataclass
import datetime
import hashlib
import random

from Scripts import daily

CATEGORIES = ("Weapons", "Bodywear", "Helmets")
STALL = 2  # items per category and day
# From plain to divine, with what each rarity grows per level, its critical damage and its price.
RARITIES = {"02": (.03, 22, .8), "03": (.04, 28, 1.0), "0d": (.045, 42, 1.4), "0e": (.05, 70, 2.0)}
ORDER = tuple(RARITIES)
SIMILAR = {"08": "02", "0b": "02", "07": "03", "0c": "03", "0f": "0e"}
CHANCES = (.3, .45, .2, .05)
COVERED = {-1: .92, 0: 1.0, 1: 1.1}
WINS, ODD_WINS = 3, 8


@dataclass(frozen=True)
class Odd:
    """Something that is definitely not stolen."""
    category: str
    kind: str
    name: str
    ability: str
    story: str


ODDITIES = (
    Odd("Weapons", "shoe", "Somebody's Left Shoe", "Main attacks stop a heavy hit or mend 25% of the time.", "The right one is still out there."),
    Odd("Weapons", "ladder", "Ladder, Barely Used", "Ultimates reach the other foes for 80% instead of 60%.", "Found leaning against an open window."),
    Odd("Bodywear", "coat", "Someone Else's Coat", "Deep Pockets", "There is a shopping list in it. Not yours."),
    Odd("Bodywear", "mat", "Welcome Mat", "Doormat", "Very welcoming. The house wants it back."),
    Odd("Helmets", "pot", "Cooking Pot, Still Warm", "Pot Lid", "Smells of leek. Somebody missed dinner."),
    Odd("Helmets", "cone", "Traffic Cone", "Right of Way", "Nobody knows what it is. Everybody walks around it."),
)
ODD_NAMES = tuple(odd.name for odd in ODDITIES)

GOODS = {
    "Weapons": (
        ("sword", "Lost and Found Sword", "Lost by a knight. Found by a goblin, a moment earlier."),
        ("knife", "Grandma's Bread Knife", "Somebody's grandma wants a word."),
        ("axe", "Second-hand Axe", "The first hand is still looking for it."),
        ("hammer", "Unattended Hammer", "It was just standing there."),
        ("bow", "Bow With Someone's Name", "The name is scratched out. Twice."),
        ("dagger", "Letter Opener", "Comes with four opened letters."),
        ("wand", "Curtain Rod of Power", "The power is mostly in the curtain."),
        ("book", "Overdue Library Book", "The fine is higher than the price."),
    ),
    "Bodywear": (
        ("bodywear", "Clothesline Shirt", "Dried by the wind, taken by the goblins."),
        ("bodywear", "Half a Knight's Armour", "He got away with the other half."),
        ("bodywear", "Scarecrow's Sunday Best", "The crows have noticed."),
        ("bodywear", "Borrowed Mail", "Not the letters. Those are extra."),
        ("bodywear", "Vest of Many Pockets", "All of them already emptied."),
        ("bodywear", "Tablecloth Cape", "Slight gravy damage."),
    ),
    "Helmets": (
        ("helmet", "Helmet Without a Knight", "He did not even wake up."),
        ("helmet", "Flower Pot", "The flower is fine. It lives in a boot now."),
        ("helmet", "Mayor's Good Hat", "He has been asking around."),
        ("helmet", "Bucket With Eyeholes", "Also available without eyeholes. Cheaper."),
        ("helmet", "Bell of a Small Church", "Rings when you are hit."),
        ("helmet", "Colander of Defense", "Excellent airflow."),
    ),
}
HEIRLOOMS = {
    "Weapons": (
        ("sword", "Unfinished Business", "Its owner says you may finish it."),
        ("sword", "Sir Aldwin's Second Sword", "He was buried with the good one."),
        ("axe", "The Late Lumberjack's Axe", "He was late for everything."),
        ("hammer", "Coffin Hammer", "One careful owner. Many quiet customers."),
        ("dagger", "Polite Dagger", "Engraved: 'Pardon me.'"),
        ("bow", "Bow of Last Respects", "Always aimed with a small nod."),
        ("wand", "Candle That Never Went Out", "It has seen things. Mostly wax."),
        ("knife", "Undertaker's Butter Knife", "Do not ask about the butter."),
    ),
    "Bodywear": (
        ("bodywear", "Funeral Finest", "Worn once, for a very long time."),
        ("bodywear", "Rest in Plate", "Comfortable enough to never get up."),
        ("bodywear", "Moth-Approved Robe", "Seven generations of moths agree."),
        ("bodywear", "Captain's Last Coat", "Still a little seaweed in the lining."),
        ("bodywear", "Quiet Mail", "It has not made a sound since the burial."),
    ),
    "Helmets": (
        ("helmet", "Crown of a Minor King", "Very minor. He ruled a hill."),
        ("helmet", "Grave Expression", "It stares at you while you are looking away."),
        ("helmet", "Widow's Veil of Steel", "She remarried. Twice."),
        ("helmet", "Helm of Eternal Rest", "Recommended for naps."),
        ("helmet", "Thinking Cap, Retired", "It has thought enough."),
    ),
}
# Weapons with their own fighting style that also turn up on the grave stones.
LEGENDS = {
    "0e": (("book", "Befriend a Shark in 30 Days", "Contains sharks and... fanfics?!", "A shark will attack after you do!"),
           ("bow", "The En Passanter", "The chess player's ultimate trick.", "+30 percent skill DMG."),
           ("wand", "Wand of Galanb III.", "Government drones... ACTION!", "3 pigeons will aid you in battle!")),
    "0d": (("book", "Diary of Inner Thoughts", "Is it safe to write in there?", "Your Skill reduces enemy ATK twice as much."),
           ("book", "Krita User Manual", "The mental health destroyer.", "Hits make the enemy dizzy.")),
}


BARROW_WEAPONS = {name: story for _, name, story in HEIRLOOMS["Weapons"]}
BARROW_WEAPONS.update({name: story for group in LEGENDS.values() for _, name, story, _ in group})


@dataclass(frozen=True)
class Ware:
    """One thing on a table: its category, saved fields, price and place."""
    category: str
    parts: tuple
    price: int = 0
    slot: int = 0
    odd: bool = False
    sold: bool = False

    @property
    def name(self):
        return self.parts[2]

    @property
    def rarity(self):
        return self.parts[1]

    @property
    def level(self):
        return int(self.parts[3])


def today():
    return datetime.date.today().toordinal()


def item_of(category, parts):
    """The fields as an item, the way the inventory reads them."""
    from Scripts.functions import _parse_inventory_item
    return _parse_inventory_item(list(map(str, parts)), category)


def _worth(category, item):
    if category == "Weapons":
        from Scripts.functions import get_actual_atk, weapon_crit_damage
        return get_actual_atk(item) * (1 + .25 * weapon_crit_damage(item) / 100)
    return item.defense * (1 + item.level_power) ** item.level


def worth(category, parts):
    """How strong an item is at its level. Weapons count their critical hits."""
    return _worth(category, item_of(category, parts))


def _fields(category, kind, rarity, name, level, power, critical, story, ability, growth, *, substat=("None", 0), refine=0, awake=""):
    """The saved fields of an item whose worth at this level is power."""
    if category == "Weapons":
        multiplier = (1 + growth) ** level
        crit_factor = 1 + .25 * critical / 100
        base = max(1, int(power / multiplier / crit_factor))
        if BARROW_WEAPONS.get(name) == story:
            # Equipped attack rounds to an integer. Pick the closest whole
            # base that cannot create extra worth by repeatedly trading.
            if round((base + 1) * multiplier) * crit_factor <= power:
                base += 1
            elif base > 1 and round(base * multiplier) * crit_factor > power:
                base -= 1
        parts = kind, rarity, name, level, base, critical, *substat, story, growth, ability, 0, refine, *((awake,) if awake else ())
    else:
        parts = kind, rarity, name, level, max(.01, int(100 * power / (1 + growth) ** level) / 100), story, ability, 0, growth
    return tuple(map(str, parts))


def _usual_level(category, level):
    """The item level that suits a player, like a reward after a battle."""
    return max(1, min(25, level // 4) if category == "Weapons" else min(20, level // 5))


def price(category, parts, level, wins=WINS):
    """Gold for a ware: a few wins at the player's level, and always more than salvaging returns."""
    from Scripts.functions import item_salvage_rewards

    win = 35 + 12 * level
    rarity = 1 if wins != WINS else RARITIES[parts[1]][2]
    asked = max(win * wins * rarity, item_salvage_rewards(item_of(category, parts), category)[0] * 1.3)
    step = 5 if asked < 1000 else 50
    return int(-(-asked // step) * step)


def _traits():
    from Scripts.encounters import DROP_TRAITS
    return tuple(DROP_TRAITS)


def _batch(player, day):
    """Which delivery of the day lies on the stalls, and which of its wares are sold."""
    feats = getattr(player, "feats", None) or {}
    return (feats.get("goblin_batch", 0), feats.get("goblin_sold", 0)) if feats.get("goblin_day") == day else (0, 0)


def deliveries(player, day=None):
    """How many more deliveries the goblins can fetch today. The first one is already there."""
    return max(0, daily.left(player, "goblin", today() if day is None else day) - 1)


def fetch(player, day=None):
    """Let the goblins bring new goods. Returns whether they still could."""
    day = today() if day is None else day
    if not deliveries(player, day):
        return False
    before, (batch, _) = vars(player).copy(), _batch(player, day)
    try:
        player.feats = {**daily.spent(player, "goblin", day), "goblin_batch": batch + 1, "goblin_sold": 0}
        player.save()
    except OSError:
        _restore(player, before)
        raise
    return True


def _seeded(*words):
    return random.Random("|".join(map(str, words)))


def stock(player, day=None):
    """The six wares of a day: two per category, one of them odd."""
    day = today() if day is None else day
    batch, sold = _batch(player, day)
    rng = _seeded("goblins", day, getattr(player, "name", ""), *([batch] if batch else []))
    odd, place = ODDITIES[rng.randrange(len(ODDITIES))], rng.randrange(STALL)
    wares = []
    for category in CATEGORIES:
        names = rng.sample(GOODS[category], STALL)
        for index in range(STALL):
            slot, level = len(wares), _usual_level(category, player.level)
            rarity = rng.choices(ORDER, CHANCES)[0]
            trait, spread = rng.choice(_traits()), rng.uniform(.94, 1.06)
            kind, name, story = names[index]
            strange = odd.category == category and index == place
            if strange:
                rarity, kind, name, story, trait = "0d", odd.kind, odd.name, odd.story, odd.ability
            growth, critical, _ = RARITIES[rarity]
            if category == "Weapons":
                power = (8 + 3 * player.level) * spread * (1 + growth) ** level * (1 + .25 * critical / 100)
            else:
                power = (5 + player.level * .25) * spread * {"02": .88, "03": 1, "0d": 1.08, "0e": 1.16}[rarity]
                growth = .035
            parts = _fields(category, kind, rarity, name, level, power, critical, story, trait, growth)
            wares.append(Ware(category, parts, price(category, parts, player.level, ODD_WINS if strange else WINS), slot, strange, bool(sold >> slot & 1)))
    return wares


def _restore(player, before):
    vars(player).clear()
    vars(player).update(before)


def buy(player, slot, day=None):
    """Pay for a ware and store it. Returns None when it worked, or 'sold' or 'gold'."""
    from Scripts import functions as api
    from Scripts.achievements import record_feat
    from Scripts.encounters import store_gear
    from Scripts.save_backups import backup_transaction

    day = today() if day is None else day
    ware = stock(player, day)[slot]
    if ware.sold:
        return "sold"
    if player.money < ware.price:
        return "gold"
    before, created = vars(player).copy(), None
    try:
        with backup_transaction(api.PROJECT_ROOT):
            created = store_gear(api.PROJECT_ROOT, (ware.category, ware.parts), getattr(api.setting, "backup_count", 3))
            player.money -= ware.price
            feats = dict(getattr(player, "feats", None) or {})
            batch, sold = _batch(player, day)
            player.feats = {**feats, "goblin_day": day, "goblin_batch": batch, "goblin_used": daily.used(player, "goblin", day), "goblin_sold": sold | 1 << slot}
            record_feat(player, goblin_deals=1, **({f"odd:{ware.name}": 1} if ware.odd else {}))
            player.save()
    except OSError:
        # Nothing is paid unless the item is in the storeroom.
        _restore(player, before)
        if created is not None:
            created.unlink(missing_ok=True)
        raise
    return None


# ------------------------------------------------------------------- trading

@dataclass(frozen=True)
class Holding:
    """One of the player's items, and why it cannot be traded, if it cannot."""
    category: str
    number: int
    parts: tuple
    reason: str = ""

    @property
    def name(self):
        return self.parts[2]


def _path(category, number):
    from Scripts.functions import PROJECT_ROOT
    return PROJECT_ROOT / "Items" / category / f"item{number}.txt"


def _reason(player, category, number, item, identity):
    from Scripts.functions import inv_active_paths, read

    if any(str(read(path, default="none")).strip() == str(number) for path in inv_active_paths(category)):
        return "You are wearing this."
    if getattr(item, "locked", 0):
        return "Locked. You asked to keep it safe."
    if identity and any(reference and reference.get("id") == identity for record in getattr(player, "loadouts", ()) or () if record for reference in record["gear"].values()):
        return "Part of a saved loadout."
    return ""


def holdings(player, category):
    """Every readable item of a category, in inventory order."""
    from Scripts.functions import read_item_record
    from Scripts.sort import ITEM_FILE_PATTERN

    result = []
    for path in _path(category, 1).parent.glob("item*.txt"):
        match = ITEM_FILE_PATTERN.fullmatch(path.name)
        if match is None or path.name != f"item{int(match[1])}.txt":
            continue
        number = int(match[1])
        try:
            line, identity = read_item_record(path)
            parts = tuple(line.strip().split(";;"))
            item = item_of(category, parts)
        except (OSError, ValueError, TypeError, IndexError, UnicodeError):
            continue
        result.append(Holding(category, number, parts, _reason(player, category, number, item, identity)))
    return sorted(result, key=lambda holding: holding.number)


def _identity(parts):
    """What an item is, apart from its lock, so the same item gets the same offers."""
    kept = [part for index, part in enumerate(parts) if index != (11 if len(parts) > 9 else 7)]
    return hashlib.sha256(";;".join(kept).encode()).hexdigest()[:16]


def _alike(category, parts, given, power, name, *, factor=1.0, rarity=None, trait="", critical=None):
    """Another item with the same level, refinement and bonus stat."""
    kind, title, story, *own = name
    same = rarity is None
    rarity = rarity or parts[1]
    if category == "Weapons":
        growth = float(parts[9]) if same else RARITIES[rarity][0]
        critical = float(parts[5]) if critical is None else critical
        extra = dict(substat=(parts[6], parts[7]), refine=given.refine, awake=given.awake)
    else:
        growth, critical, extra = float(parts[8]), 0, {}
    ability = own[0] if own else trait
    return _fields(category, kind, rarity, title, given.level, power * factor, round(critical, 1), story, ability, growth, **extra)


def offers(player, holding, day=None):
    """Three open offers for an item, followed by the one under the cloth."""
    day, category, parts = today() if day is None else day, holding.category, holding.parts
    rng = _seeded("barrow", day, getattr(player, "name", ""), _identity(parts))
    given = item_of(category, parts)
    power = _worth(category, given)
    step = ORDER.index(SIMILAR.get(parts[1], parts[1])) if SIMILAR.get(parts[1], parts[1]) in ORDER else 0
    names = [name for name in HEIRLOOMS[category] if name[1] != parts[2]]
    pool, traits = rng.sample(names, 4), rng.sample(_traits(), 4)
    legends = [name for name in LEGENDS.get(ORDER[step], ()) if category == "Weapons" and name[1] != parts[2]]
    if legends and rng.random() < .5:
        pool[rng.randrange(3)] = rng.choice(legends)
    result = []
    for index in range(3):
        # The same worth in another shape: harder hits, or better critical ones.
        critical = min(max(150, float(parts[5])), max(5, float(parts[5]) * (.7, 1.0, 1.35)[index])) if category == "Weapons" else None
        result.append(_alike(category, parts, given, power, pool[index], trait=traits[index], critical=critical))
    luck = rng.random()
    change = -1 if luck < .25 else 1 if luck < .5 else 0
    change = max(-step, min(len(ORDER) - 1 - step, change))
    under = pool[3]
    better = [name for name in LEGENDS.get(ORDER[step + change], ()) if category == "Weapons"]
    if better and rng.random() < .3:
        under = rng.choice(better)
    result.append(_alike(category, parts, given, power, under, factor=COVERED[change], rarity=ORDER[step + change] if change else None, trait=traits[3]))
    return [Ware(category, fields, slot=index) for index, fields in enumerate(result)]


def cloths(player, day=None):
    """How many covered trades are left today."""
    return daily.left(player, "cloth", today() if day is None else day)


def trade(player, category, number, choice, expected, day=None):
    """Swap an item for an offer. Returns the new Ware, or the reason it did not happen.

    expected is the item the player agreed to give. The new one takes its place
    in the inventory, so no other item changes its number.
    """
    from Scripts import functions as api
    from Scripts.achievements import record_feat
    from Scripts.save_backups import backup_transaction

    day = today() if day is None else day
    holding = next((held for held in holdings(player, category) if held.number == number), None)
    if holding is None or holding.parts != tuple(expected):
        return "That item is not there any more."
    if holding.reason:
        return holding.reason
    covered = choice == 3
    if covered and not cloths(player, day):
        return "No covered trades left. Come back tomorrow."
    ware, path = offers(player, holding, day)[choice], _path(category, number)
    before, content = vars(player).copy(), path.read_text(encoding="utf-8")
    try:
        with backup_transaction(api.PROJECT_ROOT):
            api.write_file(path, ";;".join(ware.parts))
            if covered:
                player.feats = daily.spent(player, "cloth", day)
            record_feat(player, trades=1)
            player.save()
    except OSError:
        # Both items stay where they were.
        _restore(player, before)
        if path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
        raise
    return ware
