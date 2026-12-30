"""How each class fights: resources, status effects and damage.

``DuelState`` belongs to one encounter. It holds no screen or save code, so a
whole fight can be simulated by calling ``strike``, ``suffer`` and ``endure``.
"""
from dataclasses import dataclass, field
import random

from Scripts import potions
from Scripts.awakening import edge_of
from Scripts.Classes.companions import DIZZY_LIMIT, DRUM, LADDER, OPINION, PASSANT
from Scripts.Classes.fight import BEAT_POWER, SPLASH, cover_of, fight_of, on_beat
from Scripts.Classes.roster import MOVES, class_of, learned, mastery, rank

CHARGE = 5
POISON, POISON_TURNS = 14, 3
BURN, BURN_TURNS, BURN_LIMIT = 6, 3, 3
SHATTER, FROST_PUSH = 14, 10
WEAKEN, WEAK_HITS = 10, 2
ARROWS = 5
STRIKE_HEAL, DAWN_HEAL = 1, 5
GUARD, WIND_GUARD, BEAT_GUARD = 50, 65, 75  # percent of a hit the Guard move stops, in crosswind, and raised on a drum beat
POT_LID = 10  # what a cooking pot adds to that
FOE_GUARD = 50
COUNTERWEIGHT = 35
OIL, OIL_TURNS = 5, 3  # percent of full health that burning oil takes, and for how long
TENT = 8  # percent of health a folded tent holds back at the start of a fight


@dataclass
class Marks:
    """What one foe suffers from."""
    poison: int = 0
    burns: int = 0
    burning: int = 0
    oil: int = 0
    weakened: int = 0
    dizzy: int = 0
    # Turns left of every open wound.
    bleeding: list = field(default_factory=list)


def _mark(name):
    return property(lambda state: getattr(state.marks, name), lambda state, value: setattr(state.marks, name, value))


@dataclass
class Strike:
    """What one move did. hits holds (damage, critical) for every separate blow.

    splash holds (foe, damage) for everyone else an ultimate reached.
    """
    hits: list = field(default_factory=list)
    healing: float = 0
    push: float = 0
    notes: list = field(default_factory=list)
    splash: list = field(default_factory=list)
    # (Shieldbearer, damage) that was caught for others.
    caught: tuple = ()

    @property
    def damage(self):
        return sum(amount for amount, _ in self.hits)

    @property
    def critical(self):
        return any(critical for _, critical in self.hits)


@dataclass
class Guard:
    """How one enemy hit was softened. counter is percent damage dealt in return."""
    prevented: int = 0
    counter: int = 0
    kind: str = ""
    saved: bool = False
    # The part that the Guard move stopped.
    blocked: int = 0
    # Percent of health the hero rises again with, when saved.
    rescue: int = 0
    # Damage that goes straight back to the foe, and what else happened.
    returned: int = 0
    note: str = ""


