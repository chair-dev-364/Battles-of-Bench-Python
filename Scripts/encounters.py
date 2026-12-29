"""Level-scaled encounters, the plans of foes, groups, boss phases and expeditions.

Pure combat helpers live here; screens own navigation and functions.py owns saves.
"""
from dataclasses import dataclass, field, replace
import random

from Scripts.journeys import Journey
from Scripts.sort import ITEM_FILE_PATTERN


# Effects that equipment won in battle can have.
DROP_TRAITS = {
    "Keen Edge": "Main attacks deal 8% more damage.",
    "Mending": "Main attacks restore 2% of maximum HP.",
    "Iron Skin": "Incoming attack damage is reduced by 8%.",
    "Counterweight": "Guarding empowers your next skill by 35% (does not stack).",
    "Quickening": "A critical move brings your next turn 12% closer.",
    "Second Wind": "Potions restore 8% extra maximum HP while below half health.",
}
# Effects of the odd things the goblins sell.
ODD_TRAITS = {
    "Deep Pockets": "Battles pay 10% more gold.",
    "Doormat": "The first hit of every fight is halved.",
    "Pot Lid": "Your guard blocks 10% more.",
    "Right of Way": "Foes in a group hit 8% softer.",
}
# Effects of the unique things that cave bosses leave behind.
TROPHY_TRAITS = {
    "Royal Decree": "The first foe of every fight loses its first move.",
    "Fireproof": "Heavy hits deal 15% less damage.",
    "Chivalry": "Deal 10% more damage to a foe on its own.",
    "Old Age": "Every hit you take softens the next ones by 2%, up to 14%.",
}
# Effects of the things the orc cook makes.
ORC_TRAITS = {
    "Meat Is Meat": "Guarding foes take full damage.",
    "Good Tent": "Start every fight with a shield of 8% health.",
    "Cannot Hear You": "Bad weather in battle no longer bothers you.",
}
# Effects of the things that lie around in the dragon's nest.
NEST_TRAITS = {
    "First Bite": "Deal 12% more damage to foes above 80% health.",
    "Hot Potato": "Guarding a heavy hit gives one more ultimate charge.",
    "Early Night": "You always have the first move.",
}
# Effects of the things the Elder has kept for a visitor who thinks.
RUIN_TRAITS = {
    "Point Made": "Your ultimate deals 15% more damage.",
    "Well Rested": "Potions never slow you down.",
    "Bright Idea": "Start every fight with two ultimate charges.",
}
TRAIT_DESCRIPTIONS = {**DROP_TRAITS, **ODD_TRAITS, **TROPHY_TRAITS, **ORC_TRAITS, **NEST_TRAITS, **RUIN_TRAITS}
# name, HP factor, ATK factor, defense bonus, speed, personality, intention cycle
ROSTER = (
    ("Goblin", .80, .85, 0, 110, "Duelist", ("strike", "counter", "heavy")),
    ("Orc", 1.05, 1.05, 2, 90, "Berserker", ("strike", "strike", "heavy")),
    ("Troll", 1.35, .95, 0, 75, "Regenerator", ("strike", "mend", "heavy")),
    ("Dragon", 1.40, 1.15, 5, 80, "Firebreather", ("strike", "heavy", "guard")),
    ("Dark Knight", 1.15, 1.0, 12, 90, "Sentinel", ("guard", "heavy", "strike")),
    ("Necromancer", 1.0, .90, 2, 95, "Leech", ("drain", "strike", "mend")),
    ("Ancient Dragon", 1.7, 1.2, 8, 70, "Elder", ("heavy", "guard", "drain")),
)
# Foes that only appear beside others.
SKELETON = ("Skeleton", .5, .6, 0, 105, "Rattler", ("strike", "strike", "heavy"))
# Foes that only wait at the bottom of the Troll Caves.
BOSSES = (
    ("Mossy", 1.35, .95, 0, 80, "Polite", ("strike", "heavy", "mend")),
    ("Goblin King", 1.15, .95, 2, 105, "Majesty", ("strike", "counter", "heavy")),
    ("Orc Warchief", 1.3, 1.05, 4, 90, "Berserker", ("strike", "heavy", "strike")),
)
# Foes that only serve in the orc camp.
CAMP = (
    ("Drummer", .55, .6, 0, 100, "Drummer", ("strike", "strike", "guard")),
    ("Shieldbearer", .85, .7, 6, 80, "Shieldbearer", ("strike", "guard", "heavy")),
    ("Brewer", .7, .65, 0, 90, "Brewer", ("strike", "brew", "strike")),
    ("Drum Major", 1.3, 1.0, 3, 95, "Bandleader", ("strike", "heavy", "strike", "guard")),
)
# Foes that only live on Dragon Peak. The last three are one dragon.
PEAK = (
    ("Ember Lizard", .85, .8, 0, 110, "Hot tongue", ("ember", "strike", "ember")),
    ("Mountain Goat", 1.0, .9, 4, 95, "Stubborn", ("strike", "counter", "heavy")),
    ("Dragon Head", 1.0, 1.0, 4, 88, "Bad breath", ("strike", "heavy", "strike")),
    ("Dragon Wings", .62, .5, 0, 100, "Draughty", ("gust",)),
    ("Dragon Tail", .62, .55, 6, 62, "Clumsy", ("heavy",)),
)
# Foes that only live in one region of the Troll Caves.
DEEP = (
    ("Puffball", .7, .75, 0, 88, "Bursting", ("strike", "guard", "strike")),
    ("Mushroom Knight", 1.15, .85, 6, 82, "Growing", ("strike", "guard", "strike", "heavy")),
    ("Pike in Armour", .95, 1.0, 10, 98, "Lunging", ("strike", "strike", "guard", "heavy")),
    ("Bubble Witch", .75, .8, 0, 100, "Bubbly", ("strike", "bubble", "strike")),
    ("Mirror Troll", 1.05, 1.0, 5, 86, "Copycat", ("mirror",)),
    ("Glass Bat", .38, 1.45, 0, 128, "Fragile", ("strike", "strike", "heavy")),
)
# What waits behind some doors of the Elder Ruins.
GUARDIAN = ("Stone Guardian", 1.25, 1.05, 14, 72, "Doorstop", ("strike", "guard", "heavy"))
# What the caves make of a boss: its health and attack compared to an ordinary fight.
BOSS_STRENGTH = {
    "Mossy": (1.3, 1.1), "Goblin King": (1.3, 1.1), "Orc Warchief": (1.25, 1.05), "Dragon": (1.15, 1.0),
    "Dark Knight": (1.3, 1.1), "Necromancer": (1.35, 1.1), "Ancient Dragon": (1.0, .95),
}
# One group for every foe above: its name, the others in it (roster index or
# SKELETON), and what each of them is called.
GANGS = (
    ("Goblin gang", (0, 0), ("Snag", "Grub", "Mogg")),
    ("Orc raiders", (0, 0), ("", "Grub", "Mogg")),
    ("Troll and pet", (0,), ("", "Pet goblin")),
    ("Dragon hoard", (0,), ("", "Coin polisher")),
    ("Night watch", (SKELETON, SKELETON), ("", "Rattles", "Clacks")),
    ("Restless dead", (SKELETON, SKELETON), ("", "Rattles", "Clacks")),
    ("Elder court", (5,), ("", "Court mage")),
)
# Groups that know each other well enough to strike one after another.
DRILLED = ("Goblin gang", "Orc raiders", "Night watch")
DRILL = 1.25  # and how much harder they hit
# What one foe of a group keeps of its health, attack and rewards.
SHARES = {2: (.62, .64, .72), 3: (.46, .5, .55)}
PERSONALITIES = {
    "Duelist": "Its counter hits harder if you repeat your last move.",
    "Berserker": "Deals 25% more damage below 40% health.",
    "Regenerator": "Restores 12% health; a skill or ultimate stops it.",
    "Firebreather": "Mixes heavy attacks with a defensive stance.",
    "Sentinel": "Guards against damage, then prepares a heavy attack.",
    "Leech": "Drain restores half the damage it deals.",
    "Elder": "Slow and durable; heavy attacks, guard and drain.",
    "Polite": "Apologises, and then hits very hard.",
    "Majesty": "Its counter punishes repeated moves. It has staff.",
    "Drummer": "The beat comes two turns sooner while he stands.",
    "Shieldbearer": "Catches half of every blow meant for the others.",
    "Brewer": "Brews something for the others. A skill or ultimate stops it.",
    "Bandleader": "He conducts with a tree trunk.",
    "Hot tongue": "Its embers keep burning for three turns.",
    "Stubborn": "Its counter punishes repeated moves. It also shouts.",
    "Bad breath": "Bites, and breathes fire. Safe behind wings and tail.",
    "Draughty": "Every gust pushes you back in the turn order.",
    "Clumsy": "Slow, with a heavy opening sweep.",
    "Doorstop": "Guards, then hits heavily. It has been a door for a while.",
    "Bursting": "It bursts into poison when it falls. Hold your breath.",
    "Growing": "Every turn, it grows and hits a little harder.",
    "Lunging": "Its first move is always a heavy hit.",
    "Bubbly": "Her bubbles halve the damage the others take. A skill or ultimate stops her.",
    "Copycat": "It answers your last move with the same one.",
    "Fragile": "Made of glass: very weak, very quick, very sharp.",
    "Rattler": "Weak bones, but a heavy third blow.",
}
CONDITIONS = {
    "Clear skies": "Nothing unusual.",
    "Momentum": "+1 class power per attack.",
    "Dry ground": "Healing is 25% weaker.",
    "Crosswind": "Fast foes, stronger Guard.",
    "Rising heat": "Foes hit harder each turn.",
}


