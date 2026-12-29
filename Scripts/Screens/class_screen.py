"""Choose a class on the character page, and learn its skills at Skillie HQ. Everything saves the moment it changes."""
import time

from Scripts.Classes.roster import (
    CLASSES, MOVES, class_of, hero_at, holds_others, learn, learned, obstacle, points_left, rank, reset_talents, unlearn,
)
from Scripts.Screens import class_scene as scene
from Scripts.Screens.canvas import Stage, clamp, play_frames
from Scripts.console_input import key

CLIMB = 1.1


def class_page():
    """The class page of the character menu. The other pages stay one key away."""
    from textwrap import wrap

    from Scripts.functions import bold, cls, player, reset, rgb, setting, sound, x7, xf
    from Scripts.player_colors import color_rows, color_stops
    from Scripts.Screens.character_screen import (
        PORTRAIT, character_pointer, character_tab_input, character_text, draw_character_panel, draw_character_sidebar, draw_character_title,
        navigate_character_tab, pointer_in, read_character_key,
    )
    from Scripts.Screens.character_gear_screen import menu_button
    from Scripts.Screens.living import notes
    from Scripts.Screens.terminal_frame import terminal_frame

    kinds = scene.KINDS
    focus = kinds.index(class_of(player).key)
    button = (33, 64, 40)

    def draw():
        hero, current = hero_at(kinds[focus], player.level), class_of(player).key
        told = notes()
        if told is not None:
            told.update(focus=focus, kind=current)
        ranks, ink = learned(player, hero.key), rgb(*hero.color)
        with terminal_frame():
            draw_character_title()
            draw_character_sidebar(3, color_rows(color_stops(player), len(PORTRAIT)))
            for index, kind in enumerate(kinds):
                other = CLASSES[kind]
                tone = rgb(*other.color) if index == focus else x7
                character_text(21, 41 + index * 21, f"{tone}{bold if index == focus else ''}{other.name:^19}{reset}", 19)
                tag = "✓ Your class" if kind == current else ""
                character_text(22, 41 + index * 21, f"{rgb(150, 226, 170)}{tag:^19}{reset}", 19)
            draw_character_panel(43, 82, lambda _row: ink, title=f"{hero.name}  ·  {hero.motto}", top=23, bottom=32, outline_only=True)
            entries = [(icon, move.name, f"{move.base + move.step * (rank(player, name, ranks) - 1)}%", move.story)
                       for icon, (name, move) in zip((hero.icon, "◇", "✦"), hero.moves.items())]
            for index, (icon, name, power, story) in enumerate((*entries, ("▲", hero.power, "", hero.power_story))):
                first, second = (*wrap(story, 48), "")[:2]
                character_text(24 + index * 2, 45, f"{ink}{icon} {xf}{bold}{name:<20}{reset}{ink}{bold}{power:>5}{reset}  {xf}{first}{reset}", 78)
                character_text(25 + index * 2, 45, " " * 29 + f"{xf}{second}{reset}", 78)
            left = points_left(player, hero.key)
            for row, text in ((14, f"{rgb(*CLASSES[current].color)}{bold}{CLASSES[current].name}"), (15, f"{x7}Level {xf}{bold}{player.level}"),
                              (18, f"{rgb(255, 220, 140)}★ {bold}{left}{reset}{x7} skill point{'' if left == 1 else 's'}"),
                              (19, f"{x7}Train your skills"), (20, f"{x7}at Skillie HQ")):
                character_text(row, 20, f"{text}{reset}", 19)
            playing = kinds[focus] == current
            menu_button(*button, f"✓ You fight as a {hero.name}" if playing else f"⏎ Fight as a {hero.name}", rgb(150, 226, 170) if playing else ink, centered=True)
            character_text(36, 44, f"{x7}{'← → choose  ·  Enter fight as this class  ·  1–5 character pages':^80}{reset}", 80)

    def look(index):
        nonlocal focus
        if index != focus:
            sound(f"scene_hop {.94 + .05 * index:.2f}", channel="sound")
            focus = index
            draw()

    def choose():
        kind = kinds[focus]
        if kind == class_of(player).key:
            sound("scene_refuse", channel="sfx")
            return
        player.player_class = kind
        player.save()
        told = notes()
        if told is not None:
            told["chosen_at"] = time.monotonic()
        sound("scene_chosen", channel="sfx")
        draw()

    cls()
    draw()
    while True:
        event = read_character_key(3)
        pressed = character_tab_input(event, 3)
        if isinstance(event, dict) and event.get("event") == "down" and event.get("button") == "left":
            pointer = character_pointer(event)
            if pointer_in(pointer, *button):
                pressed = "enter"
            else:
                spot = next((index for index in range(len(kinds)) if pointer_in(pointer, 8, 41 + index * 21, 20, 15)), None)
                if spot is not None:
                    if spot == focus:
                        choose()
                    look(spot)
                    continue
        if pressed in ("left", "right", "tab", "up", "down"):
            look((focus + (-1 if pressed in ("left", "up") else 1)) % len(kinds))
        elif pressed in ("enter", "space", " "):
            choose()
        elif navigate_character_tab(pressed, 3):
            return


