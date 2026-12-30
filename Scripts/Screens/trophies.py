"""The achievement list and the rewards the village hands over."""
import math
import time

from Scripts import achievements as awards
from Scripts.console_input import key
from Scripts.Screens import award_popup
from Scripts.Screens import trophy_scene as scene
from Scripts.Screens.canvas import Stage, play_frames


def _mouse():
    from Scripts.functions import setting

    return getattr(setting, "mouse_controls", False)


def _pressed(wait):
    event = key(timeout=wait, mouse=_mouse())
    if isinstance(event, dict):
        return event.get("event") == "down" and event.get("button") == "left"
    return isinstance(event, str) and event != "TIMEOUT"


def achievements_screen():
    from Scripts.functions import animations_enabled, bind, format_number, game, player, sound
    from Scripts.Screens.inventory_screen import inventory
    from Scripts.Settings.key_labels import settings_key_label

    player.load()
    animated, stage, opened, page = animations_enabled(), Stage(), time.monotonic(), 0
    turned = opened
    state = player.achievements
    entries = [(achievement, awards.progress(player, achievement), state.get(achievement.key, 0)) for achievement in awards.ACHIEVEMENTS]
    # What is closest to done comes first, and everything finished rests at the end.
    entries.sort(key=lambda entry: (entry[2] > 0, -entry[1] / entry[0].goal))
    pages = math.ceil(len(entries) / scene.PAGE)
    back = settings_key_label(bind.back)
    while True:
        now = time.monotonic()
        moving = animated and now - turned < 1
        if stage.due(moving):
            stage.show(scene.trophy_canvas(
                entries[page * scene.PAGE:(page + 1) * scene.PAGE], page, pages, now - opened if animated else 0.0, earned=len(state), total=len(entries),
                number=format_number, back="Esc" if bind.back == "esc" else f"{back}/Esc", appear=(now - turned) / .8 if animated else 1.0))
        event = key(timeout=stage.pace(moving) if animated else None, mouse=_mouse(), hover=True)
        step = 0
        if isinstance(event, dict):
            if event.get("event") == "wheel" and event.get("delta"):
                step = -1 if event["delta"] > 0 else 1
            elif event.get("event") == "down" and event.get("button") == "left" and event.get("y", -1) == 35:
                event = "esc"
            else:
                continue
        if isinstance(event, str):
            event = event.lower()
            if event in ("left", "up", "right", "down", "tab"):
                step = -1 if event in ("left", "up") else 1
            elif event in ("esc", bind.back.lower(), "enter"):
                sound("scene_shelf", channel="sfx")
                game.goto = inventory
                return
        if step and pages > 1:
            page, turned = (page + step) % pages, time.monotonic()
            stage.hurry()
            sound(f"scene_page {1.04 if step > 0 else .96:.2f}", channel="sfx")


def show_rewards(paid, amounts):
    """Play the reward card. Nothing is changed here."""
    from Scripts.functions import animation_rate, animations_enabled, format_number, player, sound
    from Scripts.player_colors import color_stops

    animated, stage, opened = animations_enabled(), Stage(), time.monotonic()
    stops, name = color_stops(player), str(getattr(player, "name", "") or "")
    cues = [(scene.LAND, "scene_trophy"), (scene.COUNT, "duel_coins")]

    def draw(t):
        while cues and t >= cues[0][0]:
            sound(cues.pop(0)[1], channel="sfx")
        stage.show(scene.reward_canvas(paid, amounts, time.monotonic() - opened if animated else 0.0, t, number=format_number, stops=stops, name=name))

    if animated:
        play_frames(scene.END / max(.1, animation_rate()), lambda part: draw(part * scene.END), skip=_pressed)
        del cues[1:]
    else:
        del cues[1:]
    while True:
        draw(scene.END + 1)
        if _pressed(stage.pace() if animated else None):
            return


def achievement_rewards():
    """Hand over everything earned since the last visit to the village."""
    from Scripts.functions import game, player
    from Scripts.Screens.main_menu import mainmenu

    award_popup.clear()
    try:
        paid, *amounts = awards.claim(player)
    except OSError:
        # Nothing was paid. The next start of the game tries again.
        paid, game.awards_failed = [], True
    award_popup.clear()
    if paid:
        show_rewards(paid, amounts)
    game.goto = mainmenu
