"""The dressing room behind the character pages."""
from functools import lru_cache
import math
import random
import time

from Scripts.Screens import duel_art as art
from Scripts.Screens.battle_motion import ring
from Scripts.Screens.canvas import HEIGHT, WIDTH, Canvas, Pixels, bake, dim, draw_title, lay, mix, span

WHITE, BRASS, LAMP = (255, 255, 255), (222, 178, 102), (255, 222, 160)
# Wall, panel and light of every page. Dark enough that text stands on it as it is.
TONES = {
    1: ((30, 34, 52), (38, 43, 64), (150, 176, 255)),
    2: ((42, 32, 38), (52, 40, 46), (255, 204, 150)),
    3: ((34, 34, 44), (42, 42, 54), (255, 226, 170)),
    4: ((34, 32, 46), (42, 40, 56), (236, 200, 255)),
    5: ((36, 31, 42), (46, 39, 50), (255, 216, 140)),
}
SWORDS = (
    "............ww", "...........wLl", "..........wLl.", ".........wLl..", "........wLl...", ".......wLl....", "g.....wLl.....",
    ".g...wLl......", "..g.wLl.......", "...gLl........", "...bgg........", "..bb..g.......", ".bb....g......", "pp............",
)
SHIELD = (
    ".dddddddddddd.", "dllllllLLLLLLd", "dlLLLLLLLLLLDd", "dlLLLLwwLLLLDd", "dlLLLLwwLLLLDd", "dlLLwwwwwwLLDd", "dlLLwwwwwwLLDd",
    "dlLLLLwwLLLLDd", ".dLLLLwwLLLDd.", ".dlLLLwwLLLDd.", "..dLLLLLLLDd..", "...dLLLLLDd...", "....dLLLDd....", "......dd......",
)
HEART = (
    "..ddd....ddd..", ".dllLd..dLLLd.", "dlwwLLddLLLLDd", "dlwLLLLLLLLLDd", "dlLLLLLLLLLLDd", "dLLLLLLLLLLLDd", "dLLLLLLLLLLDDd",
    ".dLLLLLLLLDDd.", "..dLLLLLLDDd..", "...dLLLLDDd...", "....dLLDDd....", ".....dDDd.....", "......dd......",
)


def _palette(tint):
    return (("L", tint), ("l", mix(tint, WHITE, .4)), ("w", mix(tint, WHITE, .75)), ("d", dim(tint, .42)), ("D", dim(tint, .7)),
            ("g", BRASS), ("b", (150, 104, 74)), ("p", (206, 74, 92)))


@lru_cache(maxsize=8)
def _hall(page):
    wall, panel, light = TONES[page]
    pixels, rng = Pixels(WIDTH, HEIGHT * 2), random.Random(page)
    for y in range(HEIGHT * 2):
        for x in range(WIDTH):
            if x < 40:
                # The left side is an alcove of dark stone.
                row = y // 6
                joint = y % 6 == 5 or (x + row % 2 * 5 + row * 3) % 11 == 0
                tone = dim(wall, .74 if joint else rng.uniform(.9, 1.0))
            else:
                lane = (x - 40) % 21
                rib = lane in (0, 20)
                tone = dim(panel if 2 <= lane <= 18 else wall, .8 if rib else 1)
                if (lane - 10, y % 14 - 7) in ((0, -2), (-1, -1), (1, -1), (-2, 0), (2, 0), (-1, 1), (1, 1), (0, 2)):
                    tone = mix(tone, light, .07)
            pixels.rows[y][x] = dim(tone, 1.08 - .3 * abs(y - 30) / 42)
    pixels.rect(0, 12, WIDTH, 1, mix(wall, BRASS, .4))
    pixels.rect(0, 13, WIDTH, 1, dim(wall, .5))
    # An arch frames the hero, who stands on a lit pedestal.
    for y in range(16, 49):
        half = 17 if y >= 27 else round(17 * math.sqrt(max(0, 1 - ((27 - y) / 11.5) ** 2)))
        for dx in range(-half, half + 1):
            pixels.rows[y][20 + dx] = mix(dim(wall, .55), light, .05 + .1 * max(0, 1 - math.hypot(dx / 1.2, y - 32) / 20))
    pixels.disc(20, 33, 17, light, .17, soft=True)
    return pixels


@lru_cache(maxsize=32)
def _emblem(kind, tint):
    return bake({"attack": SWORDS, "defense": SHIELD, "health": HEART}[kind], _palette(tint))


def _pedestal(pixels, x, light):
    for y, half, tone in ((46, 7, 1.5), (47, 8, 1.1)):
        for dx in range(-half, half + 1):
            pixels.dot(x + dx, y, mix(dim((92, 90, 112), tone), light, .2 if y == 46 else .05))