def skillie_hq():
    """Pick a class in the lobby, then climb to its skill tree."""
    from Scripts.Screens.travel import evergreen_city
    from Scripts.functions import animation_rate, animations_enabled, bind, game, player, setting, sound
    from Scripts.player_colors import color_stops

    animated = animations_enabled()
    mouse = getattr(setting, "mouse_controls", False)
    stage, opened, sky = Stage(), time.monotonic(), False
    focus = scene.KINDS.index(class_of(player).key)
    room = dict(focus=focus, kind=class_of(player).key, stops=color_stops(player), level=player.level, star="attack_root", hovered=None,
                light=[float(index == focus) for index in range(len(scene.KINDS))], pulses={}, flare=-99.0, message="")
    resetting = False
    shown_at = 0.0

    def clock():
        return time.monotonic() - opened if animated else 0.0

    def refresh():
        room["kind"] = class_of(player).key
        room["ranks"] = {kind: learned(player, kind) for kind in CLASSES}
        room["left"] = {kind: points_left(player, kind) for kind in CLASSES}
        room["powers"] = {kind: [hero.moves[move].base + hero.moves[move].step * (rank(player, move, room["ranks"][kind]) - 1) for move in MOVES]
                          for kind, hero in CLASSES.items()}
        room["obstacle"] = obstacle(player, scene.KINDS[room["focus"]], room["star"])

    def look(index):
        if index != room["focus"]:
            sound(f"scene_hop {.94 + .05 * index:.2f}", channel="sound")
            room["focus"] = index
            stage.hurry()

    def aim(star):
        if star != room["star"]:
            _, y = scene.star_spot(star)
            sound(f"scene_star {1.12 - y * .005:.3f}", channel="sound")
            room["star"], room["message"] = star, ""
            stage.hurry()

    def travel(up):
        nonlocal sky, shown_at
        if animated and setting.effective_setting("menu_transitions"):
            sound("scene_sky" if up else "scene_sky .8", channel="sfx")
            play_frames(CLIMB / max(.1, animation_rate()), lambda t: stage.show(scene.class_canvas(room, clock(), clamp(t if up else 1 - t, .001, .999))), fps=30)
        else:
            sound("map_switch2" if up else "map_switch3", channel="sound")
        sky, shown_at = up, clock()
        room["message"] = ""

    def study(action):
        """Learn, take back or reset, then save."""
        nonlocal resetting
        kind, star = scene.KINDS[room["focus"]], room["star"]
        if action == "reset":
            if not room["ranks"][kind]:
                return
            if not resetting:
                resetting = True
                room["message"] = "Press R again to take back every point of this class."
                sound("scene_star .7", channel="sound")
                return
            reset_talents(player, kind)
            room["message"], cue = "The sky is clear. Every point is yours again.", "scene_reset"
        elif action == "learn":
            if not learn(player, kind, star):
                sound("scene_refuse", channel="sfx")
                return
            if animated:
                room["pulses"][star] = clock()
            share = learned(player, kind)[star] / CLASSES[kind].star(star).ranks
            room["message"], cue = "", "scene_crown" if star.endswith("crown") else f"scene_learn {.94 + .18 * share:.3f}"
        else:
            if not room["ranks"][kind].get(star):
                return
            if not unlearn(player, kind, star):
                blocked = holds_others(kind, star, room["ranks"][kind])
                room["message"] = "Another star still needs this one." if blocked else ""
                sound("scene_refuse", channel="sfx")
                return
            room["message"], cue = "", "scene_unlearn"
        player.save()
        sound(cue, channel="sfx")

    refresh()
    if animated:
        sound("scene_hall", channel="sfx")
    while True:
        refresh()
        if animated:
            for index in range(len(room["light"])):
                goal = float(index == room["focus"])
                room["light"][index] += (goal - room["light"][index]) * .3
        else:
            room["light"] = [float(index == room["focus"]) for index in range(len(scene.KINDS))]
        appear = clamp((clock() - shown_at) / .35, .05, 1) if animated else 1
        moving = any(.02 < part < .98 for part in room["light"]) or clock() - shown_at < .4 or any(clock() - since < 1.5 for since in room["pulses"].values())
        if stage.due(moving):
            stage.show(scene.class_canvas(room, clock(), float(sky), appear))
        event = key(timeout=stage.pace(moving) if animated else None, mouse=mouse, hover=True)
        if event == "TIMEOUT":
            continue
        action = event.lower() if isinstance(event, str) else ""
        if isinstance(event, dict):
            target = scene.class_target(event, sky)
            clicked = event.get("event") == "down" and event.get("button") == "left"
            if event.get("event") != "move" and not clicked:
                continue
            room["hovered"] = target
            if target and target[0] == "star":
                aim(target[1])
            if not clicked or target is None:
                continue
            if target[0] == "class":
                index = scene.KINDS.index(target[1])
                if index != room["focus"]:
                    look(index)
                    continue
                action = "t"
            action = action or {"tree": "t", "learn": "enter", "unlearn": "backspace", "reset": "r", "back": "esc"}.get(target[1], "enter")
        if action != "r":
            if resetting:
                room["message"] = ""
            resetting = False
        if action == "space" or action == " ":
            action = "enter"
        if sky:
            if action in ("esc", bind.back.lower()):
                travel(False)
            elif action in ("left", "right", "up", "down"):
                aim(scene.neighbour(room["star"], action))
            elif action == "tab":
                look((room["focus"] + 1) % len(scene.KINDS))
                room["message"] = ""
            elif action in ("enter", "backspace", "r"):
                study({"enter": "learn", "backspace": "unlearn", "r": "reset"}[action])
                resetting = action == "r" and resetting and room["message"].startswith("Press")
        elif action in ("left", "right", "tab"):
            look((room["focus"] + (-1 if action == "left" else 1)) % len(scene.KINDS))
        elif action in ("t", "up", "enter"):
            travel(True)
        elif action in ("esc", bind.back.lower()):
            sound("scene_door", channel="sfx")
            game.city_from = 1
            game.goto = evergreen_city
            return
