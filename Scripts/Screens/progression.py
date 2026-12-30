"""Level-up interface and reward number artwork."""
import time

from Scripts.console_input import key
from Scripts.Screens.canvas import Stage, play_frames
from Scripts.player_colors import color_values


def reward_number_art(value, background):
    from Scripts.functions import bignumber, bold, format_number, reset, xf


    art = bignumber(str(value), background=background)
    if art is not None:
        return art
    label = format_number(value)
    width = max(17, len(label))
    return [" " * width, " " * width, f"{xf}{bold}{label:^{width}}{reset}", " " * width, " " * width]


def levelup():
    # don't overflow :c
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.functions import CHARACTER_MAX_LEVEL, game, player, rgb


    if player.level >= CHARACTER_MAX_LEVEL or player.xp < player.xpneeded:
        game.goto = mainmenu
        return

    # calculate how many times we can level up based on current XP and required XP for next level
    before = level = player.level
    xp_for_next = player.xpneeded
    player.xp -= xp_for_next
    level += 1
    while level < CHARACTER_MAX_LEVEL:
        xp_for_next = round(xp_for_next + 15 + level / 4) # determines curve
        if player.xp >= xp_for_next:
            player.xp -= xp_for_next
            level += 1
        else:
            break

    player.level = level
    player.xpneeded = round(xp_for_next)
    player.save()
    # Everything is saved, so the scene below only shows it.
    player.load()
    player.color = rgb(*color_values(player))
    show_level_up(before, player.level)
    game.goto = mainmenu


def level_gains(before, after):
    """What the new level improves, as (icon, label, before, after) lines."""
    from Scripts.Classes.roster import points_earned
    from Scripts.encounters import base_health
    from Scripts.functions import max_item_level_for_player

    lines = [("♥", "Base health", round(base_health(before)), round(base_health(after)))]
    for icon, label, category in (("⚔", "Weapon level limit", "Weapons"), ("◇", "Armor level limit", "Bodywear"), ("✦", "Fragment level limit", "Fragments")):
        lines.append((icon, label, max_item_level_for_player(category, before), max_item_level_for_player(category, after)))
    lines.append(("★", "Skill points", points_earned(before), points_earned(after)))
    return tuple(lines)


def show_level_up(before, after):
    """Play the level-up scene until the player continues. Nothing is changed here."""
    from Scripts.functions import animation_rate, animations_enabled, format_number, player, setting, sound
    from Scripts.Screens import levelup_scene as scene
    from Scripts.player_colors import color_stops, equipped_choice

    rise = scene.Rise(before, after, level_gains(before, after), bool(equipped_choice(player, after)))
    animated = animations_enabled()
    timing = scene.TIMING if animated else scene.STILL
    mouse = getattr(setting, "mouse_controls", False)
    stage, opened = Stage(), time.monotonic()

    def pressed(wait):
        event = key(timeout=wait, mouse=mouse)
        if isinstance(event, dict):
            return event.get("event") == "down" and event.get("button") == "left"
        return isinstance(event, str) and event != "TIMEOUT"

    def draw(t):
        clock = time.monotonic() - opened if animated else 0.0
        stage.show(scene.levelup_canvas(rise, lambda level: color_stops(player, level=level), t, clock, timing, number=format_number))

    sound("scene_color" if rise.color else "scene_level", channel="sfx")
    if animated:
        play_frames(scene.END / max(.1, animation_rate()), lambda part: draw(part * scene.END), skip=pressed)
    settled = time.monotonic()
    while True:
        draw(scene.END + (time.monotonic() - settled if animated else 0))
        if pressed(.05 if animated else None):
            return
