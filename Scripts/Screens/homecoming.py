"""The victory screen for coming home from a journey, with everything that was found.

It shares its sky, stars and numbers with the screen after a won battle. Whatever
is shown here was banked before, so closing it early never loses anything.
"""
from dataclasses import dataclass
import math

from Scripts import functions as api
from Scripts.console_input import key
from Scripts.Screens.battle_motion import burst, ring
from Scripts.Screens.canvas import (
    GOLD, GREEN, HEIGHT, INK, MINT, MUTED, WIDTH, Canvas, Pixels, Stage, caption, draw_shaded, ease_both, ease_in, ease_out,
    flare, lettering, mix, play_frames, shorten, span,
)
from Scripts.Screens.victory_scene import (
    AMBER, GOLD_CARD, HOT, SKY, STILL, TIMINGS, WHITE, XP_CARD, _amount, _centered, _coin, _confetti, _draw_heading,
    _fireworks, _flying, _frame, _leader, _part, _prompt, _rays, _settle, _sky, _star, draw_hero,
)

TOP, END = 17, 25
# Finds stand on the ground, with their names below them.
FIND_Y, NAME_ROW = 58, 33
SHOWN = 4


@dataclass(frozen=True)
class Return:
    """What one journey brought home. The screen only displays it."""
    title: str
    words: str
    stars: int
    gold: int
    balance: int
    # (icon, name, amount, color); the first one is written large.
    treasure: tuple = ()
    # (icon, name, words, color) lines about the journey itself.
    lines: tuple = ()
    # (item, category, name, color) of every piece of equipment.
    finds: tuple = ()
    record: str = ""
    land: str = "Goblin"
    cue: str = "cave_home"


def _card(canvas, pixels, limits, title, ink, number, appear, flash=0.0):
    _frame(canvas, limits, TOP, END, mix(mix((70, 76, 92), ink, .7), WHITE, flash), [(title, ink, True)], appear)
    if lettering(number)[1] > limits[1] - limits[0] - 3:
        _centered(canvas, TOP + 3, limits, [(number, ink, True)], appear)


