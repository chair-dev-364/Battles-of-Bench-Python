"""The speed test before the first start. It finds a frame rate this computer can keep up with."""
import math
import os
import time

from Scripts.console_input import key
from Scripts.Screens import duel_art as art
from Scripts.Screens.canvas import (
    BLUE, EDGE, GOLD, GREEN, HEIGHT, INK, MUTED, PEACH, WIDTH, Canvas, Stage, clamp, dim, draw_title, mix,
)
from Scripts.Settings.schema import SETTINGS_BY_ATTR

DONE = "General/speedtest.txt"
WHITE, NIGHT = (255, 255, 255), (13, 14, 24)
# Two scenes, each this long, and never faster than the setting itself can go.
SECONDS, PLACES = 1.3, ("Goblin", "Dragon")
STANDARD = SETTINGS_BY_ATTR["max_fps"]["default"]
FASTEST = SETTINGS_BY_ATTR["max_fps"]["max"]
# More than this is not worth recommending: most screens show 60 pictures a second.
ENOUGH = 60
# Real fights also think and play sounds, so a part of the speed is kept in reserve.
RESERVE = 1.5


def drawn():
    """Wait until everything sent so far is on the screen. The browser version replaces this.

    A terminal only takes new text as fast as it can read it, so writing has already waited.
    """


def screen_rate():
    """How many pictures a second the screen itself shows, or None. The browser version replaces this."""
    return None


