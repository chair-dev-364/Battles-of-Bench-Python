"""Startup routing, the window check, and the first steps of a new game."""
import os
import shutil
import time

from Scripts.console_input import key
from Scripts.Screens import welcome_scene as scene
from Scripts.Screens.canvas import Stage, play_frames

NAME_LIMIT = 15


def _cue(name, pitch=1.0):
    from Scripts.functions import sound
    sound(name if pitch == 1 else f"{name} {pitch:.3f}", channel="sfx")


def _skip(wait):
    event = key(timeout=wait, mouse=False)
    return isinstance(event, str) and event != "TIMEOUT"


def screensetup():
    """Let the player confirm that the whole game area is visible."""
    from Scripts.functions import animations_enabled, cls, game, setting


    cls()
    animated = animations_enabled()
    simple = getattr(setting, "simplify_tutorials", False)
    stage, began, size = Stage(), time.monotonic(), None
    while True:
        measured = tuple(shutil.get_terminal_size(fallback=(126, 36)))
        if measured != size:
            # Resizing can scramble what is on screen, so draw everything again.
            size = measured
            cls()
            stage.reset()
        stage.show(scene.check_canvas(time.monotonic() - began if animated else 0.0, *size, simple=simple))
        pressed = key(timeout=.05 if animated else 1)
        if isinstance(pressed, str) and pressed.lower() == "y":
            # A fresh download has no folder for this yet.
            os.makedirs("General", exist_ok=True)
            with open("General/screensetup.txt", "w") as f:
                f.write("okay")
            _cue("scene_ready")
            game.goto = startup
            return


def player_name_prompt(title="What's your name?", initial="", required_name=None, cancelable=False):
    """Ask for a name on a letter. Returns None when a cancelable prompt is left."""
    from Scripts.functions import animation_rate, animations_enabled, cls


    cls()
    animated = animations_enabled()
    rate = max(.1, animation_rate())
    danger = required_name is not None
    if danger:
        lines = ((f"Type {required_name} to let this save go.", True), ("It cannot be undone here. Press Escape to keep it.", False))
    elif cancelable:
        lines = (("What should we call you?", True), ("Changed your mind? Type back or press Escape.", False))
    else:
        lines = (("Dear traveller,", True), ("before the first page is turned, tell us your name.", False))
    stage, began, name = Stage(), time.monotonic(), initial[:NAME_LIMIT]
    typed_at = wrong_at = -9.0

    def accepted():
        kept = name.strip()
        return 2 <= len(kept) <= NAME_LIMIT and (required_name is None or kept == required_name)

    def show(appear=1.0, signed=None):
        now = time.monotonic()
        stage.show(scene.letter_canvas(
            title, name, now - began if animated else 0.0, typed=now - typed_at if animated else 9.0, wrong=now - wrong_at if animated else 9.0,
            danger=danger, lines=lines, foot="let it go" if danger else "sign the letter", ready=accepted(), appear=appear, signed=signed, limit=NAME_LIMIT))

    _cue("scene_letter")
    if animated:
        # Typing may begin before the candlelight has fully settled.
        opened = time.monotonic()
    while True:
        show(min(1.0, (time.monotonic() - opened) * rate / .5) if animated else 1.0)
        pressed = key(timeout=stage.pace(True) if animated else None)
        if not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        if pressed == "esc" and cancelable:
            _cue("scene_edge")
            return None
        if pressed == "enter":
            kept = name.strip()
            if cancelable and kept.lower() == "back" and kept != required_name:
                _cue("scene_edge")
                return None
            if accepted():
                break
            _cue("scene_refuse")
            wrong_at = time.monotonic()
            continue
        if pressed == "backspace":
            if name:
                name = name[:-1]
                _cue("scene_erase")
                typed_at = -9.0
            continue
        letter = " " if pressed == "space" else pressed
        if len(letter) != 1 or not letter.isprintable() or len(name) >= NAME_LIMIT:
            continue
        name += letter
        typed_at = time.monotonic()
        # Each letter scratches a little differently.
        _cue("scene_quill", .94 + ord(letter) % 9 * .016)
    if animated and not danger:
        _cue("scene_seal")
        play_frames(1.5 / rate, lambda part: show(signed=part * 1.5), skip=_skip)
    return name.strip()