@dataclass(frozen=True)
class Plan:
    """What a foe does on its next turn."""
    icon: str
    name: str
    advice: str
    power: float = 1.0
    # Whether a skill or an ultimate stops it.
    fragile: bool = False

    @property
    def hits(self):
        return self.power > 0


PLANS = {
    "strike": Plan("⚔", "Strike", "An ordinary hit."),
    "heavy": Plan("✹", "Heavy hit", "Guard it, or stop it with a skill or ultimate.", 2.2, True),
    "counter": Plan("↺", "Counter", "Hits 50% harder if your last two moves are the same."),
    "mend": Plan("✚", "Mend", "Restores 12% health. A skill or ultimate stops it.", 0, True),
    "brew": Plan("✚", "Brew", "Heals the others by 10%. A skill or ultimate stops it.", 0, True),
    "bubble": Plan("○", "Bubbles", "Shields the others until their next move. A skill or ultimate stops it.", 0, True),
    "mirror": Plan("◈", "Mirror", "It waits for your next move, and copies it."),
    "guard": Plan("◇", "Guard", "Takes half damage until its next move.", 0),
    "drain": Plan("♥", "Drain", "Heals itself for half of what it deals. Guard it."),
    "gust": Plan("➟", "Gust", "Pushes you back in the turn order. Guard it to stand firm."),
    "ember": Plan("▲", "Ember", "Burns you for three turns. Guard it to stay cool."),
    "asleep": Plan("☾", "Asleep", "It snores. Its blanket catches most of every blow.", 0),
    "staggered": Plan("✶", "Staggered", "It loses its next move.", 0),
}
COUNTERED = 1.5
GUST = 25  # percent of a turn that a gust pushes the hero back
EMBER, EMBER_TURNS = 3, 3  # percent of full health an ember takes at the start of a turn, and for how long