def recommended(measured, screen=None):
    """The highest step of the slider that leaves a reserve, from 30 to 60."""
    best = min(measured / RESERVE, ENOUGH, screen + 2 if screen else ENOUGH)
    return max(STANDARD, int(best // 10) * 10)


def _landscape(place, step):
    """One picture of a land that rolls by, so that every cell changes as in the busiest scenes."""
    wide = art.backdrop(place, WIDTH * 2, HEIGHT * 2, 46)
    x = step % (WIDTH * 2)
    x = x if x < WIDTH else WIDTH * 2 - 1 - x
    pixels = art.Pixels(WIDTH, HEIGHT * 2)
    for row, source in zip(pixels.rows, wide.rows):
        row[:] = source[x:x + WIDTH]
    art.draw_portrait(pixels, place, 74 if place == "Goblin" else 58, 58, clock=step / 30)
    return pixels


def _panel(canvas, top, bottom, left=22, right=105, ink=EDGE):
    for row in range(top, bottom + 1):
        cells = canvas.rows[row - 1]
        for col in range(left - 1, right):
            glyph, front, back, _ = cells[col]
            under = mix(front, back, .5) if glyph in ("▀", "▄") and front and back else back or NIGHT
            cells[col] = (" ", None, mix(under, NIGHT, .78), False)
    canvas.box(top, left, bottom, right, ink, clear=False)


def test_canvas(place, step, part, rate):
    """One picture of the running test."""
    canvas = Canvas()
    canvas.pixels(1, 1, _landscape(place, step))
    _panel(canvas, 4, 10)
    canvas.center(5, 23, 104, "Testing the speed...", GOLD, True)
    canvas.center_spans(6, 23, 104, [("This looks busy on purpose. ", MUTED), (f"{rate} pictures a second", INK, True)])
    full = 70
    canvas.put(8, 29, "━" * full, (70, 76, 90))
    canvas.put(8, 29, "━" * round(full * clamp(part)), GREEN)
    return canvas


def words_canvas(title, lines, yes, no, clock, *, fact=None):
    """The question before the test, and the answer after it."""
    canvas = Canvas()
    pixels = art.backdrop("Goblin", WIDTH, HEIGHT * 2, 46).copy()
    art.draw_weather(pixels, "Clear skies", clock, 44)
    canvas.pixels(1, 1, pixels)
    draw_title(canvas, 3, 3, title, GOLD, clock=clock, right=124)
    top = 10
    bottom = top + len(lines) + (4 if fact else 1)
    _panel(canvas, top, bottom)
    row = top + 1
    if fact:
        canvas.center_spans(row + 1, 23, 104, fact)
        row += 3
    for index, line in enumerate(lines):
        canvas.center(row + index, 24, 103, line, INK if index == 0 or fact else mix(INK, MUTED, .35))
    glow = .5 + .5 * math.sin(clock * 3.2)
    answers = [("[Y] ", GREEN, yes, mix(GREEN, WHITE, glow * .7))] + ([("[N] ", PEACH, no, INK)] if no else [])
    _panel(canvas, bottom + 2, bottom + 3 + len(answers), 40, 87, mix(EDGE, GREEN, .4))
    for index, (letter, ink, words, front) in enumerate(answers):
        canvas.center_spans(bottom + 3 + index, 41, 86, [(letter, ink, True), (words, front, True)])
    return canvas


def measure():
    """Play two rolling scenes as fast as they go. Returns the pictures per second of the slower one."""
    slowest, shown = FASTEST, 0
    for number, place in enumerate(PLACES):
        stage = Stage(popups=False)
        # The first picture builds the land and fills the caches, so it does not count.
        stage.show(test_canvas(place, 0, number / len(PLACES), shown))
        drawn()
        began, step = time.monotonic(), 0
        while (since := time.monotonic() - began) < SECONDS:
            step += 1
            stage.show(test_canvas(place, step, (number + since / SECONDS) / len(PLACES), shown))
            if step % 10 == 0:
                shown = round(step / max(.001, time.monotonic() - began))
            early = began + step / FASTEST - time.monotonic()
            if early > 0:
                time.sleep(early)
        drawn()
        slowest = min(slowest, step / (time.monotonic() - began))
    return round(slowest)


def _ask(*words, sure=False, **more):
    """Show words until they are answered. Returns whether the answer was yes."""
    from Scripts.functions import animations_enabled

    animated = animations_enabled()
    stage, began = Stage(popups=False), time.monotonic()
    while True:
        stage.show(words_canvas(*words, time.monotonic() - began if animated else 0.0, **more))
        pressed = key(timeout=.05 if animated else None)
        if not isinstance(pressed, str):
            continue
        if pressed.lower() in ("y", "enter"):
            return True
        if pressed.lower() in ("n", "esc") and not sure:
            return False


def _swallow():
    """Forget the keys that were pressed while the test was running."""
    for _ in range(200):
        if key(timeout=.01) == "TIMEOUT":
            return


def speed_check():
    """Explain the test, run it when it is welcome, and offer what it found."""
    from Scripts.functions import cls, game, setting, sound
    from Scripts.Screens.setup import startup

    cls()
    if _ask("How fast can it go?", (
            "The game can draw its animations at up to 180 pictures a second (FPS).",
            "More looks smoother, but not every computer and terminal can keep up.",
            "A short test finds out what suits yours. It takes about 3 seconds,",
            f"and nothing changes unless you say so. Without it, you play at {STANDARD} FPS."),
            "Run the test", f"Skip it and stay at {STANDARD} FPS"):
        measured = measure()
        _swallow()
        best = recommended(measured, screen_rate())
        sound("scene_ready", channel="sfx")
        fact = [("Measured  ", MUTED), (f"{FASTEST}+ FPS" if measured >= FASTEST - 5 else f"{measured} FPS", BLUE, True),
                ("   ·   Recommended  ", MUTED), (f"{best} FPS", GREEN, True)]
        where = "You can change it any time: Settings, Look & feel, Max FPS."
        if best > STANDARD:
            if _ask("Test finished!", ("The recommendation is lower on purpose. Big fights need some reserve,",
                                       f"and most screens show no more than {ENOUGH} pictures a second.", where),
                    f"Play at {best} FPS", f"Stay at {STANDARD} FPS", fact=fact):
                setting.max_fps = best
                setting.save()
        else:
            _ask("Test finished!", (f"{STANDARD} FPS suits this computer best, so everything stays as it is.", where),
                 "Go on", "", sure=True, fact=fact)
    os.makedirs("General", exist_ok=True)
    with open(DONE, "w") as stream:
        stream.write("okay")
    cls()
    game.goto = startup
