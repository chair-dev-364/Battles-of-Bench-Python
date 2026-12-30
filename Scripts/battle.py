import re

from Scripts import potions
from Scripts.Classes.fight import BEAT_POWER, advance, fight_of, on_beat
from Scripts.encounters import plan_power


def apply_difficulty(enemy, difficulty):
    strength = (0.75, 1.0, 1.25, 1.5)[difficulty]
    speed = (0.9, 1.0, 1.1, 1.2)[difficulty]
    enemy.difficulty = ("Easy", "Normal", "Hard", "Extreme")[difficulty]
    if difficulty == 1:
        return
    enemy.hp = max(1, round(enemy.hp * strength))
    enemy.attack = round(enemy.attack * strength, 2)
    enemy.speed = round(enemy.speed * speed, 1)


def attack_damage(player, enemy):
    damage = round(max(0, int(player.total_dmg * (100 - enemy.defense) / 100)))
    critical_damage = round(damage * (1 + getattr(player, "crit_damage", 0) / 100))
    return damage, critical_damage


def incoming_damage(player, enemy, beat=None):
    """Damage of the attack an enemy plans, before the player's own guard.

    beat says whether the attack falls on a drum beat. Without it, the running turn decides.
    """
    defense = max(0, min(75, float(getattr(player, "total_def", 0))))
    traits = getattr(player, "combat_traits", ())
    damage = enemy.attack * plan_power(enemy, "Cannot Hear You" in traits) * (1 - defense / 100) * getattr(player, "damage_taken_multiplier", 1)
    if "Iron Skin" in getattr(player, "combat_traits", ()):
        damage *= .92
    if "Right of Way" in getattr(player, "combat_traits", ()) and fight_of(enemy).crowded:
        damage *= .92
    if "Fireproof" in getattr(player, "combat_traits", ()) and getattr(enemy, "intent", "") == "heavy":
        damage *= .85
    if on_beat(enemy, enemy) if beat is None else beat:
        damage *= 1 + BEAT_POWER / 100
    damage *= potions.shelter(player)
    boons = getattr(player, "boons", None)
    if boons:
        damage *= boons.taken(player, enemy)
    return max(1, round(damage))


def short_action_log(text):
    text = re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', text)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or set(line) <= {"─", "-"} or line.startswith("→"):
            continue
        line = re.sub(r'✴\s+CRIT!\s+(\d[\d,]*(?:\.\d+)?[kmb]?)\s+DMG', r'Crit: \1 damage', line)
        line = re.sub(r'⚔\s+(\d[\d,]*(?:\.\d+)?[kmb]?)\s+DMG RCV', r'Enemy hit: \1 damage', line)
        line = re.sub(r'⚔\s+(\d[\d,]*(?:\.\d+)?[kmb]?)\s+DMG', r'Hit: \1 damage', line)
        line = re.sub(r'🩸 Life steal: (\d[\d,]*(?:\.\d+)?[kmb]?) HP stolen!', r'Heal: \1 HP', line)
        line = re.sub(r'💧\s+Regenerated (\d[\d,]*(?:\.\d+)?[kmb]?) HP', r'Regen: \1 HP', line)
        line = line.replace("are not available yet.", "unavailable.")
        lines.append(line)
    return lines[-4:]


def initiative(player_av, enemy_av, player_speed, enemy_speed, slow):
    """Advance both gauges until the next fighter can move."""
    first, gauges = advance((player_av, enemy_av), (player_speed * (.85 if slow else 1), enemy_speed))
    return not first, *gauges