@dataclass(frozen=True)
class Phase:
    """How a strong foe fights on once half of its health is gone."""
    name: str
    story: str
    cycle: tuple
    speed: float = 1.0
    defense: int = 0
    condition: str = ""
    raises: int = 0
    # Who comes when somebody is called.
    crew: tuple = ()


PHASES = {
    "Dragon": Phase("Taking flight", "The dragon takes to the air!", ("heavy", "strike", "strike"), speed=1.1),
    "Dark Knight": Phase("No more armour", "The knight throws off its heavy armour!", ("strike", "strike", "heavy"), speed=1.2, defense=-10),
    "Necromancer": Phase("Rise again", "Two skeletons climb out of the ground!", ("mend", "drain", "strike"), raises=2),
    "Ancient Dragon": Phase("The sky burns", "The Ancient Dragon calls the heat down!", ("heavy", "drain", "strike"), condition="Rising heat"),
    "Mossy": Phase("A short sit-down", "Mossy sits down on the bench. “Just a moment, please.”", ("mend", "heavy", "strike", "heavy")),
    "Goblin King": Phase("GUARDS!", "Two royal guards arrive, slightly late!", ("heavy", "strike", "counter"), raises=2, crew=((ROSTER[0], "Sir Snag"), (ROSTER[0], "Sir Grub"))),
    "Orc Warchief": Phase("War drums", "Somewhere behind the rocks, the drums begin!", ("heavy", "strike", "strike"), speed=1.1, condition="Rising heat"),
}
GANG_CHANCE = .35
FORCE = .108  # what an ordinary hit costs, as a share of the health a hero of that level starts with
DIFFICULTIES = ("Easy", "Normal", "Hard", "Extreme")