def first_time_setup():
    """Sunrise over Newfair, a talk with the smith, and a new save."""
    from Scripts.functions import animation_rate, animations_enabled, cls, game, setting, sound
    from Scripts.Screens.launch_menu import launch_menu
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.Screens.welcome_talk import Talk
    from Scripts.Settings.sound import choose_house_music

    cls()
    animated = animations_enabled()
    stage, began = Stage(), time.monotonic()
    skipped = 0.0
    _cue("scene_sunrise")
    while True:
        moment = time.monotonic() - began
        stage.show(scene.welcome_canvas(moment * max(.1, animation_rate()) + skipped, moment if animated else 0.0, still=not animated))
        pressed = key(timeout=stage.pace(True) if animated else None)
        if not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        if pressed.lower() == "a":
            break
        # Any other key brings the finished sunrise forward.
        skipped = max(skipped, scene.SUNRISE)
    # The music starts under the talk and simply goes on in the village.
    game.house_music = choose_house_music(getattr(setting, "music_selection", "Automatic"))
    sound(f"CROSSFADE {game.house_music} 2.5")
    brief, talk = getattr(setting, "simplify_tutorials", False), Talk()
    talk.enter()
    if not brief:
        talk.say("Good morning! I'm the smith here. You must be the new hero.")
        talk.say("Welcome to Newfair. Quiet streets, loud forge.")
    talk.say("What do we call you? Sign here, if you would.")
    talk.fade()
    name = player_name_prompt()
    talk.say(f"{name}! A good name. Easy to shout across a battlefield.")
    kind = talk.say("And how do you like to fight? You can change your mind later.", choose=True)
    try:
        slot = begin_save(name, kind)
        refused = "" if slot else "Hm, all five save shelves are taken. Pick one of them, or make some room first."
    except (OSError, ValueError, KeyError) as error:
        slot, refused = None, f"Hm, I could not start a new save. {error}"
    if slot is None:
        talk.say(refused)
        game.setup_to_profiles = True
        game.goto = launch_menu
    else:
        talk.say("Battles wait outside the gate. Bring me your gear when it needs a hammer.")
        talk.say("Your house is the one in the middle. Go on, the door is open!")
        game.village_curtain, game.circle_transition_to_mainmenu, game.house_music_playing = talk.last, True, True
        game.goto = mainmenu
    # Only a finished talk counts. Leaving halfway shows it again next time.
    with open("General/setup.txt", "w") as f:
        f.write("okay")


def begin_save(name, kind):
    """Start a new save on the first free shelf. Existing saves stay as they are. Returns the slot or None."""
    from Scripts.functions import player, profiles
    from Scripts.Screens.launch_menu import _activate

    named = os.path.exists("General/playername.txt")
    if not named and not any(profiles.directory.glob("slot-*.zip")):
        # The very first start: the game's own files become the first save.
        with open("General/playername.txt", "w", encoding="utf-8") as f:
            f.write(name)
        profiles.initialize()
        slot = profiles.active
    else:
        profiles.initialize()
        slot = next((save["slot"] for save in profiles.previews() if not save["occupied"] and not save["error"]), None)
        if slot is None:
            return None
        profiles.create(slot, name, player._persistent_fields)
    _activate(slot)
    player.player_class = kind
    player.save()
    return slot


def startup():
    # check if <cd>/General/screensetup.txt exists
    from Scripts.Screens.launch_menu import launch_menu
    from Scripts.functions import animations_enabled, game
    from Scripts.Screens import speed_check

    if not os.path.exists("General/screensetup.txt"):
        game.goto = screensetup
        return
    # Without animations the frame rate does not matter, so the test can wait.
    if not os.path.exists(speed_check.DONE) and animations_enabled():
        game.goto = speed_check.speed_check
        return
    # check if <cd>/General/setup.txt exists
    if not os.path.exists("General/setup.txt"):
        game.goto = first_time_setup
        return
    game.goto = launch_menu
    return
