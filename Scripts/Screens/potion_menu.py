"""A shelf with every potion: the hero picks one to have at hand, or one to buy."""
import math
import time

from Scripts.console_input import key
from Scripts.potions import POTIONS
from Scripts.Screens.cave_cards import _tablet
from Scripts.Screens.canvas import EDGE, INK, MUTED, WIDTH, Canvas, Stage, bake, caption, dim, draw_title, hint, mix, overshoot, span

WHITE = (255, 255, 255)
WIDE, GAP, TALL = 15, 2, 38
LEFT, TOP = (WIDTH - 7 * WIDE - 6 * GAP + 1) // 2, 16
# A held key repeats faster than this, so a longer pause means that it was let go.
RELEASED = .3
FLASK = (
    "...bbb...", "...bbb...", "...www...", "...wcw...", "..wcccw..", ".wcccccw.", "wppppppPw", "wpRpppPPw", "wpRppppPw", "wpppppPPw", ".wpppPPw.", "..wwwww..",
)


def flask(tint):
    """The big bottle, filled with a color."""
    return bake(FLASK, (("b", (160, 112, 80)), ("w", (206, 222, 236)), ("c", (86, 104, 124)), ("p", tint), ("P", dim(tint, .7)), ("R", mix(tint, WHITE, .65))))


def draw_flask(pixels, x, y, tint, clock=0.0, *, alpha=1.0, flash=0.0, bubbles=True):
    """A bottle around a middle, with bubbles that rise in it."""
    pixels.sprite(flask(tint), x - 4, y - 6, alpha=alpha, flash=flash)
    for index in range(2 if bubbles else 0):
        life = (clock * .7 + index * .5) % 1
        pixels.dot(x - 1 + index * 2, y + 4 - 5 * life, mix(tint, WHITE, .75), alpha * math.sin(math.pi * life))


def _place(index):
    return LEFT + index * (WIDE + GAP)


def menu_target(event):
    """The potion under a zero-based mouse position."""
    x, y = event.get("x", -1), event.get("y", -1)
    if not TOP // 2 <= y < (TOP + TALL) // 2:
        return None
    return next((index for index in range(len(POTIONS)) if _place(index) <= x < _place(index) + WIDE), None)


def menu_canvas(ground, title, entries, chosen, clock, *, appear=1.0, held=None, keys=()):
    """entries holds (potion, count, usable, detail parts). held is the potion that is at hand now."""
    pixels = ground.copy()
    for index, (potion, count, usable, _) in enumerate(entries):
        rise = overshoot(span(appear, index * .06, .55 + index * .06))
        here, x = index == chosen, _place(index)
        y = 2 * round((TOP + (1 - rise) * 60 - 2 * here) / 2)
        if y >= 72:
            continue
        ink = potion.tint if usable else mix(potion.tint, (92, 94, 106), .72)
        _tablet(pixels, x, y, WIDE, TALL, ink if here else mix(ink, (60, 62, 76), .5), 1 + .4 * math.sin(clock * 3) if here else 0)
        pixels.disc(x + WIDE // 2, y + 13, 9, ink, .34 if here else .14, soft=True)
        lift = math.sin(clock * 2.4) * 1.2 if here else 0
        draw_flask(pixels, x + WIDE // 2, y + 13 + lift, ink, clock + index * .3, bubbles=usable)
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    potion, count, usable, detail = entries[chosen]
    draw_title(canvas, 2, 3, title, potion.tint, clock=clock, right=124)
    if appear < 1:
        return canvas
    for index, (one, count, usable, _) in enumerate(entries):
        here, left = index == chosen, _place(index) + 1
        right, row = left + WIDE - 1, TOP // 2 + 12 - here
        ink = one.tint if usable else MUTED
        for line, words, tone, bold in ((0, one.short, mix(ink, WHITE, .45) if here else ink, True), (2, f"× {count}", WHITE if here and count else INK if count else MUTED, here),
                                        (4, "at hand" if one.key == held else f"[{index + 1}]", mix(ink, INK, .4) if one.key == held else EDGE, False)):
            canvas.center(row + line, left + 1, right - 1, words, tone, bold)
    caption(canvas, 30, [(f"{potion.icon} {potion.name}", mix(potion.tint, WHITE, .3), True)])
    caption(canvas, 31, [(potion.effect, INK)])
    caption(canvas, 33, detail)
    hint(canvas, 36, 1, WIDTH, keys, ink=potion.tint)
    return canvas


def pick_potion(ground, title, entries, start, *, held=None, use=None, keys=()):
    """Let the player look along the shelf. Returns (potion, used), or None when nothing changes.

    ground is the picture behind it. use names the key that drinks right away, which may still be held down.
    """
    from Scripts.functions import animations_enabled, bind, setting, sound

    names = [entry[0].key for entry in entries]
    chosen, animated, stage = names.index(start), animations_enabled(), Stage()
    opened = heard = time.monotonic()
    ground = ground.copy()
    for row in ground.rows:
        row[:] = [dim(color or (12, 13, 18), .42) for color in row]
    sound("duel_bottles", channel="sfx")
    drawn = None

    def browse(index):
        nonlocal chosen
        if index != chosen:
            chosen = index
            sound(f"duel_clink {.88 + .05 * index:.2f}", channel="sfx")

    while True:
        now = time.monotonic()
        if animated or drawn != chosen:
            stage.show(menu_canvas(ground, title, entries, chosen, now % 3600 if animated else 0.0, appear=min(1.0, (now - opened) / .5) if animated else 1.0, held=held, keys=keys))
            drawn = chosen
        event = key(timeout=stage.pace(True) if animated else None, mouse=getattr(setting, "mouse_controls", False), hover=True)
        taken = used = False
        if isinstance(event, dict):
            kind, index = event.get("event"), menu_target(event)
            if kind == "wheel" and event.get("delta"):
                browse((chosen + (-1 if event["delta"] > 0 else 1)) % len(names))
            elif kind == "move" and index is not None:
                browse(index)
            elif kind in ("down", "double") and event.get("button") == "right":
                return None
            elif kind in ("down", "double") and event.get("button") == "left" and index is not None:
                browse(index)
                taken = True
        elif isinstance(event, str) and event != "TIMEOUT":
            event = event.lower()
            if event == use:
                now = time.monotonic()
                taken = used = now - heard > RELEASED
                heard = now
            elif event in ("left", "up", "right", "down", "tab"):
                browse((chosen + (-1 if event in ("left", "up") else 1)) % len(names))
            elif len(event) == 1 and "1" <= event <= str(len(names)):
                browse(int(event) - 1)
                taken = True
            elif event in ("enter", "space", " "):
                taken = True
            elif event in ("esc", str(getattr(bind, "back", "esc")).lower()):
                sound("map_left", channel="sound")
                return None
        if taken:
            sound("duel_pocket", channel="sfx")
            return names[chosen], used