def base_health(level):
    level = max(1, min(100, int(level)))
    return round(50 + (level - 1) * 20 + (level - 1) * (level + 2) / 4)


def _foe(row, level, factory, difficulty, stage=0, condition="Clear skies", share=(1, 1, 1), title=""):
    from Scripts.battle import apply_difficulty
    level = max(1, min(100, int(level)))
    name, hp, atk, defense, speed, personality, cycle = row
    pressure = 1 + .09 * stage
    enemy = factory(
        name=name, title=title, level=level,
        hp=max(1, round((18 * level + 6) * (3.2 + .08 * level) * hp * pressure * share[0])),
        attack=max(1, round(base_health(level) * FORCE * atk * pressure * share[1], 2)),
        defense=min(40, 4 + level * .16 + defense), speed=speed,
        xp_reward=round((12 + level * 3) * (1 + .15 * stage) * share[2]),
        gold_reward=round((35 + level * 12) * (1 + .25 * stage) * share[2]),
        personality=personality, intent_cycle=cycle, intent_index=0, intent=cycle[0],
        condition=condition, actions_taken=0, guarding=False, repeated_action=False,
        # Only a foe that fights alone changes at half health.
        phase=0 if name in PHASES and share[0] == 1 else None, summoner=None,
    )
    apply_difficulty(enemy, difficulty)
    if condition == "Crosswind":
        enemy.speed = round(enemy.speed * 1.12, 1)
    enemy.max_hp = enemy.hp
    enemy.av = 0
    return enemy


def boss_row(name):
    """The values of a foe that can wait at the bottom of the caves."""
    return next(row for row in (*BOSSES, *CAMP, *PEAK, *DEEP, GUARDIAN, *ROSTER) if row[0] == name)


def scaled_enemy(index, level, factory, difficulty=1, stage=0, condition="Clear skies"):
    return _foe(ROSTER[index % len(ROSTER)], level, factory, difficulty, stage, condition)


def scaled_gang(index, level, factory, difficulty=1, stage=0, condition="Clear skies"):
    """A foe with its company. Returns the leader, whose fight holds everyone."""
    from Scripts.Classes.fight import Fight
    index %= len(ROSTER)
    name, crew, titles = GANGS[index]
    rows = [ROSTER[index], *(row if row is SKELETON else ROSTER[row] for row in crew)]
    foes = [_foe(row, level, factory, difficulty, stage, condition, SHARES[len(rows)], title) for row, title in zip(rows, titles)]
    for place, foe in enumerate(foes):
        # A group never plans the same thing all at once.
        foe.intent_index = place % len(foe.intent_cycle)
        foe.intent = foe.intent_cycle[foe.intent_index]
        foe.av = -18 * place
    fight = Fight(foes, name)
    if name in DRILLED:
        fight.march()
        for foe in fight.foes:
            foe.attack = round(foe.attack * DRILL, 2)
    return fight.foes[0]


ROAD_FORCE = (.62, 1, 1.35, 1.13, 1.30, .98, 1.28)
GANG_FORCE = (.42, .28, 1.95, 1.85, 1.50, 1.95, 1.80)
# Leave room for health stars without softening the dragon and knight fights.
LIGHTER_HITS = {"Goblin", "Orc", "Troll", "Necromancer"}
ROAD_PAY = {row[0]: factor for row, factor in zip(ROSTER, (1, 1.2, 1.4, 1.75, 1.6, 1.65, 2.1))}
DIFFICULTY_PAY = (.85, 1, 1.25, 1.6)


