"""The class hall and the constellation of skills above it.

``class_canvas`` draws one moment. ``view`` runs from 0, the hall, to 1, the
sky; in between the camera climbs from one to the other.
"""
from functools import lru_cache
import math
import random

from Scripts.Classes.roster import BRANCHES, CLASSES, OPENING, hero_at, unlocked
from Scripts.Screens import duel_art as art
from Scripts.Screens.battle_motion import burst, ring
from Scripts.Screens.canvas import (
    EDGE, FAINT, GOLD, GREEN, HEIGHT, INK, MINT, MUTED, ROSE, WIDTH, Canvas, Pixels, clamp, dim, draw_title, ease_both,
    ease_out, flare, hint, mix, shorten, span,
)
from Scripts.Screens.victory_scene import _centered, _frame, _settle, _write

WHITE, SOFT = (255, 255, 255), (186, 192, 204)
KINDS = tuple(CLASSES)
CENTERS = (17, 48, 79, 110)
FLOOR = 45
PANEL = (3, 124)
HALL_PANEL, SKY_PANEL = (26, 32), (27, 32)
BUTTON_ROW = 33
HALL_BUTTONS = (("tree", 42, 85),)
SKY_BUTTONS = (("learn", 14, 45), ("unlearn", 48, 79), ("reset", 82, 113))
LEVELS = 6
# Where each star of a diamond hangs, from the middle of its branch.
PLACES = {"root": (0, 44), "left": (-9, 30), "right": (9, 30), "crown": (0, 18)}


def star_spot(key):
    """Pixel position of a star in the sky."""
    branch, place = key.rsplit("_", 1)
    dx, y = PLACES[place]
    return CENTERS[BRANCHES.index(branch)] + dx, y


def class_target(event, view):
    """What lies under the pointer: ('class', kind), ('star', key), ('button', name) or None."""
    x, y = event.get("x", -1) + 1, event.get("y", -1) + 1
    for name, left, right in SKY_BUTTONS if view else HALL_BUTTONS:
        if BUTTON_ROW <= y < BUTTON_ROW + 3 and left <= x <= right:
            return "button", name
    if y == HEIGHT:
        return ("button", "back") if x >= 100 else None
    if view:
        for branch in BRANCHES:
            for place in PLACES:
                left, top = star_spot(f"{branch}_{place}")
                if abs(x - 1 - left) <= 5 and top - 5 <= (y - 1) * 2 <= top + 6:
                    return "star", f"{branch}_{place}"
        return None
    if 7 <= y <= 25:
        return next((("class", kind) for kind, middle in zip(KINDS, CENTERS) if abs(x - 1 - middle) <= 14), None)
    return None


def neighbour(key, direction):
    """The closest star in one direction, or the same star at the edge."""
    x, y = star_spot(key)
    ahead = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}[direction]
    best, choice = None, key
    for branch in BRANCHES:
        for place in PLACES:
            other = f"{branch}_{place}"
            dx, dy = star_spot(other)[0] - x, star_spot(other)[1] - y
            along, across = dx * ahead[0] + dy * ahead[1], abs(dx * ahead[1]) + abs(dy * ahead[0])
            # Sideways stays on the same height; up and down may lean to a side.
            if along > 0 and across <= along * (1 if ahead[0] else 1.6) and (best is None or along + across * .8 < best):
                best, choice = along + across * .8, other
    return choice


# ---------------------------------------------------------------------- hall