class DuelState:
    """The hero's side of a fight. poison, burns and the like belong to the foe faced last."""
    poison, burns, burning, weakened, dizzy = map(_mark, ("poison", "burns", "burning", "weakened", "dizzy"))

    def __init__(self, player, carried=None):
        self.marks, self.marked = Marks(), []
        self.hero = class_of(player)
        self.at_cap = getattr(player, "level", 1) >= 100
        self.kind = self.hero.key
        self.ranks = learned(player)
        self.mastery = mastery(player, self.ranks)
        self.levels = {move: rank(player, move, self.ranks) for move in MOVES}
        self.limit = self.hero.limit
        self.resolve = self.talent("power_right" if self.kind != "warrior" else "power_crown")
        self.ultimate = 0
        if carried is not None and carried.kind == self.kind:
            self.resolve, self.ultimate = max(self.resolve, carried.resolve), carried.ultimate
        self.cooldown = 0
        self.previous = ""
        self.armed = self.braced = False
        self.swings = self.moves = self.ultimates = 0
        self.exposed = 0
        self.guarding = self.counterweight = False
        self.gift = getattr(player, "gift", "")
        # What an awakened weapon does.
        self.edge = edge_of(player)
        self.ward = 0
        # What is left of a folded tent.
        self.tent = 0
        # Whether the raised guard was raised on a beat, and what the hero swore not to do.
        self.firm, self.vows = False, frozenset()
        self.rescued = self.welcomed = False
        self.reread = 0
        self.hurt = 0
        # Buffs of a trip into the caves. Everywhere else there are none.
        self.boons = getattr(player, "boons", None)

    def pitch_tent(self, player):
        """Set up a folded tent once health and equipment are known."""
        self.tent = round(player.total_hp * TENT / 100) if "Good Tent" in getattr(player, "combat_traits", ()) else 0

    # ----------------------------------------------------------------- foes

    def marks_of(self, enemy):
        """What a foe suffers from. The first foe takes over what was set before it."""
        for foe, marks in self.marked:
            if foe is enemy:
                return marks
        marks = Marks() if self.marked else self.marks
        self.marked.append((enemy, marks))
        return marks

    def face(self, enemy):
        self.marks = self.marks_of(enemy)

    # ------------------------------------------------------------ strengths

    def talent(self, key):
        """What the learned ranks of a star add up to."""
        return self.hero.star(key).amount * self.ranks.get(key, 0)

    def power(self, move):
        """Percent of attack this move deals."""
        skill = self.hero.moves[move]
        return skill.base + skill.step * (self.levels[move] - 1)

    @property
    def full(self):
        """How many charges an ultimate needs."""
        return self.boons.full if self.boons else CHARGE

    @property
    def boost(self):
        """Percent the armed class power adds to a move."""
        base = 10 + 2 * (self.mastery - 1)
        return base + (0 if self.kind == "ranger" else self.talent("power_root"))

    @property
    def block(self):
        """Percent of the next hit that Brace, Sidestep or Blessing stops."""
        if self.kind == "warrior":
            own = 20 + 3 * (self.mastery - 5) if self.mastery >= 5 else 0
        else:
            own = {"ranger": 22 if self.at_cap else 27, "paladin": 10, "mage": 0}[self.kind]
            if self.kind != "mage":
                own += self.mastery - 1
        return own + (self.talent("power_left") if self.kind != "mage" else 0)

    @property
    def riposte(self):
        """Percent damage of the answer to a blocked hit."""
        if self.kind == "warrior":
            own = 50 + 20 * (self.mastery - 9) if self.mastery >= 9 else 0
            return own + self.talent("power_right")
        return self.talent("power_crown") if self.kind in ("mage", "paladin") else 0

    @property
    def barrier(self):
        """Percent of full health that a fresh Arcane Ward holds."""
        return (5 if self.at_cap else 4) + .4 * (self.mastery - 1) + self.talent("power_left") if self.kind == "mage" else 0

    @property
    def rest(self):
        """Other moves needed before the skill is ready again."""
        return 2 - (int(self.talent("skill_crown")) if self.kind != "ranger" else 0)

    @property
    def arrows(self):
        return ARROWS + int(self.talent("ult_right"))

    @property
    def weakness(self):
        """Percent the foe's hits lose right now."""
        diary = self.gift == "diary"
        if self.kind == "paladin":
            return (WEAKEN + self.talent("skill_left")) * (2 if diary else 1) if self.weakened else 0
        numb = self.talent("skill_right") if self.kind == "ranger" and self.poison else 0
        return numb + (WEAKEN if diary and self.weakened else 0)

    def available(self, move):
        return self._ready(move) and not self.forbidden(move)

    def _ready(self, move):
        return {"attack": True, "guard": True, "skill": self.cooldown == 0, "ult": self.ultimate >= self.full,
                "empower": self.resolve >= self.limit}[move]

    def _sworn_off(self, move):
        return (move in self.vows or "again" in self.vows and move == self.previous
                or "crit" in self.vows and move == "empower" and self.kind == "ranger")

    def forbidden(self, move):
        """Whether a vow stands against a move. When nothing else is left, a plain attack breaks none."""
        if not self.vows or not self._sworn_off(move):
            return False
        return move != "attack" or any(self._ready(other) and not self._sworn_off(other) for other in ("skill", "ult", "guard"))

    # ------------------------------------------------------------- striking

    def reach(self, player, enemy):
        """What a plain hit of 100% attack does to a foe right now."""
        damage = max(0, int(player.total_dmg * (100 - enemy.defense) / 100)) * (1 + self.marks_of(enemy).dizzy / 100)
        body = fight_of(enemy).body
        if body is not None:
            damage *= body.shelter(enemy)
        return damage * (1 - FOE_GUARD / 100) if self._blocked(player, enemy) else damage

    def _blocked(self, player, enemy):
        return getattr(enemy, "guarding", False) and "Meat Is Meat" not in getattr(player, "combat_traits", ())

    def damage(self, player, enemy, move):
        """Damage of a move right now, before criticals and rounding."""
        self.face(enemy)
        defense = enemy.defense
        if self.kind == "warrior" and move == "skill":
            defense *= max(0, 50 - self.talent("skill_left")) / 100
        if self.boons:
            defense *= 1 - self.boons.pierce(move) / 100
        power = self.power(move)
        if self.edge:
            defense *= 1 - self.edge.pierce(self) / 100
            power = self.edge.base(self, move, power) * self.edge.times(self, enemy, move)
        damage = max(0, int(player.total_dmg * (100 - defense) / 100)) * power / 100
        if self.armed and self.kind != "ranger":
            damage *= 1 + self.boost / 100
        if self._blocked(player, enemy) and not (self.kind == "warrior" and move == "skill"):
            damage *= 1 - FOE_GUARD / 100
        if move == "skill":
            damage *= (1 + COUNTERWEIGHT / 100 if self.counterweight else 1) * (1 + PASSANT / 100 if self.gift == "passant" else 1)
        if self.dizzy:
            damage *= 1 + self.dizzy / 100
        if move == "attack" and "Keen Edge" in getattr(player, "combat_traits", ()):
            damage *= 1.08
        if move == "ult" and "Point Made" in getattr(player, "combat_traits", ()):
            damage *= 1.15
        if "First Bite" in getattr(player, "combat_traits", ()) and enemy.hp > enemy.max_hp * .8:
            damage *= 1.12
        body = fight_of(enemy).body
        if body is not None:
            damage *= body.shelter(enemy)
        crowded = fight_of(enemy).crowded and bool(fight_of(enemy).others(enemy))
        if self.boons:
            damage *= (1 + self.boons.power(player, self, enemy, move, crowded) / 100) * self.boons.times(player, self, enemy, move)
        if not crowded and "Chivalry" in getattr(player, "combat_traits", ()):
            damage *= 1.1
        if self.gift == "drum" and (self.moves % 4 == 3 or self.moves % 2 and self.edge and self.edge.key == "drummer"):
            damage *= 1 + DRUM / 100
        if on_beat(enemy):
            damage *= 1 + BEAT_POWER / 100
        if cover_of(enemy) is not None:
            damage /= 2
        damage *= potions.might(player)
        extra = self.exposed
        if self.kind == "warrior" and move == "attack" and self.previous not in ("", "attack"):
            extra += self.talent("attack_left")
        elif self.kind == "ranger" and self.poison:
            extra += self.talent("skill_crown")
        elif self.kind == "mage" and move == "skill":
            extra += self.burns * (SHATTER + self.talent("skill_right"))
        return damage * (1 + extra / 100) if extra else damage

    def chance(self, player, move):
        """Critical chance of a move in percent."""
        if "crit" in self.vows:
            return 0
        if self.kind == "ranger" and self.armed:
            return 100
        extra = self.talent("ult_left") if move == "ult" and self.kind != "paladin" else 0
        if self.kind == "ranger" and move == "attack":
            extra = 10 + self.talent("attack_left")
        return getattr(player, "crit_rate", 0) + extra + potions.aim(player)

    def _blows(self, move, damage, roll):
        """Split a move into its separate blows."""
        if self.kind == "ranger" and move == "ult":
            return [damage / ARROWS] * self.arrows
        blows = [damage]
        if move == "attack":
            third = self.swings % 3 == 2
            if self.kind in ("warrior", "paladin") and third and self.talent("attack_crown"):
                blows.append(damage * self.talent("attack_crown") / 100)
            if self.kind == "ranger" and self.talent("attack_right") and roll() * 100 < self.talent("attack_right"):
                blows.append(damage)
        if self.kind == "mage" and move == "ult" and self.talent("ult_crown"):
            blows.append(damage * self.talent("ult_crown") / 100)
        return blows + (self.boons.blows(move, damage) if self.boons else [])

    def strike(self, player, enemy, move, roll=random.random, others=()):
        """Use a move, update every resource and return its Strike.

        An ultimate also reaches the others, for a part of its damage.
        """
        result = Strike()
        self.face(enemy)
        chance, bonus = self.chance(player, move), getattr(player, "crit_damage", 0)
        empowered = self.armed
        if self.kind == "ranger" and empowered:
            bonus += self.boost + self.talent("power_root")
        boons, edge, first = self.boons, self.edge, []
        def land(blow, foe):
            aim = chance + (boons.aim(self, foe, move) if boons else 0) + (edge.aim(foe) if edge and "crit" not in self.vows else 0)
            critical = roll() * 100 < aim
            if not critical:
                return max(1, round(blow)), False
            more = 1 + (bonus + (boons.sharp(foe) if boons else 0)) / 100
            if boons and aim > 100 and boons.gift("eyes", 6) and roll() * 100 < aim - 100:
                more *= more
            if boons and boons.best("tooth") and not boons.crits and not first:
                first.append(foe)
                more *= 2
            return max(1, round(blow * more)), True
        reach = (LADDER if self.gift == "ladder" else SPLASH) if move == "ult" else 0
        reach = max(reach, boons.reach(move) if boons else 0, edge.reach(self, move) if edge else 0)
        for foe in others if reach else ():
            blows = self._blows(move, self.damage(player, foe, move) * reach / 100, roll)
            result.splash.append((foe, sum(land(blow, foe)[0] for blow in blows)))
            self._daze(1)
        result.hits = [land(blow, enemy) for blow in self._blows(move, self.damage(player, enemy, move), roll)]
        if edge:
            result.hits += edge.blows(move, result.hits)
        if boons:
            boons.finish(player, enemy, result, others)
        for foe, damage in ((enemy, result.damage), *result.splash):
            # Half of every blow for the others was already taken off. Here it lands.
            bearer = cover_of(foe)
            if bearer is not None:
                result.caught = bearer, damage + (result.caught[1] if result.caught else 0)
        if self._daze(len(result.hits)):
            result.notes.append(f"Dizzy ×{self.dizzy}.")
        self.exposed = 0
        if move == "skill":
            self.counterweight = False
            if self.gift == "diary" and self.kind != "paladin":
                self.weakened = WEAK_HITS
                result.notes.append(f"Its next {WEAK_HITS} hits are weaker.")
        if self.boons:
            self.boons.struck(player, self, enemy, move, result, roll, others)
        if edge:
            edge.moved(self.previous, move)
        self._spend(player, move, empowered, result, int(getattr(enemy, "condition", "") == "Momentum"))
        self.moves += 1
        self.ultimates += move == "ult"
        if self.boons:
            self.boons.rested(self, move, roll, strike=result, empowered=empowered)
            player.av = getattr(player, "av", 0) + self.boons.haste(move)
        getattr(self, f"_after_{self.kind}")(player, move, empowered, result, roll)
        if edge:
            edge.struck(player, self, move, result, empowered, roll)
        return result

    def _daze(self, hits):
        """Color theory makes the faced foe dizzier with every hit."""
        if self.gift != "dizzy":
            return False
        self.dizzy = min(DIZZY_LIMIT, self.dizzy + hits)
        return True

    def guard(self, player, beat=False):
        """Spend the turn behind a raised guard. On a beat it is firmer and builds more power."""
        self.guarding, self.firm = True, beat
        self.resolve = min(self.limit, self.resolve + 2 + beat)
        if self.edge:
            self.edge.primed = True
        if self.boons:
            self.boons.guarded(player, self)
            player.av = getattr(player, "av", 0) + self.boons.haste("guard")
        self.ultimate = min(self.full, self.ultimate + 1)
        self.cooldown = max(0, self.cooldown - 1)
        self.previous = "guard"
        self.counterweight = "Counterweight" in getattr(player, "combat_traits", ())

    def _spend(self, player, move, empowered, result, windfall=0):
        if empowered:
            self.resolve, self.armed = 0, False
            self.braced = self.block > 0 or self.kind == "warrior" and self.riposte > 0
            if self.kind == "mage":
                self.ward = round(player.total_hp * self.barrier / 100)
        switched = bool(self.previous) and self.previous != move
        gain = (2 if self.kind in ("warrior", "paladin") else 1) + switched + windfall
        if move == "attack" and self.kind in ("warrior", "paladin"):
            gain += int(self.talent("attack_right"))
        if self.kind == "ranger" and result.critical:
            gain += 1
        self.resolve = min(self.limit, self.resolve + gain)
        self.previous = move
        self.swings += move == "attack"
        self.cooldown = self.rest if move == "skill" else max(0, self.cooldown - 1)
        kept = int(self.talent("ult_crown")) if self.kind in ("warrior", "ranger") else 0
        self.ultimate = kept if move == "ult" else min(self.full, self.ultimate + 1)

    def _after_warrior(self, player, move, empowered, result, roll):
        if move == "skill":
            self.exposed = self.talent("skill_right")
        if move == "ult":
            result.push = self.talent("ult_right")

    def _after_ranger(self, player, move, empowered, result, roll):
        if move == "skill":
            self.poison = POISON_TURNS
            result.notes.append(f"Poisoned for {self.poison} turns.")
        elif result.critical and move == "attack" and self.talent("attack_crown"):
            self.cooldown = max(0, self.cooldown - 1)
        if empowered and self.talent("power_crown"):
            self.cooldown = 0

    def _after_mage(self, player, move, empowered, result, roll):
        if move == "skill":
            result.push = FROST_PUSH + self.talent("skill_left")
            if self.burns:
                result.notes.append(f"Shattered {self.burns} burn{'s' if self.burns > 1 else ''}.")
            self.burns = min(self.burns, int(self.talent("attack_crown")))
            return
        limit = self.boons.burns if self.boons else BURN_LIMIT
        added = BURN_LIMIT
        if move == "attack":
            added = 2 if self.talent("attack_right") and roll() * 100 < self.talent("attack_right") else 1
        else:
            self.exposed = self.talent("ult_right")
        self.burns, self.burning = min(limit, self.burns + added), BURN_TURNS + (self.boons.gift("embers", 2) if self.boons else 0)
        result.notes.append(f"Burning ×{self.burns}.")

    def _after_paladin(self, player, move, empowered, result, roll):
        strike, dawn = (STRIKE_HEAL, DAWN_HEAL) if self.at_cap else (.7, 4)
        percent = {"attack": strike + self.talent("attack_left"), "skill": 0, "ult": dawn + self.talent("ult_left")}[move]
        result.healing = player.total_hp * percent / 100 * (2 if empowered else 1)
        if move == "skill":
            self.weakened = WEAK_HITS + int(self.talent("skill_right"))
            result.notes.append(f"Its next {self.weakened} hits are weaker.")
        if move == "ult":
            result.push = self.talent("ult_right")

    # ------------------------------------------------------------ enduring

    def suffer(self, player, enemy):
        """Poison and burns bite before the foe acts. Returns (damage, kind)."""
        self.face(enemy)
        attack, bite = max(0, int(player.total_dmg * (100 - enemy.defense) / 100)), self.boons.bite if self.boons else lambda kind: 1
        venom = 0
        if self.poison:
            self.poison -= 1
            poison = POISON if self.at_cap else 16
            venom = max(1, round(attack * (poison + self.talent("skill_left")) / 100 * bite("poison")))
            if not (self.boons and self.boons.best("spores") and self.burns):
                return venom, "poison"
        oil = 0
        if self.marks.oil:
            self.marks.oil -= 1
            oil = max(1, round(enemy.max_hp * OIL / 100))
        if self.burns:
            damage = max(1, round(attack * self.burns * (BURN + self.talent("attack_left")) / 100 * bite("burn")))
            ground = fight_of(enemy).ground
            self.burning -= 2 if ground is not None and ground.flooded else 1
            if self.burning <= 0:
                self.burns = 0
            return damage + oil + venom, "poison" if venom else "burn"
        return oil, "burn" if oil else ""

    def endure(self, player, damage, enemy=None):
        """Soften one enemy hit. Returns the damage that remains and a Guard."""
        guard, traits = Guard(), getattr(player, "combat_traits", ())
        if enemy is not None:
            self.face(enemy)
        if damage <= 0:
            return 0, guard
        self.resolve = min(self.limit, self.resolve + 1)
        if self.boons and self.boons.slips():
            guard.prevented, guard.kind = damage, "slip"
            self.boons.dodged(player, self, enemy)
            return 0, guard
        if self.edge and self.edge.misses(player, random.random):
            guard.prevented, guard.kind = damage, "fog"
            return 0, guard
        guarding, heavy = self.guarding, getattr(enemy, "intent", "") == "heavy"
        if self.guarding:
            self.guarding = False
            windy = getattr(enemy, "condition", "") == "Crosswind"
            strength = (BEAT_GUARD if self.firm else WIND_GUARD if windy else GUARD) + (POT_LID if "Pot Lid" in traits else 0) + (self.boons.of("knee") if self.boons else 0)
            strength = min(90, strength)
            guard.blocked = guard.prevented = round(damage * strength / 100)
            guard.kind = "guard"
            if "Hot Potato" in traits and heavy:
                self.ultimate = min(self.full, self.ultimate + 1)
            if self.boons and heavy:
                self.ultimate = min(self.full, self.ultimate + self.boons.best("anchor"))
                guard.returned += damage if self.boons.best("knee") else 0
        if not self.welcomed:
            self.welcomed = True
            if "Doormat" in traits:
                guard.prevented += round((damage - guard.prevented) / 2)
                guard.kind = guard.kind or "mat"
        if self.weakness:
            guard.prevented += round((damage - guard.prevented) * self.weakness / 100)
            guard.kind = guard.kind or "weaken"
            self.weakened = max(0, self.weakened - 1)
        rest = damage - guard.prevented
        if self.braced:
            self.braced = False
            guard.prevented += round(rest * self.block / 100)
            guard.counter, guard.kind = self.riposte, "brace"
        elif self.ward:
            soaked = min(self.ward, rest)
            self.ward -= soaked
            guard.prevented += soaked
            guard.counter, guard.kind = self.riposte, "ward"
        if self.tent:
            soaked = min(self.tent, damage - guard.prevented)
            self.tent -= soaked
            guard.prevented += soaked
            guard.kind = guard.kind or ("tent" if soaked else "")
        if "Old Age" in traits:
            guard.prevented += round((damage - guard.prevented) * min(14, 2 * self.hurt) / 100)
        if self.boons:
            guard.prevented += self.boons.braced(damage - guard.prevented, guarding)
            soaked, broke = self.boons.soak(damage - guard.prevented)
            guard.prevented += soaked
            guard.returned += soaked if self.boons.fused("hedge") else 0
            guard.counter += 150 * (broke and self.boons.gift("stone", 6))
            capped = max(0, damage - guard.prevented - round(self.boons.ceiling(player)))
            guard.prevented += capped
            guard.kind = guard.kind or ("moss" if soaked or capped else "")
        if self.edge:
            guard.prevented += self.edge.eased(damage - guard.prevented)
            if self.edge.undo(player, damage - guard.prevented):
                guard.prevented, guard.kind = damage, "undo"
        rest = damage - guard.prevented
        self.hurt += rest > 0
        if self.boons and rest > 0:
            self.boons.hit(self)
            eased = self.boons.nap(player, rest)
            if eased:
                player.hp = min(player.total_hp, player.hp + eased)
                guard.note = f"A quick nap restored {eased} HP."
        if self.boons and self.boons.of("cactus"):
            guard.counter += round(self.boons.of("cactus") * (2 if guarding and self.boons.best("cactus") else 1))
            guard.kind = guard.kind or "cactus"
        if rest >= player.hp:
            guard.rescue = self._rescue()
            guard.saved = guard.rescue > 0
        return rest, guard

    def _rescue(self):
        """Percent of health the hero rises again with after a deadly hit, or 0."""
        if not self.rescued and self.kind == "paladin" and self.talent("ult_crown"):
            self.rescued = True
            return self.talent("ult_crown")
        if self.gift == "opinion" and self.reread < (2 if self.edge and self.edge.key == "third" else 1):
            self.reread += 1
            return 20 if self.edge and self.edge.key == "third" else OPINION
        return self.boons.rescue() if self.boons else 0