def road_foe(index, level, factory, difficulty=1, stage=0, condition="Clear skies", *, group=False):
    """Road pressure belongs to the whole encounter, never to regional foes or summons."""
    from math import floor
    from Scripts.Classes.fight import fight_of

    make = scaled_gang if group else scaled_enemy
    index %= len(ROSTER)
    leader = make(index, level, factory, difficulty, stage, condition)
    if level >= 100:
        return leader
    opening = min(1, (level - 1) / 8)
    progress = (level - 1) / 98
    force = (GANG_FORCE if group else ROAD_FORCE)[index]
    # On Hard the extra health and speed already extend these shorter fights.
    if not group and difficulty == 2 and index in (0, 5):
        force *= .67
    pressure = (.35 * opening + 1.15 * progress) * force
    if stage:
        pressure *= .10 + .74 * progress
    elif difficulty == 3:
        pressure *= .66 + .24 * progress
    speed = (1 + .39 * progress) * (1 + .12 * opening if index == 2 else 1)
    if group and index >= 2:
        pressure *= 1 + .25 * progress
    if not group and not stage and difficulty in (1, 2) and index in (3, 4):
        speed *= 1 + (.12 if difficulty == 1 else .02) * opening
    attack = 1 + pressure
    if not group and not stage and difficulty in (1, 2) and leader.name in LIGHTER_HITS:
        attack *= .75
    for foe in fight_of(leader).foes:
        foe.speed = round(foe.speed * speed, 1)
        foe.attack = round(foe.attack * attack, 2)
        premium = ROAD_PAY.get(foe.name, 1) * DIFFICULTY_PAY[difficulty]
        foe.loss_xp = foe.xp_reward
        foe.xp_reward = round(foe.xp_reward * premium)
        foe.gold_reward = round(foe.gold_reward * premium)
        if not group and not stage and difficulty == 1:
            power = PLANS["heavy"].power
            if foe.personality == "Berserker":
                power *= 1.25
            phase = PHASES.get(foe.name)
            if condition == "Rising heat" or phase and phase.condition == "Rising heat":
                power *= 1.24
            foe.attack = min(foe.attack, floor(90 * base_health(level) / power) / 100)
    return leader


def scaled_locals(names, level, factory, difficulty=1, condition="Clear skies", name=""):
    """One foe of a cave region, or two of them together. Returns the leader."""
    from Scripts.Classes.fight import Fight
    foes = [_foe(boss_row(kind), level, factory, difficulty, 0, condition, SHARES[len(names)] if len(names) > 1 else (1, 1, 1)) for kind in names]
    for place, foe in enumerate(foes):
        foe.av = -18 * place
        if foe.personality == "Lunging":
            # One lunge, and then the usual order from its start.
            foe.intent, foe.intent_index = "heavy", -1
    Fight(foes, name if len(foes) > 1 else "")
    return foes[0]


def plan_of(enemy):
    plan = PLANS.get(getattr(enemy, "intent", "strike"), PLANS["strike"])
    if plan.fragile and getattr(enemy, "stubborn", False) and getattr(enemy, "shaken", False):
        return replace(plan, advice="Guard it. It will not be stopped twice in a row.", fragile=False)
    return plan


def plan_power(enemy, calm=False):
    """How hard the planned attack hits, compared to an ordinary one. calm ignores the weather."""
    power = plan_of(enemy).power or 1
    if getattr(enemy, "intent", "") == "counter" and getattr(enemy, "repeated_action", False):
        power = COUNTERED
    if getattr(enemy, "personality", "") == "Berserker" and enemy.hp < enemy.max_hp * .4:
        power *= 1.25
    if getattr(enemy, "condition", "") == "Rising heat" and not calm:
        power *= 1 + min(.24, .04 * getattr(enemy, "actions_taken", 0))
    return power


def interrupt(enemy, move):
    """Stop a fragile plan with a skill or an ultimate. Returns whether it worked."""
    if move not in ("skill", "ult") or not plan_of(enemy).fragile:
        return False
    enemy.intent = "staggered"
    return True


def touch(player, enemy, guarded):
    """What a landed hit does besides its damage. Returns a few words about it."""
    if guarded:
        return ""
    intent = getattr(enemy, "intent", "")
    if intent == "gust":
        player.av = getattr(player, "av", 0) - GUST
        return "You are blown back."
    if intent == "ember":
        player.embers = EMBER_TURNS
        return "You are on fire, a little."
    return ""