@lru_cache(maxsize=1)
def _stones():
    """The empty hall: brick walls, pillars, and banners."""
    pixels = Pixels(WIDTH, HEIGHT * 2)
    rng = random.Random(12)
    for y in range(HEIGHT * 2):
        for x in range(WIDTH):
            if y >= FLOOR:
                tone = mix((58, 50, 62), (26, 24, 34), (y - FLOOR) / 27)
                joint = (x + (y - FLOOR) // 5 * 7) % 15 == 0 or (y - FLOOR) % 5 == 4
            else:
                tone = mix((34, 32, 48), (56, 52, 70), y / FLOOR)
                joint = y % 6 == 5 or (x + y // 6 % 2 * 6) % 12 == 0
            pixels.rows[y][x] = dim(tone, .84 if joint else rng.uniform(.96, 1.05))
    for middle in (1, 32, 63, 94, 125):
        for dx in range(-3, 4):
            shade = (96, 90, 112) if dx < 0 else (74, 70, 92) if dx < 2 else (54, 50, 70)
            for y in range(FLOOR + 1):
                pixels.dot(middle + dx, y, dim(shade, .86 if y % 9 == 8 else 1))
        pixels.rect(middle - 4, FLOOR - 1, 9, 3, (104, 98, 120))
        pixels.rect(middle - 4, 10, 9, 2, (104, 98, 120))
    for kind, middle in zip(KINDS, CENTERS):
        hero = CLASSES[kind]
        cloth = mix(hero.cape if kind != "paladin" else (196, 160, 84), (40, 36, 54), .25)
        pixels.rect(middle - 9, 11, 19, 1, art.BRASS)
        for dx in range(-8, 9):
            for y in range(12, 37 - abs(dx) // 2):
                fold = .9 + .1 * math.sin(dx * 1.1)
                edge = abs(dx) == 8 or y >= 36 - abs(dx) // 2
                pixels.dot(middle + dx, y, art.BRASS if edge else dim(cloth, fold))
    return pixels


@lru_cache(maxsize=48)
def _lit(levels):
    """The hall with every alcove lit to its own level."""
    source, pixels = _stones(), Pixels(WIDTH, HEIGHT * 2)
    for x in range(WIDTH):
        near = [max(0, 1 - abs(x - middle) / 19) for middle in CENTERS]
        glow = max((level / LEVELS * min(1, share * 1.7) for level, share in zip(levels, near)), default=0)
        for y in range(HEIGHT * 2):
            pixels.rows[y][x] = mix(dim(source.rows[y][x], .5 + .6 * glow), (255, 206, 140), .07 * glow)
    return pixels


def _hall(room, clock, flare):
    pixels = _lit(tuple(round(clamp(level) * LEVELS) for level in room["light"])).copy()
    for index, middle in enumerate((1, 32, 63, 94, 125)):
        art.draw_fire(pixels, middle, 24, clock + index * 1.7, .8)
        pixels.rect(middle - 1, 25, 3, 3, art.WOOD)
    for index, (kind, middle) in enumerate(zip(KINDS, CENTERS)):
        light, chosen = clamp(room["light"][index]), kind == room["kind"]
        hero = CLASSES[kind]
        if light > .05:
            for row in range(12, FLOOR + 1):
                half = 3 + (row - 12) * .3
                for dx in range(round(-half), round(half) + 1):
                    pixels.dot(middle + dx, row, (255, 232, 180), .13 * light * (1 - abs(dx) / (half + 1)))
        pixels.rect(middle - 8, FLOOR, 18, 1, (14, 13, 20), .55)
        breath = 1 if math.sin(clock * 2.4 + index * 1.3) > .5 else 0
        since = clock - flare if chosen else 9
        hop = -math.sin(math.pi * span(since, 0, .35)) * 5 if since < .35 else 0
        lift = ease_out(span(since, .05, .3)) * (1 - ease_both(span(since, .9, 1.3)))
        # Unselected heroes wait in the shadow of their alcove.
        shade = .55 * (1 - light)
        hand = art.draw_hero(pixels, middle - 5, FLOOR + hop, room["stops"], clock=clock + index, hand=(12, 13 + breath - round(10 * lift)), kind=kind,
                             gray=0, flash=shade or .7 * (1 - span(since, 0, .5)), flash_color=(26, 24, 36) if shade else WHITE)
        art.draw_weapon(pixels, *hand, 62 + 26 * lift, hero.arms, glow=hero.color if light > .8 else None, alpha=1 - shade * .8)
        if chosen and 0 <= since < 1.4:
            ring(pixels, middle, FLOOR, 4 + 24 * ease_out(span(since, .05, .8)), hero.color, 1 - span(since, .05, .8), .2)
            burst(pixels, middle, FLOOR - 12, span(since, .05, 1.2), count=46, color=mix(hero.color, WHITE, .4), end=dim(hero.color, .5), speed=26, gravity=20, seed=index + 2)
    return pixels


def _hall_text(canvas, room, clock, alpha):
    kind = KINDS[room["focus"]]
    hero = hero_at(kind, room["level"])
    for index, (name, middle) in enumerate(zip(KINDS, CENTERS)):
        other, limits = CLASSES[name], (middle - 14, middle + 16)
        here = index == room["focus"]
        ink = mix(other.color, WHITE, .2) if here else mix(other.color, (90, 90, 104), .3)
        _centered(canvas, 24, limits, [(other.name, ink, here)], alpha)
        points = room["left"][name]
        tag = [("✓ Your class", GREEN, True)] if name == room["kind"] else [(f"{points} skill point{'' if points == 1 else 's'} left" if points else "Ready to play", SOFT)]
        _centered(canvas, 25, limits, tag, alpha)
    top, bottom = HALL_PANEL
    _frame(canvas, PANEL, top, bottom, mix(EDGE, hero.color, .6), [(hero.name, hero.color, True)], alpha)
    _centered(canvas, top + 1, PANEL, [(hero.motto, mix(hero.color, WHITE, .55))], alpha)
    for row, (icon, move) in enumerate(zip((hero.icon, "◇", "✦"), hero.moves.values()), top + 2):
        power = room["powers"][kind][row - top - 2]
        _write(canvas, row, 6, [(icon + " ", hero.color, True), (move.name, INK, True)], alpha)
        _write(canvas, row, 27, [(f"{power:>3}%", mix(hero.color, WHITE, .2), True)], alpha)
        _write(canvas, row, 34, [(shorten(move.story, 88), SOFT)], alpha)
    _write(canvas, top + 5, 6, [("▲ ", hero.color, True), (hero.power, INK, True)], alpha)
    _write(canvas, top + 5, 34, [(shorten(hero.power_story, 88), SOFT)], alpha)
    points = room["left"][kind]
    extra = f" · {points} point{'' if points == 1 else 's'}" if points else ""
    _button(canvas, HALL_BUTTONS[0], [("⏎ ", GOLD, True), (f"{hero.name} skill tree", INK, True), (extra, GOLD, True)], GOLD, room, alpha)


def _button(canvas, place, parts, ink, room, alpha, enabled=True):
    name, left, right = place
    hover = room["hovered"] == ("button", name)
    behind = canvas.rows[BUTTON_ROW][left][2] or (20, 20, 28)
    canvas.box(BUTTON_ROW, left, BUTTON_ROW + 2, right, mix(behind, (WHITE if hover else dim(ink, .85)) if enabled else FAINT, alpha), clear=False)
    _centered(canvas, BUTTON_ROW + 1, (left, right), parts, alpha)


# ----------------------------------------------------------------------- sky

@lru_cache(maxsize=4)
def _night(kind):
    """A clear night, tinted by the class."""
    pixels, tint = Pixels(WIDTH, HEIGHT * 2), CLASSES[kind].color
    for y in range(HEIGHT * 2):
        for x in range(WIDTH):
            cloud = math.sin(x * .055 + math.sin(y * .09) * 1.6) * math.sin(y * .07 - x * .021 + 1) + .35 * math.sin(x * .13 + y * .11)
            band = clamp((cloud - .1) * .9)
            pixels.rows[y][x] = mix(mix((9, 11, 26), (22, 24, 46), y / (HEIGHT * 2)), tint, .13 * band)
    return pixels


def _sky(room, clock):
    kind = KINDS[room["focus"]]
    hero, ranks = CLASSES[kind], room["ranks"][kind]
    pixels = _night(kind).copy()
    rng = random.Random(5)
    for index in range(110):
        x, y, pace = rng.randrange(WIDTH), rng.randrange(SKY_PANEL[0] * 2 - 2), rng.uniform(.6, 2.2)
        if y // 2 + 1 in (3, 7, 13, 19, 26):
            # Words live on these rows and a speck would smear behind them.
            continue
        pixels.dot(x, y, (206, 214, 240), .16 + .22 * (.5 + .5 * math.sin(clock * pace + index)))
    streak = clock % 11 / .8
    if streak < 1:
        for tail in range(9):
            pixels.dot(104 - 46 * streak + tail * 1.5, 12 + 13 * streak - tail * .45, WHITE, math.sin(math.pi * streak) * (1 - tail / 9))
    for branch in BRANCHES:
        for first, second in (("root", "left"), ("root", "right"), ("left", "crown"), ("right", "crown")):
            a, b = f"{branch}_{first}", f"{branch}_{second}"
            (x1, y1), (x2, y2) = star_spot(a), star_spot(b)
            full = hero.star(a).ranks if second == "crown" else min(OPENING, hero.star(a).ranks)
            part = clamp(ranks.get(a, 0) / full)
            steps = max(abs(x2 - x1), abs(y2 - y1))
            for step in range(4, steps - 3):
                along = step / steps
                x, y = x1 + (x2 - x1) * along, y1 + (y2 - y1) * along
                # A line fills with light as its first star is learned.
                if along <= part:
                    glint = max(0, 1 - abs(along - (clock * .45 + BRANCHES.index(branch) * .2) % 1.4) * 9)
                    pixels.dot(x, y, mix(hero.color, WHITE, .2 + .7 * glint), .62 + .38 * glint)
                elif step % 2:
                    pixels.dot(x, y, (112, 120, 150), .5)
        for place in PLACES:
            _star(pixels, hero, f"{branch}_{place}", room, clock, ranks)
    return pixels


GEMS = {5: ("..#..", ".###.", "#####", ".###.", "..#.."),
        7: ("...#...", "..###..", ".#####.", "#######", ".#####.", "..###..", "...#..."),
        9: ("....#....", "....#....", "...###...", "..#####..", "#########", "..#####..", "...###...", "....#....", "....#....")}


def _star(pixels, hero, key, room, clock, ranks):
    x, y = star_spot(key)
    star, rank = hero.star(key), ranks.get(key, 0)
    open_, focused = unlocked(hero.key, key, ranks), key == room["star"]
    crown = key.endswith("crown")
    share = rank / star.ranks
    pulse = .5 + .5 * math.sin(clock * 2.4 + x * .2 + y)
    tone = mix(hero.color, GOLD, .55) if crown else hero.color
    since = clock - room["pulses"].get(key, -99)
    if rank:
        pixels.disc(x, y, 6 + 3 * share + pulse, tone, .3 + .35 * share, soft=True)
    size = 9 if crown else 7
    if focused:
        # A slowly turning ring marks the chosen star.
        for step in range(20):
            angle = math.tau * step / 20 + clock * .6
            pixels.dot(x + math.cos(angle) * 7, y + math.sin(angle) * 5.4, WHITE, .9 if step % 5 < 3 else .15)
    base = mix(dim(tone, .5), tone, .35 + .65 * share) if rank else (96, 106, 140) if open_ else (72, 78, 106)
    pop = 1 + (.8 * (1 - span(since, 0, .3)) if since >= 0 else 0)
    half = size // 2
    for dy, line in enumerate(GEMS[size]):
        for dx, mark in enumerate(line):
            if mark == "#":
                edge = abs(dx - half) + abs(dy - half) >= half
                hot = clamp(1 - (abs(dx - half) + abs(dy - half)) / half) if rank else 0
                color = mix(base, WHITE, hot * (.5 + .4 * share)) if rank or not edge else mix(base, WHITE, .3 if open_ else .08)
                if not rank and not edge:
                    color = mix(base, (14, 16, 34), .65)
                pixels.dot(x + (dx - half) * pop, y + (dy - half) * pop, color)
    if since >= 0:
        flash = flare(1 - span(since, 0, .5), .25)
        pixels.disc(x, y, 5 + 7 * (1 - flash), WHITE, flash * .9, soft=True)
        reach = 26 if crown else 13
        ring(pixels, x, y, 4 + reach * ease_out(span(since, 0, .8)), tone, 1 - span(since, 0, .8))
        burst(pixels, x, y, span(since, 0, 1.1), count=60 if crown else 24, color=mix(tone, WHITE, .5), end=dim(tone, .4),
              speed=30 if crown else 17, gravity=8, seed=x + y)


def describe(hero, star, rank):
    """What a star does now and with one more rank: (now, next)."""
    say = lambda count: star.text.format(f"{star.amount * count:g}")
    return (say(rank) + "." if rank else ""), (say(rank + 1) + "." if rank < star.ranks else "")


def _sky_text(canvas, room, clock, alpha):
    kind = KINDS[room["focus"]]
    hero, ranks, left = hero_at(kind, room["level"]), room["ranks"][kind], room["left"][kind]
    _write(canvas, 3, 4, [("Level ", SOFT), (str(room["level"]), INK, True), (" · ", EDGE), ("one point every 2 levels", SOFT)], alpha)
    counter = f"✦ {left} skill point{'' if left == 1 else 's'} to spend" if left else "✦ Every point is spent"
    _write(canvas, 3, 124 - len(counter), [(counter, GOLD if left else SOFT, bool(left))], alpha)
    for branch, middle in zip(BRANCHES, CENTERS):
        name = hero.power if branch == "power" else hero.moves[branch].name
        here = room["star"].startswith(branch + "_")
        _centered(canvas, 7, (middle - 14, middle + 16), [(name, mix(hero.color, WHITE, .25) if here else SOFT, here)], alpha)
        for place in PLACES:
            key = f"{branch}_{place}"
            x, y = star_spot(key)
            star, rank = hero.star(key), ranks.get(key, 0)
            ink = GOLD if rank == star.ranks else mix(hero.color, WHITE, .3) if rank else MUTED if unlocked(kind, key, ranks) else (116, 122, 146)
            _centered(canvas, y // 2 + 4, (x - 5, x + 7), [(f"{rank}/{star.ranks}", ink, rank > 0)], alpha)
    star = hero.star(room["star"])
    rank = ranks.get(star.key, 0)
    now, later = describe(hero, star, rank)
    top, bottom = SKY_PANEL
    title = [(star.name, mix(hero.color, WHITE, .2), True), ("  ", INK), ("●" * rank, GOLD, True), ("○" * (star.ranks - rank), MUTED)]
    _frame(canvas, PANEL, top, bottom, mix(EDGE, hero.color, .6), title, alpha)
    both = bool(now and later)
    if now:
        _centered(canvas, top + 2 - both, PANEL, [("Now  ", MINT, True), (now, INK)], alpha)
    if later:
        _centered(canvas, top + 2, PANEL, [("Next  " if now else "Learn  ", GOLD, True), (later, INK if not now else SOFT)], alpha)
    obstacle = room["obstacle"]
    price = f"Costs {star.cost} skill point{'' if star.cost == 1 else 's'}"
    state = (obstacle, GREEN if obstacle == "Fully learned" else ROSE) if obstacle else (price, GOLD)
    _centered(canvas, top + 3 + both, PANEL, [(room["message"], GOLD, True)] if room["message"] else [state], alpha)
    learnable = not obstacle
    _button(canvas, SKY_BUTTONS[0], [("⏎ ", hero.color if learnable else MUTED, True), ("Learn", INK if learnable else MUTED, learnable)], hero.color, room, alpha, learnable)
    _button(canvas, SKY_BUTTONS[1], [("[⌫] ", MINT if rank else MUTED, True), ("Take back one", INK if rank else MUTED)], MINT, room, alpha, rank > 0)
    _button(canvas, SKY_BUTTONS[2], [("[R] ", ROSE if ranks else MUTED, True), ("Start over", INK if ranks else MUTED)], ROSE, room, alpha, bool(ranks))


# -------------------------------------------------------------------- moment

def class_canvas(room, clock, view=0.0, appear=1.0):
    """Draw the hall, the sky, or the climb between them."""
    kind = KINDS[room["focus"]]
    moving = 0 < view < 1
    if moving:
        shift = round(ease_both(view) * HEIGHT * 2)
        # The sky hangs right above the hall, so the camera sees both.
        sky, hall = _sky(room, clock), _hall(room, clock, room["flare"])
        pixels = Pixels(0, 0)
        pixels.width, pixels.height = WIDTH, HEIGHT * 2
        for x in range(WIDTH):
            # Battlements mark where the hall ends and the sky begins.
            for y in range(HEIGHT * 2 - (7 if x // 7 % 2 else 3), HEIGHT * 2):
                sky.rows[y][x] = (24, 22, 34)
        pixels.rows = [row[:] for row in (sky.rows + hall.rows)[HEIGHT * 2 - shift:HEIGHT * 4 - shift]]
    else:
        pixels = _sky(room, clock) if view else _hall(room, clock, room["flare"])
        _settle(pixels, (1, WIDTH), HEIGHT, HEIGHT, ())
        if not view:
            _settle(pixels, (1, WIDTH), 24, 25, ())
        else:
            _settle(pixels, (1, WIDTH), 3, 3, (3,))
            _settle(pixels, (1, WIDTH), 7, 7, (7,))
            for branch in BRANCHES:
                for place in PLACES:
                    x, y = star_spot(f"{branch}_{place}")
                    _settle(pixels, (x, x + 2), y // 2 + 4, y // 2 + 4, ())
        top, bottom = SKY_PANEL if view else HALL_PANEL
        for y in range(top * 2 - 1, bottom * 2 - 1):
            for x in range(PANEL[0], PANEL[1] - 1):
                pixels.rows[y][x] = dim(pixels.rows[y][x], .62)
        _settle(pixels, PANEL, top, bottom, range(top, bottom + 1))
        for _, left, right in SKY_BUTTONS if view else HALL_BUTTONS:
            _settle(pixels, (left, right), BUTTON_ROW, BUTTON_ROW + 2, (BUTTON_ROW + 1,))
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    if moving:
        return canvas
    hero = CLASSES[kind]
    alpha = ease_out(appear)
    draw_title(canvas, 2, 3, hero.name if view else "Skillie HQ", hero.color if view else GOLD, clock=clock if alpha >= 1 else None, alpha=alpha, right=124)
    if view:
        _sky_text(canvas, room, clock, alpha)
        entries = (("← ↑ ↓ →", "move"), ("Enter", "learn"), ("Tab", "next class"), ("Esc", "back to the lobby"))
    else:
        _hall_text(canvas, room, clock, alpha)
        entries = (("← →", "look around"), ("Enter", "climb to the skill tree"), ("Esc", "back to the city"))
    if alpha >= 1:
        hint(canvas, HEIGHT, 1, WIDTH, entries)
    return canvas