def _number(pixels, limits, number, ink, appear, flash=0.0):
    _settle(pixels, limits, TOP, END, (TOP + 5, TOP + 6, TOP + 7))
    width, space = lettering(number)[1], limits[1] - limits[0] - 1
    if width <= space - 2:
        draw_shaded(pixels, limits[0] + (space - width) // 2, TOP * 2 + 1, number, mix(ink, WHITE, flash * .8), alpha=appear, shadow=(18, 18, 26))


def places(count):
    """The middle of every find, in pixels from the left. The hero stands between them."""
    return ((), (102,), (25, 102), (25, 91, 113), (14, 36, 91, 113))[min(count, SHOWN)]


def home_canvas(home, stops, t, clock, timing=STILL, *, number=str):
    """Draw the screen t seconds in."""
    from Scripts.Screens.armoury import draw_gear

    lively = timing.lively
    dawn = 1.0 if not lively else ease_both(span(t, 0, .7))
    quiet = lively == 1
    party = lively > 1 and t >= timing.end
    pixels = Pixels(WIDTH, HEIGHT * 2, source=_sky(home.land, round(dawn * 10)))
    if not quiet:
        _rays(pixels, clock, dawn * (.75 + .12 * math.sin(clock * 1.3)))
    if lively >= 3 and t > timing.gold[0]:
        _fireworks(pixels, clock)
    for index, group in enumerate(SKY):
        won, since = index < home.stars, t - timing.stars[index] if lively > 1 else 9
        for order, (x, y, size) in enumerate(group):
            if not won or since < .28:
                _star(pixels, x, y, size, lit=0, alpha=.75 * dawn)
            if not won or since < 0:
                continue
            settle = span(since, 0, .28)
            _star(pixels, x, y + (math.sin(clock * 1.7 + x) * .5 if party else 0), size, scale=1 + flare(1.5, .2) * (1 - ease_in(settle)),
                  flash=1 - span(since, .2, .55), alpha=dawn if quiet else min(1, settle * 1.6))
            if lively > 1:
                after = span(since, .26, .95)
                burst(pixels, x, y, after, count=24, color=HOT, end=AMBER, speed=15 + size, gravity=16, seed=index * 9 + order)
                if 0 < after < 1:
                    ring(pixels, x, y, size * (.5 + 1.5 * ease_out(after)), HOT, (1 - after) * .55, .8)
    draw_hero(pixels, stops, clock, raised=1.0 if not lively else span(t, timing.title[0], timing.title[0] + .45))
    if not quiet and home.stars > 1 and (not lively or t > timing.stars[home.stars - 1]):
        _confetti(pixels, clock, 16 * (home.stars - 1), .85 * (1 if not lively else span(t, timing.stars[home.stars - 1], timing.stars[home.stars - 1] + .8)))

    appear, paid = (_part(t, timing.cards), _part(t, timing.gold)) if lively else (1.0, 1.0)
    gold = round(home.gold * ease_both(paid) ** 1.1)
    shine = math.sin(math.pi * paid) * .45 if 0 < paid < 1 else 0
    if lively > 1 and home.gold and timing.counts and t < timing.end:
        _flying(pixels, timing.gold, t, (56, 48), (26, 38), 20, _coin)
    amount = _amount(gold, home.gold, 40, number)
    first = home.treasure[0] if home.treasure else ("◇", "Finds", len(home.finds), MINT) if home.finds else ("♥", "Yourself", 1, MINT)
    looks = ((XP_CARD, "Gold", GOLD, amount, shine), (GOLD_CARD, first[1], first[3], f"+{number(first[2])}", 0))
    if appear > 0:
        for limits, _, ink, text, flash in looks:
            _number(pixels, limits, text, ink, appear, flash)
    spots, landed = places(len(home.finds)), []
    if home.finds:
        for index, (x, (item, category, _, ink)) in enumerate(zip(spots, home.finds)):
            shown = 1.0 if lively < 2 else span(t, timing.gold[0] + .25 * index, timing.gold[0] + .25 * index + .35)
            landed.append(shown * appear)
            if shown <= 0 or appear <= 0:
                continue
            pixels.disc(x, FIND_Y, 11, ink, (.24 + .05 * math.sin(clock * 2 + index)) * appear, soft=True)
            draw_gear(pixels, item, category, ink, x, FIND_Y - (1 - ease_out(shown)) * 9, clock, shown)
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    _draw_heading(canvas, home.title, t, timing, 0 if quiet else clock)
    if appear > 0:
        for limits, title, ink, text, flash in looks:
            _card(canvas, pixels, limits, title, ink, text, appear, flash)
        _leader(canvas, TOP + 6, XP_CARD, "→", "You now have", [(number(home.balance + gold), GOLD, True)], GREEN, appear)
        rows = [(icon, name, [(f"+{number(count)}", INK, True)], ink) for icon, name, count, ink in home.treasure[1:]]
        rows += [(icon, name, [(words, INK, True)], ink) for icon, name, words, ink in home.lines]
        for row, (icon, name, value, ink) in enumerate(rows[:3], TOP + 5):
            _leader(canvas, row, GOLD_CARD, icon, name, value, ink, appear)
        for x, (_, _, name, ink), shown in zip(spots, home.finds, landed):
            words = shorten(name, 21)
            if shown > 0:
                caption(canvas, NAME_ROW, [(words, ink, True)], x - 9, x + 11)
        if len(home.finds) > SHOWN:
            caption(canvas, NAME_ROW + 1, [(f"and {len(home.finds) - SHOWN} more", MUTED)], 81, 124)
        if home.record:
            caption(canvas, 31, [("★ ", GOLD, True), (home.record, mix(GOLD, WHITE, .4 + .3 * math.sin(clock * 3)), True)], 47, 80)
        caption(canvas, NAME_ROW + 1, [(home.words, (206, 212, 224))])
    _prompt(canvas, 1.0 if not lively else span(t, timing.end - .4, timing.end), 0 if quiet else clock)
    return canvas


def finds_of(gear):
    """Pictures and names for the (category, parts) of a journey."""
    from Scripts.Screens import markets

    shown = [markets._shown(category, parts) for category, parts in gear]
    return tuple((thing.item, thing.category, thing.name, thing.tint) for thing in shown)


def welcome(home):
    """Show what came home until the player goes on. Any key first finishes the counting."""
    from Scripts.Screens.battle_screen import celebration_level
    from Scripts.player_colors import color_stops
    import time

    level = celebration_level()
    timing = STILL if level is None else TIMINGS[level]
    stops, stage, began = color_stops(api.player), Stage(), time.monotonic()
    mouse = getattr(api.setting, "mouse_controls", False)
    cues = [(0, home.cue)]
    if timing.lively > 1:
        cues += [(timing.stars[index] + .24, f"duel_star_{index + 1}") for index in range(home.stars)]
        cues += [(timing.gold[0] + .1, "duel_coins")] if home.gold and timing.counts else []
        cues += [(timing.gold[0] + .5 + index * .5, "duel_firework") for index in range(4 * (timing.lively > 2))]
    cues.sort()

    def pressed(wait):
        event = key(timeout=wait, mouse=mouse)
        if isinstance(event, dict):
            return event.get("event") == "down" and event.get("button") == "left"
        return event != "TIMEOUT"

    def draw(t):
        while cues and t >= cues[0][0]:
            api.sound(cues.pop(0)[1], channel="sfx")
        stage.show(home_canvas(home, stops, t, time.monotonic() - began if timing.lively else 0.0, timing, number=api.format_number))

    length = timing.end + .3
    if timing.lively:
        play_frames(length, lambda part: draw(part * length), skip=pressed)
    draw(length)
    while not pressed(stage.pace() if timing.lively else None):
        cues.clear()
        draw(length + 1)