def _hero(pixels, told, clock, light):
    stops = told.get("hero") or ((190, 196, 210),)
    x = 20 if told.get("center") else 12
    if told.get("shown", stops) != stops:
        told["changed"] = clock
    told["shown"] = stops
    for index in range(3):
        # Light falls on the pedestal in slowly swaying beams.
        lean = math.sin(clock * .5 + index * 2.1) * 2.5
        for y in range(17, 46):
            part = (y - 17) / 29
            pixels.dot(x + (index - 1) * 5 * part + lean * part, y, light, .1 * part)
    _pedestal(pixels, x, light)
    art.draw_hero(pixels, x - 6, 46, stops, clock=clock, hand=(11, 13))
    since = clock - told.get("changed", -9)
    if since < 1.1:
        for index in range(20):
            angle, reach = index * 2.4, 4 + 16 * (1 - (1 - min(1, since)) ** 2) * (.6 + index % 4 * .14)
            tone = stops[index % len(stops)]
            if 3 <= x + math.cos(angle) * reach <= 36:
                pixels.dot(x + math.cos(angle) * reach, 34 + math.sin(angle) * reach * .75, mix(tone, WHITE, .4), 1 - span(since, .5, 1.1))


def _attributes(pixels, told, clock):
    for index in range(12):
        # Rays turn slowly behind the sword.
        angle = clock * .35 + index * math.tau / 12
        for reach in range(5, 9):
            pixels.dot(50.5 + math.cos(angle) * reach, 25 + math.sin(angle) * reach, (255, 206, 112), .5 - .05 * reach)
    shift = math.sin(clock * 1.6) * .8
    pixels.sprite(_emblem("attack", (222, 228, 244)), 44, 18 + shift)
    glint = clock % 3.2 * 16
    if glint < 14:
        pixels.dot(56 - glint, 19 + glint + shift, WHITE, .9)
    pixels.sprite(_emblem("defense", (104, 172, 226)), 44, 55 + math.sin(clock * 1.3 + 1) * .7)
    sweep = clock * 13 % 46
    for y in range(57, 65):
        pixels.dot(45 + sweep - (y - 57) * .6 if sweep < 12 else -9, y, WHITE, .5)
    beat = clock % 1.25
    push = math.sin(min(1, beat / .16) * math.pi) + .6 * math.sin(max(0, min(1, (beat - .24) / .16)) * math.pi)
    tint = mix((244, 92, 104), (255, 150, 150), round(push * 4) / 6)
    if push > .1:
        pixels.disc(91.5, 61, 9.5, (255, 96, 110), .22 * push, soft=True)
    pixels.sprite(_emblem("health", tint), 85, 55 - round(push * .7))
    for step in range(7):
        # Steps of light, climbed again and again.
        tall = 2 + step * 2
        lit = max(0, 1 - abs(clock * 4 % 13 - step) / 2)
        tone = mix(mix((92, 190, 190), (186, 243, 219), step / 6), WHITE, .5 * lit)
        pixels.rect(85 + step * 2, 32 - tall, 2, tall, tone)
        pixels.rect(85 + step * 2, 32 - tall, 2, 1, mix(tone, WHITE, .45))
        pixels.rect(85 + step * 2, 31, 2, 1, dim(tone, .7))
    star = clock * 4 % 13
    if 6 < star < 11:
        pixels.dot(98, 15.5 - (star - 6) * .8, WHITE, 1 - (star - 6) / 5)


def _worn():
    from Scripts import functions as api
    from Scripts.Screens.inventory_screen import storeroom_tints

    pieces = dict(Weapons=getattr(api, "item", None), Helmets=getattr(api, "head", None), Bodywear=getattr(api, "armor", None))
    return {name: getattr(piece, "name", None) for name, piece in pieces.items()}, storeroom_tints()


def _equipment(pixels, told, clock):
    if "worn" not in told or clock - told.get("looked", -9) > 1:
        told["worn"], told["looked"] = _worn(), clock
    names, tints = told["worn"]
    for index, (category, x, y) in enumerate((("Weapons", 74, 21.5), ("Helmets", 74, 59), ("Bodywear", 118, 59))):
        if names[category]:
            sprite, width, height = art.emblem(category, tints[category])
            lift = math.sin(clock * 1.5 + index * 1.4) * .6
            pixels.disc(x, y, 9, tints[category], .16 + .05 * math.sin(clock * 1.5 + index), soft=True)
            pixels.sprite(sprite, x - width / 2, y - height / 2 + lift)


TITLES = {1: "Attributes", 2: "Equipment", 3: "Your class", 4: "Player color", 5: "Lifetime stats"}
POTS = ((226, 92, 98), (242, 160, 84), (240, 214, 112), (112, 200, 138), (104, 176, 226), (170, 130, 226))


