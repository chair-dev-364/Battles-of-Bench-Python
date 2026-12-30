"""Newfair, the village between adventures."""
import random
import time

from Scripts.achievements import check as award_check
from Scripts.achievements import waiting as awards_waiting
from Scripts.console_input import key
from Scripts.Screens import village_scene as scene
from Scripts.Screens.canvas import Canvas, Stage, play_frames


SITTING = "Just a bench. Any key stands up."


CUES = {"2": .94, "n": .91, "s": .97, "1": 1.0, "3": 1.06, "f": 1.1, "b": .88}


def daily_tip():
    with open("Scripts/tips.txt", encoding="utf-8") as stream:
        return random.choice([line.strip() for line in stream if line.strip()] or [""])


def level_tester():
    from Scripts.functions import CHARACTER_MAX_LEVEL, cls, game, read_terminal_input, player

    cls()
    print("Level tester")
    print(f"Current level: {player.level}")
    print("Changing level resets XP to zero. Esc cancels.")
    level = read_terminal_input(5, 1, prompt=f"New level (1–{CHARACTER_MAX_LEVEL}): ",
                 expect="int", min_val=1, max_val=CHARACTER_MAX_LEVEL,
                 max_len=3, cancelable=True)
    if level is not None:
        xpneeded = 25
        for previous_level in range(2, min(level + 1, CHARACTER_MAX_LEVEL)):
            xpneeded = round(xpneeded + 15 + previous_level / 4)
        player.level = level
        player.xp = 0
        player.xpneeded = xpneeded
        player.save()
    game.goto = mainmenu


def battle_under_construction():
    from Scripts.functions import cls, game, reset, xf
    cls()
    print(f"{xf}Battle is under construction.\n\nPress any key to return.{reset}")
    while True:
        pressed = key(mouse=False)
        if isinstance(pressed, str) and pressed != "TIMEOUT":
            break
    game.goto = mainmenu


def _open_village(stage, curtain, picture):
    """Grow the village out of the previous screen, with its music."""
    from Scripts.functions import animation_rate, animations_enabled, game, setting, sound

    seconds = max(.2, .8 / max(.1, animation_rate()))
    sound("scene_enter", channel="sfx")
    if not getattr(game, "house_music_playing", False):
        sound(f"CROSSFADE {getattr(game, 'house_music', 'night_3')} {max(.9, seconds):.3f}")
    game.house_music_playing = False
    if animations_enabled() and setting.effective_setting("menu_transitions"):
        focus = scene.PLACES["1"][4]
        play_frames(seconds, lambda part: stage.show(scene.iris(curtain, picture(), part, (focus[0], focus[1] - 6))), fps=40)