def smoulder(player):
    """Embers bite at the start of the hero's turn, but never take the last point. Returns the damage."""
    if not getattr(player, "embers", 0):
        return 0
    player.embers -= 1
    burned = min(max(0, player.hp - 1), max(1, round(player.total_hp * EMBER / 100)))
    player.hp -= burned
    return burned


def finish_action(enemy):
    """Move on to the foe's next plan."""
    enemy.actions_taken = getattr(enemy, "actions_taken", 0) + 1
    enemy.shaken = getattr(enemy, "intent", "") == "staggered"
    grow(enemy)
    cycle = getattr(enemy, "intent_cycle", ("strike",))
    enemy.intent_index = (getattr(enemy, "intent_index", 0) + 1) % len(cycle)
    enemy.intent = cycle[enemy.intent_index]
    if getattr(enemy, "tripped", False):
        # Somebody left a banana peel.
        enemy.tripped, enemy.intent = False, "staggered"


def mend(enemy, amount):
    """Heal a foe and return how much it really gained."""
    gained = max(0, min(enemy.max_hp - enemy.hp, round(amount)))
    enemy.hp += gained
    return gained


def brew(enemy):
    """Heal everyone beside a Brewer, or himself when he is alone. Returns (foe, gained) pairs."""
    from Scripts.Classes.fight import fight_of
    return [(foe, mend(foe, foe.max_hp * .1)) for foe in fight_of(enemy).others(enemy) or [enemy]]


def bubble(enemy):
    """Put everyone beside a Bubble Witch behind a guard, or herself when she is alone. Returns the foes."""
    from Scripts.Classes.fight import fight_of
    shielded = fight_of(enemy).others(enemy) or [enemy]
    for foe in shielded:
        foe.guarding = True
    return shielded


def mirror(enemy, move):
    """A Mirror Troll plans what the hero just did."""
    if getattr(enemy, "personality", "") == "Copycat" and enemy.intent != "staggered":
        enemy.intent = {"skill": "drain", "ult": "heavy", "guard": "guard"}.get(move, "strike")


def grow(enemy):
    """A Mushroom Knight gets a little larger with every turn."""
    if getattr(enemy, "personality", "") == "Growing" and enemy.actions_taken < 12:
        enemy.attack = round(enemy.attack * 1.05, 2)


def harden(cycle):
    """The same plans, but with every hit a heavy one."""
    return tuple("heavy" if PLANS[intent].hits else intent for intent in cycle)


def next_phase(enemy):
    """The phase a foe enters now, or None. Nothing is changed yet."""
    if getattr(enemy, "phase", None) != 0 or not 0 < enemy.hp <= enemy.max_hp * getattr(enemy, "turning", .5):
        return None
    return PHASES[enemy.name]


def enter_phase(enemy):
    """Change how a foe fights for the rest of the battle. Returns the foes it raised."""
    phase = PHASES[enemy.name]
    enemy.phase, enemy.guarding = 1, False
    cycle = harden(phase.cycle) if getattr(enemy, "stubborn", False) else phase.cycle
    enemy.intent_cycle = cycle
    if enemy.intent == "staggered" and getattr(enemy, "level", 1) < 100:
        enemy.intent_index = -1
    else:
        enemy.intent_index, enemy.intent = 0, cycle[0]
    enemy.speed = round(enemy.speed * phase.speed, 1)
    enemy.defense = max(0, enemy.defense + phase.defense)
    if phase.condition:
        enemy.condition, enemy.actions_taken = phase.condition, 0
    raised = []
    for row, name in (phase.crew or ((SKELETON, "Rattles"), (SKELETON, "Clacks")))[:phase.raises]:
        foe = _foe(row, enemy.level, type(enemy), DIFFICULTIES.index(getattr(enemy, "difficulty", "Normal")), 0, enemy.condition, (.3, .45, 0), name)
        foe.summoner, foe.av = enemy, -30 * (len(raised) + 1)
        enemy.fight.join(foe)
        raised.append(foe)
    return raised


def guard_key(used):
    """A free key for the Guard move."""
    return next(key for key in ("g", "v", "c", "x", "f9", "f10", "f11", "f12") if key not in used)


def equipped_traits(*equipment):
    result = set()
    for item in equipment:
        ability = str(getattr(item, "ability", ""))
        name = str(getattr(item, "name", ""))
        for trait in TRAIT_DESCRIPTIONS:
            if ability == trait or name.startswith(trait + " "):
                result.add(trait)
    return result