def _studio(pixels, told, clock):
    # Paint runs down the alcove's edge into open pots.
    stops = told.get("hero") or ((190, 196, 210),)
    if not told.get("center"):
        for index in range(5):
            tone = stops[min(len(stops) - 1, index * len(stops) // 5)]
            x, y = 25 + index * 2.6, 24 + math.sin(clock * 1.1 + index * .9) * 1.2
            pixels.disc(x, y, 1.2, tone)
            drip = (clock * .35 + index * .23) % 1
            pixels.dot(x, y + 2 + drip * 9, tone, 1 - drip)
        for index, tone in enumerate(POTS[:3]):
            pixels.rect(25 + index * 4, 42, 3, 4, (112, 106, 124))
            pixels.rect(25 + index * 4, 41, 3, 1, tone)


TIERS = (((186, 126, 84), 1), ((196, 204, 220), 25), ((250, 206, 104), 100), ((160, 226, 246), 500))
CUP = ("#######", "#LLLLL#", "#lLLLD#", ".lLLLD.", ".lLLLD.", "..lLD..", "...L...", "...L...", "..lLD..", ".bbbbb.")


def _trophies(pixels, told, clock):
    from Scripts import functions as api

    player = api.player
    counts = (getattr(player, "battles_won", 0), getattr(player, "gear_levels_added", 0) // 5, getattr(player, "weapons_refined", 0), getattr(player, "gear_salvaged", 0))
    pixels.rect(84, 54, 39, 1, (150, 104, 74))
    pixels.rect(84, 55, 39, 1, (92, 62, 52))
    for index, count in enumerate(counts):
        x = 86 + index * 10
        earned = [tone for tone, need in TIERS if count >= need]
        tone = earned[-1] if earned else (58, 54, 68)
        if earned:
            pixels.disc(x + 3, 49, 7, tone, .2 + .06 * math.sin(clock * 1.4 + index), soft=True)
        pixels.sprite(bake(CUP, (("#", dim(tone, .75)), ("L", tone), ("l", mix(tone, WHITE, .5)), ("D", dim(tone, .7)), ("b", (112, 78, 62)))), x, 44)
        glint = (clock * .5 + index * .3) % 1
        if earned and glint < .25:
            pixels.dot(x + 1 + glint * 14, 45, WHITE, 1)
            pixels.dot(x + 1 + glint * 14, 46, WHITE, .5)


def _classes(pixels, told, clock):
    """The four classes side by side. The chosen one steps into the light."""
    from Scripts.Classes.roster import CLASSES

    stops, since = told.get("hero") or ((190, 196, 210),), time.monotonic() - told.get("chosen_at", -99.0)
    for index, (kind, hero) in enumerate(CLASSES.items()):
        middle, focused = 50 + index * 21, index == told.get("focus", 0)
        if focused:
            for y in range(15, 39):
                half = 3 + (y - 15) * .22
                for dx in range(round(-half), round(half) + 1):
                    pixels.dot(middle + dx, y, (255, 232, 180), .16 * (1 - abs(dx) / (half + 1)))
        for y, half, tone in ((38, 7, 1.4), (39, 8, 1.0)):
            pixels.rect(middle - half, y, half * 2 + 1, 1, mix(dim((92, 90, 112), tone), hero.color, .35 if focused else .08))
        hop = math.sin(math.pi * min(1, since / .35)) * 4 if kind == told.get("kind") and since < .35 else 0
        hand = art.draw_hero(pixels, middle - 6, 38 - hop, stops, clock=clock + index, hand=(11, 13), kind=kind, flash=0 if focused else .5, flash_color=(28, 27, 38))
        art.draw_weapon(pixels, *hand, 62, hero.arms, glow=hero.color if focused else None, alpha=1 if focused else .5)
        if kind == told.get("kind") and since < 1:
            told["busy"] = True
            ring(pixels, middle, 30, 4 + 18 * span(since, 0, .8), hero.color, 1 - span(since, 0, .8), .3)
        elif since > 1:
            told.pop("busy", None)


DISPLAYS = {1: _attributes, 2: _equipment, 3: _classes, 4: _studio, 5: _trophies}


def character_room(clock, told):
    page = told.get("page", 1)
    light = TONES[page][2]
    pixels = _hall(page).copy()
    _hero(pixels, told, clock, light)
    if not told.get("sub"):
        DISPLAYS[page](pixels, told, clock)
    for index in range(9):
        # Motes drift through the light.
        x = (index * 43 + clock * (1.2 + index % 3 * .5)) % WIDTH
        pixels.dot(x, 14 + (index * 17 + math.sin(clock * .6 + index) * 3) % 54, light, .07 + .05 * math.sin(clock * .9 + index * 1.3))
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    draw_title(canvas, 2, 1, TITLES[page], mix(light, (150, 160, 180), .25), clock=clock, right=WIDTH)
    if page == 5 and not told.get("sub"):
        for index, label in enumerate(("Wins", "Levels", "Refined", "Salvaged")):
            lay(canvas, 29, 90 + index * 10 - len(label) // 2, [(label, (206, 190, 170))])
    return canvas