def mainmenu():
    from Scripts.functions import animation_rate, animations_enabled, cls, game, player, setting, sound
    from Scripts.player_colors import color_stops
    from Scripts.board import waiting as jobs_waiting
    from Scripts.story import next_place, over
    from Scripts.Screens.notice_board import notice_board
    from Scripts.Screens.pond import pond
    from Scripts.Screens.battle_screen import battle
    from Scripts.Screens.console_screen import internal_modify_beta
    from Scripts.Screens.house import house
    from Scripts.Screens.launch_menu import profile_menu_theme, title_canvas
    from Scripts.Screens.progression import levelup
    from Scripts.Screens.smithy import smithy
    from Scripts.Screens.travel import travel_map
    from Scripts.Screens.trophies import achievement_rewards
    from Scripts.Tools.test_menu import test_menu
    from Scripts.Tools.modify import internal_modify

    opening = bool(getattr(game, "circle_transition_to_mainmenu", False))
    curtain, game.village_curtain = getattr(game, "village_curtain", None), None
    game.circle_transition_to_mainmenu = False
    if getattr(game, "battle_music_paused", False):
        if not opening:
            sound(f"CROSSFADE {getattr(game, 'house_music', 'night_3')} 0.8")
        game.battle_music_paused = False
    if player.xp >= player.xpneeded and player.level < 100:
        if opening:
            # The celebration comes first, and the village still wakes with its own music.
            sound(f"CROSSFADE {getattr(game, 'house_music', 'night_3')} 0.9")
        game.goto = levelup
        return
    if not getattr(game, "awards_failed", False) and (award_check(player) or awards_waiting(player)):
        if opening:
            sound(f"CROSSFADE {getattr(game, 'house_music', 'night_3')} 0.9")
        # Rewards are handed over here, and nowhere else.
        game.goto = achievement_rewards
        return

    animated = animations_enabled()
    period, tip = profile_menu_theme(), daily_tip()
    mark, bench, sitting = next_place(player) == "Newfair", over(player), False
    jobs = jobs_waiting(player) > 0
    title, stops = title_canvas(period), color_stops(player)
    stage, began = Stage(), time.monotonic()
    chosen, hero, left, walked = None, scene.START, False, began
    moving = True
    soft = animated and not opening and setting.effective_setting("menu_transitions")

    def picture():
        """Move the hero a little and draw the village."""
        nonlocal hero, left, walked, moving
        now = time.monotonic()
        goal = scene.places(bench)[chosen][4] if chosen else scene.START
        before, moving = hero, False
        hero = scene.walk(hero, goal, 34 * min(.2, now - walked)) if animated else goal
        walked = now
        moving = hero != before or now - began < .6
        if abs(hero[0] - before[0]) > .05:
            left = hero[0] < before[0]
        if sitting:
            hero, moving, left = scene.SEAT, False, False
        return scene.village_canvas(
            now - began if animated else 2.0, period, mark=mark, jobs=jobs, bench=bench, sitting=sitting, labels=not sitting, notice=SITTING if sitting else "", chosen=None if sitting else chosen, hero=hero, walking=hero != before, left=left, stops=stops, title=title, tip=tip,
            lively=getattr(setting, "menu_background_decoration", True),
            light=(now - began) * animation_rate() / .3 + .15 if soft else 1.0)

    def choose(name):
        nonlocal chosen
        if name != chosen:
            chosen = name
            stage.hurry()
            if name is not None:
                sound(f"scene_hop {CUES[name]:.3f}", channel="sfx")

    cls()
    if opening:
        _open_village(stage, curtain or Canvas(), picture)
        walked = time.monotonic()
    # A T that is still held from teleporting home is not a wish for the data editor.
    held, game.held_t = time.monotonic() + 1 if getattr(game, "held_t", False) else 0, False
    while True:
        if stage.due(moving):
            stage.show(picture())
        pressed = key(timeout=stage.pace(moving) if animated else None, mouse=getattr(setting, "mouse_controls", False), hover=True)
        if isinstance(pressed, dict):
            if pressed.get("event") not in ("move", "down"):
                continue
            target = scene.village_target(pressed, bench)
            if sitting and pressed.get("event") != "down":
                continue
            if not sitting and (target is not None or pressed.get("event") == "down"):
                choose(target)
            if pressed.get("event") != "down" or pressed.get("button") != "left" or target is None and not sitting:
                continue
            pressed = target or "s"
        if not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        pressed = pressed.lower()
        if sitting:
            # Any key stands up again, and does nothing else.
            sitting, hero, walked = False, scene.BENCH[4], time.monotonic()
            stage.hurry()
            continue
        if pressed in ("left", "right"):
            order = scene.order(bench)
            place = order.index(chosen) if chosen in order else order.index("1") if chosen is None else None
            step = -1 if pressed == "left" else 1
            choose("1" if place is None else order[max(0, min(len(order) - 1, place + step))])
            continue
        if pressed in ("up", "down"):
            choose("b" if pressed == "down" else "1")
            continue
        if pressed in ("enter", "return", "space", " ") and chosen:
            pressed = chosen
        if pressed == "s" and bench:
            choose("s")
            sitting = True
            sound("scene_bench", channel="sfx")
            stage.hurry()
            continue
        if setting.debug_shortcuts and pressed == "ctrl/o":
            from Scripts.Tools.debug import sound_effects_tester

            game.goto = sound_effects_tester
            return
        if pressed == "b":
            game.goto = battle
            return
        if pressed == "1":
            sound("door1")
            game.goto = house
            return
        if pressed == "2":
            sound("scene_smith", channel="sfx")
            game.goto = smithy
            return
        if pressed == "3":
            game.goto = travel_map
            return
        if pressed == "n":
            sound("scene_page", channel="sfx")
            game.goto = notice_board
            return
        if pressed == "f":
            game.goto = pond
            return
        if setting.debug_shortcuts and pressed == "4":
            game.goto = level_tester
            return
        if setting.debug_shortcuts and pressed == "5":
            game.goto = test_menu
            return
        if pressed == "t" and time.monotonic() < held:
            held = time.monotonic() + .6
            continue
        # graphical data editor: ctrl+t
        if setting.debug_shortcuts and pressed in ("ctrl/t", "t"):
            game.goto = internal_modify
            return
        if setting.debug_shortcuts and pressed in ("k", "ctrl/r"):
            game.goto = internal_modify_beta
            return
        # force levelup: ctrl+l
        if setting.debug_shortcuts and pressed == "ctrl/l":
            player.xp = player.xpneeded
            player.save()
            game.goto = mainmenu
            return