def healing_factor(enemy, player=None):
    calm = "Cannot Hear You" in getattr(player, "combat_traits", ())
    return .75 if getattr(enemy, "condition", "") == "Dry ground" and not calm else 1.0


@dataclass
class Expedition(Journey):
    """Unbanked gold and gear are lost on defeat/forfeit; XP is always secured."""
    length: int
    route: list
    conditions: list
    stage: int = 0
    gold: int = 0
    gear: list = field(default_factory=list)
    rewarded_stages: set = field(default_factory=set)
    active: bool = True
    # The stages where a whole group waits.
    gangs: set = field(default_factory=set)

    @classmethod
    def create(cls, first, rng=random):
        length = rng.randint(3, 5)
        return cls(length, [first] + [rng.randrange(len(ROSTER)) for _ in range(length - 1)],
                   [rng.choice(tuple(CONDITIONS)) for _ in range(length)],
                   gangs={stage for stage in range(1, length) if rng.random() < GANG_CHANCE})

    def foe(self, stage, level, factory, difficulty=1):
        """The opponent of a stage, or the leader of its group."""
        return road_foe(self.route[stage], level, factory, difficulty, stage, self.conditions[stage],
                        group=stage in self.gangs)

    @property
    def complete(self):
        return self.stage + 1 >= self.length

    def reward(self, gold):
        if self.stage in self.rewarded_stages:
            return False
        self.gold += max(0, int(gold))
        self.rewarded_stages.add(self.stage)
        return True

    def advance(self):
        if self.complete or self.stage not in self.rewarded_stages:
            return False
        self.stage += 1
        return True

    def warning(self):
        return f"You lose {self.gold} carried gold and {len(self.gear)} unbanked gear.", super().warning()[1]

    def fall(self):
        return self.gold, len(self.gear)

    def abandon(self):
        self.gold = 0
        self.gear.clear()
        self.active = False


def potion_rules(level, run):
    if level < 100 and (run is None or isinstance(run, Expedition)):
        return 20, 3
    return 24, 2


def rest_percent(level):
    return 25 if level < 100 else 30


def gear_drop(level, rng=random):
    category = rng.choice(("Weapons", "Bodywear", "Helmets"))
    trait = rng.choice(tuple(DROP_TRAITS))
    noun = {"Weapons": "Blade", "Bodywear": "Coat", "Helmets": "Helm"}[category]
    item_level = max(1, min(25 if category == "Weapons" else 20, int(level) // (4 if category == "Weapons" else 5)))
    name = f"{trait} {noun}"
    if category == "Weapons":
        parts = ["sword", "03", name, item_level, 8 + 3 * level, 25, "None", 0,
                 f"{trait} expedition weapon.", .04, trait, 0, 0]
    else:
        parts = ["bodywear" if category == "Bodywear" else "helmet", "03", name, item_level,
                 round((5 + level * .25) / 1.035 ** item_level, 2), f"{trait} expedition equipment.", trait, 0, .035]
    return category, tuple(map(str, parts))


def store_gear(root, drop, backup_count=3, *, allocation=None):
    """Append a drop using the existing item format; never overwrite an item."""
    from Scripts.save_backups import backup_before_write
    category, parts = drop
    folder = root / "Items" / category
    folder.mkdir(parents=True, exist_ok=True)
    occupied = None
    if allocation is not None:
        if category not in allocation:
            occupied = set()
            for item in folder.iterdir():
                match = ITEM_FILE_PATTERN.fullmatch(item.name)
                if match is not None and match[1] == str(int(match[1])):
                    occupied.add(int(match[1]))
            allocation[category] = occupied, 1
        occupied, index = allocation[category]
    else:
        index = 1
    while True:
        if occupied is not None and index in occupied:
            index += 1
            continue
        path = folder / f"item{index}.txt"
        created = False
        try:
            if not path.exists():
                backup_before_write(root, path, ";;".join(parts), backup_count)
            with path.open("x", encoding="utf-8") as file:
                created = True
                file.write(";;".join(parts))
            if occupied is not None:
                occupied.add(index)
                allocation[category] = occupied, index + 1
            return path
        except FileExistsError:
            index += 1
        except OSError:
            if created:
                path.unlink(missing_ok=True)
            raise
