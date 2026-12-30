"""The armoury behind the gear lists: the chosen piece on a stand, and the hero beside it."""
from functools import lru_cache
import math
import random
import time
from types import SimpleNamespace

from Scripts.potions import HEAL, POTIONS, SPECIAL
from Scripts.Screens import duel_art as art
from Scripts.Screens.canvas import HEIGHT, WIDTH, Canvas, Pixels, bake, dim, draw_title, ease_out, mix, span

WHITE, BRASS, WOOD = (255, 255, 255), (222, 178, 102), (134, 92, 68)
# Wall and light of every category.
TONES = {
    "Weapons": ((44, 34, 38), (255, 206, 140)),
    "Bodywear": ((30, 40, 50), (170, 214, 250)),
    "Helmets": ((42, 36, 34), (255, 190, 140)),
    "Fragments": ((36, 31, 54), (206, 180, 255)),
    "Consumables": ((30, 42, 44), (160, 236, 214)),
}
TITLES = {"Bodywear": "Armour", "Consumables": "Potions"}
SPRITES = {
    "book": (
        ".DDDDDDDDDDD..", "DLLLLLLLLLLLd.", "DLllllllllLLdw", "DLLLLggLLLLLdw", "DLLLgwwgLLLLdw", "DLLgwLLwgLLLdw", "DLLgwLLwgLLLdw",
        "DLLLgwwgLLLLdw", "DLLLLggLLLLLdw", "DLllllllllLLdw", "DLLLLLLLLLLLdw", "DddddddddddddW", ".DwwwwwwwwwwwW", "..DDDDDDDDDDD.",
    ),
    "axe": (
        "...dllL..bb...", "..dlLLLLgbbg..", ".dlLLLLLLbbLd.", ".dlLLLLLLbbLLd", ".dlLLLLLLbbLLd", ".dlLLLLLLbbLd.", "..dlLLLLgbbg..",
        "...dllL..bb...", ".........bb...", ".........bb...", ".........bb...", ".........bb...", ".........bb...", ".........gg...",
    ),
    "knife": (
        "...........ww.", "..........wLl.", ".........wLld.", "........wLld..", ".......wLld...", "......wLld....", ".....wLld.....",
        "....gLld......", "...gggd.......", "...bbgg.......", "..bbb.........", ".bbb..........", ".pb...........",
    ),
    "hammer": (
        ".dddddddddddd.", ".dlllllllllLd.", ".dlLLLLLLLLDd.", ".dlLLLLLLLLDd.", ".dLDDDggDDDDd.", ".dddddggddddd.", "......bb......",
        "......bb......", "......bb......", "......bb......", "......bb......", "......bb......", "......gg......",
    ),
    "pistol": (
        "..............", ".dddddddddddd.", "dlllllllllllld", "dLLLLLLLLLLLLw", "dLDDDDDDDLLLLd", ".ddddddddddddd", ".dbbbg.g......", ".dbbb.gg......",
        ".dbbb.........", "dbbbb.........", "dbbb..........", "ddddd.........",
    ),
    "shoe": (
        "..dddd........", "..dLLLd.......", "..dLLLd.......", "..dlLLLd......", "..dlLwLLd.....", "..dlLLwLLd....", "..dlLLLwLLdd..",
        "..dllLLLLLLLd.", "..dlllLLLLLLLd", "..dddddddddddd", "..DDDDDDDDDDDD", "..DDD.........",
    ),
    "ladder": (
        "...wl....wl...", "...LL....LL...", "...LgbbbbgL...", "...LL....LL...", "...LL....LL...", "...LgbbbbgL...", "...LL....LL...",
        "...LL....LL...", "...LgbbbbgL...", "...LL....LL...", "...LL....LL...", "...LgbbbbgL...", "...LL....LL...", "...dd....dd...",
    ),
    "coat": (
        "....ddwwdd....", "..ddLLwwLLdd..", ".dlLLLdwLLLLd.", ".dlLLLdgLLLLd.", "dlLdLLdLLLdLLd", "dlLdLLdgLLdLLd", "dlLdLLdLLLdLLd",
        "dLLdLLdgLLdLLd", ".dddDDdDDDddd.", "...dLLdLLLd...", "...dLLdLLLd...", "...dLLdLLLd...", "...dLLdLLLd...", "...dddddddd...",
    ),
    "mat": (
        "..............", ".g.g.g.g.g.g..", "dddddddddddddd", "dllllllllllLLd", "dlLLLLLLLLLLLd", "dlLwLLwLwwLLLd", "dlLwwwwLLwLLLd",
        "dlLwLLwLwwLLLd", "dlLLLLLLLLLLLd", "dLLLLLLLLLLLLd", "dddddddddddddd", ".g.g.g.g.g.g..",
    ),
    "pot": (
        "......gg......", "...dddddddd...", "..dllllLLLLd..", ".dddddddddddd.", "ddLlLLLLLLLLdd", "d.dlLLLLLLLd.d", "dddlLLLLLLLddd",
        "..dlLLLLLLLd..", "..dlLLLLLLDd..", "...dLLLLLDd...", "....dddddd....",
    ),
    "cone": (
        "......ll......", ".....lLLd.....", ".....lLLd.....", "....wwwwww....", "....wwwwwW....", "...lLLLLLLd...", "...lLLLLLLd...",
        "..wwwwwwwwwW..", "..wwwwwwwwwW..", ".lLLLLLLLLLLd.", ".lLLLLLLLLLLd.", "dddddddddddddd", "DDDDDDDDDDDDDD",
    ),
    "stick": (
        "......bb......", "...vv.bb......", "...vvvbb.vv...", "....vvbbvvv...", "......bbvv....", "......bb......", ".wwwwwwwwwwww.", ".wWwWWwWwWWWw.",
        ".wWWwWWWWwWWw.", ".wwwwwwwwwwww.", "......bb......", "......bb......", "......bb......", "......bb......",
    ),
    "crown": (
        "..............", ".g...g..g...g.", ".gg.ggggg.ggg.", ".gLgLLggLLgLg.", ".gLLlLLLLlLLg.", ".gllLlggLLlLg.", ".gLLLLggLLLLg.", ".gLllLLLLllLg.",
        ".gddddddddddg.", ".dgdwdgdwdgdd.", ".ggggggggggggg", "..dddddddddd..",
    ),
    "mallet": (
        "...wwwwwwww...", "..lLLlLLlLLd..", "..LdLLdLLdLd..", "..lLLlLLlLLd..", "..LdLLdLLdLd..", "..lLLlLLlLLd..", "...dddddddd...", "......bb......",
        "......bb......", "......bb......", "......bb......", "......bb......", ".....gggg.....", "......bb......",
    ),
    "tent": (
        "...b..........", "..bbb.........", ".gggggggggggg.", "dLlLLLLLLLLLLd", "dLlLLLLLLLLLLd", "dLLLLLLLLLLLDd", ".gggggggggggg.", "dLlLLLLLLLLLLd",
        "dLLLLLLLLLLLDd", "dLLLLLLLLLLDDd", ".gggggggggggg.", "..........bbb.", "...........b..",
    ),
    "toothpick": (
        "............lw", "...........lLl", "..........lLL.", ".........lLL..", "........lLL...", ".......lLL....", "......lLL.....", ".....lLL......",
        "....lLL.......", "...vvL........", "..vvv.........", ".gvg..........", "ggg...........", "dg............",
    ),
    "mitts": (
        "...pppppppp...", "..pPPPPPPPPp..", "..LLLLLLLLLL..", "pLLlLLLLLlLLLp", "pLLLLLwLLLLLLp", "pLlLLwwwLLlLLp", "pLLLLLwLLLLLLp", "PpLLLLLLLLLLpP",
        ".PLLlLLLLlLLP.", "..LLLLLLLLLL..", "..LlLLLLLLlL..", "..dLLLddLLLd..", "..dddd..dddd..",
    ),
    "nightcap": (
        "......LLL.....", "....LLlLLLL...", "...LlLLLLLLL..", "..LLLLwLLLdLL.", "..LlLLLLLd.dLL", ".LLLLLLwLL..dL", ".LLwLLLLLLd..d", ".LLLLLLLwLL.ww",
        "LLLlLLLLLLL.ww", "wwwwwwwwwwww..", "wWwwWwwWwwWw..", ".wwwwwwwwww...",
    ),
    "lantern": (
        ".....gggg.....", "....g....g....", "....gggggg....", "...gddddddg...", "...gLwwwwLg...", "..gLwwwwwwLg..", "..gLwwllwwLg..", "..gLwwllwwLg..",
        "..gLLwwwwLLg..", "...gLLLLLLg...", "...gddddddg...", "....gggggg....",
    ),
    "robe": (
        "....LL..LL....", "...LLLggLLL...", "..LLlLLLLlLL..", ".LLLLLwwLLLLL.", "LLlLLLwwLLLlLL", "LLL.LLwwLL.LLL", "LL..LlwwlL..LL", "dd..ggggggg.dd",
        "....LLwwLL....", "...LLlwwlLL...", "...LLLwwLLL...", "..LLlLwwLlLL..", "..LLLLwwLLLL..", "..dddddddddd..",
    ),
    "pointer": (
        "...........ww.", "..........wLLw", "..........LLL.", ".........bbL..", "........bb....", ".......bb.....", "......vb......", ".....bbvv.....",
        "....bb........", "...bb.........", "..gg..........", ".bb...........", "bb............", "b.............",
    ),
    "muffs": (
        "....gggggg....", "..ggg....ggg..", ".gg........gg.", ".g..........g.", ".g..........g.", "ddd........ddd", "dlLd......dlLd", "dLLLd....dLLLd",
        "dLLLd....dLLLd", "dLLLd....dLLLd", "dLLd......dLLd", "ddd........ddd",
    ),
    "drumstick": (
        "..........pp..", ".........pRPP.", "........ppppP.", ".......ppPpPP.", "......bbPPPP..", ".....bbb......", "....bbb.......", "...bbb........",
        "..bbb.........", ".gbb..........", "ggg...........", ".g............",
    ),
    "cloak": (
        "....gggggg....", "...dLLggLLd...", "..dLlLLLLLLd..", "..dLlLLLLLLd..", ".dLlLLLLLLDDd.", ".dLlLLLLLLDDd.", ".dLlLLLLLLLDd.", "dLlLLLLLLLLDDd",
        "dLlLLLLLLLLLDd", "dLlLLdLLLDLLDd", "dLlLdpdLdpdLDd", "dLddpRpdpRpddd", ".dpppp.pppp.p.", "..p..p..p.....",
    ),
    "visor": (
        "......pp......", ".....pppp.....", "....dddddd....", "..ddLlLLLLdd..", ".dLlLLLLLLDDd.", ".dLlLLLLLLDDd.", ".dddddddddddd.", ".dwWdwWdwWdDd.",
        ".dddddddddddd.", ".dLdLdLdLdDDd.", ".dLdLdLdLdDDd.", "..dLLLLLLDDd..", "...dddddddd...",
    ),
    "opinion": (
        "....wwwwww....", "...wwwwwwww...", "...wddwwddw...", "...wdcwwcdw...", "...wwwddwww...", "....wdwdww....", "....wwwwww....", "......bb......",
        ".....LbbL.....", "......bb......", "......bb......", "......bb......", "......bb......", "......gg......",
    ),
    "scales": (
        "...dd....dd...", "..dLLd..dLLd..", ".dLlLLddLlLLd.", ".dllLllLllLDd.", ".dLLdLLdLLdDd.", "..dlLllLllLd..", "..dLdLLdLLDd..", "..dllLllLlDd..",
        "..dLLdLLdLDd..", "..dlLllLllDd..", "..dLdLLdLLDd..", "..dddddddddd..", "...d.dd.dd.d..",
    ),
    "flower": (
        "....LL.LL.....", "...LllLllL....", "...LlwgwlL....", "....LggggL....", "...LlwgwlL....", "...LllLllL....", "....LL.LL.....", "......v.......",
        "......v.vv....", "..vv..vvv.....", "...vvvv.......", "......v.......", "......v.......", "......v.......",
    ),
    "ring": (
        ".....www......", "....wLLlw.....", "....lLLLd.....", ".....lLd......", "....gggggg....", "...gg....gg...", "..gg......gg..",
        "..g........g..", "..g........g..", "..gg......gg..", "...gg....gg...", "....gggggg....",
    ),
    "necklace": (
        "..gg......gg..", ".g..........g.", ".g..........g.", ".g..........g.", "..g........g..", "..g........g..", "...g......g...", "....gg..gg....",
        "......gg......", ".....wLLd.....", "....wLLLLd....", "....lLLLLd....", ".....lLLd.....", "......dd......",
    ),
    "bracelet": (
        "....gggggg....", "..ggLLggLLgg..", ".gg........gg.", ".L..........L.", "gl..........lg", "gL..........Lg", ".g..........g.",
        ".gg........gg.", "..ggLLwwLLgg..", "...dglLLlgd...", "......dd......",
    ),
    "potion": (
        ".....bbbb.....", ".....bbbb.....", "....wccccw....", ".....wccw.....", ".....wccw.....", "....wccccw....", "...wcpppppw...", "..wcpppppppw..",
        "..wpRpppppPw..", "..wpRppppPPw..", "..wppppppPPw..", "...wpppPPPw...", "....wwwwww....",
    ),
}
SPRITES["dagger"] = SPRITES["knife"]
SPRITES.update({f"{key} potion": SPRITES["potion"] for key in SPECIAL})


@lru_cache(maxsize=64)
def _sprite(kind, tint):
    rows, liquid = SPRITES[kind], POTIONS[kind.split()[0]].tint if kind.endswith(" potion") else HEAL.tint
    palette = (("L", tint), ("l", mix(tint, WHITE, .4)), ("w", mix(tint, WHITE, .78)), ("W", (196, 188, 176)), ("d", dim(tint, .45)), ("D", dim(tint, .62)),
               ("g", BRASS), ("b", (150, 104, 74)), ("p", liquid), ("P", dim(liquid, .72)), ("R", mix(liquid, WHITE, .6)), ("c", (188, 214, 226)), ("v", (104, 176, 108)))
    return bake(rows, palette), max(map(len, rows)), len(rows)


LOCK = 1.0
SHACKLE = ("..www..", ".w...d.", ".w...d.", ".w...d.")
BODY = ("ggggggggg", "gYYYYYYYb", "gYYYkYYYb", "gYYYkYYYb", "gYYYYYYYb", "bbbbbbbbb")
LOCK_INKS = (("w", (214, 222, 236)), ("d", (140, 150, 172)), ("g", (255, 220, 132)), ("Y", (226, 172, 84)), ("b", (150, 102, 60)), ("k", (52, 36, 40)))


def _padlock(pixels, x, y, lift=0.0, alpha=1.0, flash=0.0):
    pixels.sprite(bake(SHACKLE, LOCK_INKS), x - 3, y - 7 - lift, alpha=alpha, flash=flash)
    pixels.sprite(bake(BODY, LOCK_INKS), x - 4, y - 3, alpha=alpha, flash=flash)


def _chain(pixels, middle, lift, t, closed):
    """Two chains cross the gear, or fall away from it."""
    for side in (-1, 1):
        for step in range(-11, 12, 2):
            shown = span(t, (step + 11) / 22 * .24, (step + 11) / 22 * .24 + .08) if closed else 1
            drop = 0 if closed else 46 * max(0, t - .18 - (step + 11) % 7 * .02) ** 2
            fade = shown * (1 - span(t, .72, LOCK) if closed else 1 - span(t, .3, .8))
            for index in range(2):
                pixels.dot(middle + side * (step + index), lift + step * .62 + drop, mix((168, 176, 196), WHITE, .5 * (index == 0)), fade)


def _latch(pixels, locked, t, lift):
    """The padlock closes over the gear and settles on the stand, or springs open."""
    rest_x, rest_y = 14, 42
    if t >= LOCK:
        if locked:
            _padlock(pixels, rest_x, rest_y)
        return
    _chain(pixels, 14, lift, t, locked)
    if locked:
        fall = ease_out(span(t, .1, .3))
        settle = ease_out(span(t, .66, LOCK))
        x, y = 14 + (rest_x - 14) * settle, lift - 16 * (1 - fall) + 1 + (rest_y - lift - 1) * settle
        since = t - .38
        if since >= 0:
            glow = 1 - span(since, 0, .4)
            pixels.disc(14, lift, 7 + 10 * (1 - glow), (255, 226, 150), .6 * glow, soft=True)
            for index in range(14):
                angle, reach = index * math.tau / 14, 6 + 14 * ease_out(span(since, 0, .45))
                pixels.dot(14 + math.cos(angle) * reach, lift + math.sin(angle) * reach, (255, 232, 170), glow)
        _padlock(pixels, x, y, 3 * (1 - span(t, .33, .38)), min(1, fall * 2), max(0, 1 - since / .25) if since >= 0 else 0)
        return
    opened = ease_out(span(t, 0, .14))
    drop = 60 * max(0, t - .3) ** 2
    _padlock(pixels, rest_x, rest_y - 5 * opened + drop, 3 * opened, 1 - span(t, .45, .75), max(0, 1 - t / .2))


def draw_gear(pixels, item, category, tint, x, y, clock, alpha):
    kind = str(getattr(item, "type_raw", "") or "").lower()
    kind = str(getattr(item, "slot", kind) or kind).lower() if category == "Fragments" else kind
    if kind in ("bow", "wand"):
        art.draw_weapon(pixels, x - (0 if kind == "bow" else 4), y + (0 if kind == "bow" else 3), 62, "bow" if kind == "bow" else "staff",
                        alpha=alpha, length=17 if kind == "bow" else 14, glow=tint if kind == "wand" else None)
        return
    if kind in SPRITES:
        sprite, width, height = _sprite(kind, tint)
    else:
        sprite, width, height = art.emblem(category, tint)
    pixels.sprite(sprite, x - width / 2, y - height / 2, alpha=alpha)


def gear_sprite(item, category, tint):
    """Return (pixels, width, height) of the very piece, for scenes that move, light up or break it.

    Without an item it is the emblem of the category.
    """
    if item is None:
        return art.emblem(category, tint)
    kind = "slot" if category == "Fragments" else "type_raw"
    return _portrait(str(getattr(item, kind, "") or getattr(item, "type_raw", "") or "").lower(), category, tint)


@lru_cache(maxsize=64)
def _portrait(kind, category, tint):
    if kind not in SPRITES and kind not in ("bow", "wand"):
        return art.emblem(category, tint)
    # Whatever looks the same on black and on white is solid. The rest is only glow.
    layers = []
    for ground in ((0, 0, 0), WHITE):
        layer = Pixels(40, 40)
        layer.rows = [[ground] * 40 for _ in range(40)]
        draw_gear(layer, SimpleNamespace(type_raw=kind, slot=kind), category, tint, 20, 20, 0, 1)
        layers.append(layer.rows)
    found = [(x, y, dark) for y, rows in enumerate(zip(*layers)) for x, (dark, light) in enumerate(zip(*rows)) if dark == light]
    left, top = min(x for x, _, _ in found), min(y for _, y, _ in found)
    return (tuple((x - left, y - top, color) for x, y, color in found),
            max(x for x, _, _ in found) - left + 1, max(y for _, y, _ in found) - top + 1)


@lru_cache(maxsize=12)
def armoury_walls(category, plain=False):
    """The room behind the gear. plain leaves out the shelf and the display floor."""
    wall, light = TONES[category]
    pixels, rng = Pixels(WIDTH, HEIGHT * 2), random.Random(category)
    for y in range(HEIGHT * 2):
        for x in range(WIDTH):
            row = y // 6
            joint = y % 6 == 5 or (x + row % 2 * 6 + row * 5) % 14 == 0
            tone = dim(wall, .78 if joint else rng.uniform(.94, 1.03))
            if x > 71:
                # The right side is a tall wooden cabinet that holds the list.
                tone = dim(mix(wall, WOOD, .2), .8 if (x - 72) % 9 == 0 else .94)
            pixels.rows[y][x] = dim(tone, 1.05 - .28 * abs(y - 28) / 44)
    for x in (71, 125):
        pixels.rect(x, 0, 1, HEIGHT * 2, dim(mix(wall, WOOD, .6), .8))
    if plain:
        pixels.disc(36, 30, 26, light, .12, soft=True)
        return pixels
    for y in range(44, 47):
        # The floor of the display, behind the frame's divider.
        for x in range(3, 69):
            pixels.rows[y][x] = dim(mix(wall, WOOD, .5), .9 if x % 9 else .7)
    pixels.disc(14, 27, 17, light, .3, soft=True)
    pixels.disc(32, 34, 17, light, .16, soft=True)
    # Shelves with a few quiet shapes sit above the stand.
    for x in (52, 60):
        pixels.rect(x, 14, 1, 5, dim(WOOD, .6))
    pixels.rect(48, 19, 18, 1, dim(WOOD, .8))
    for index in range(5):
        tall = 2 + index * 2 % 3
        pixels.rect(49 + index * 3, 19 - tall, 2, tall, mix(wall, light, .12 + index % 3 * .07))
    return pixels


def armoury(clock, told):
    category, item = told.get("category", "Weapons"), told.get("item")
    from Scripts.functions import player
    from Scripts.player_colors import color_stops
    from Scripts.Screens.inventory_screen import INVENTORY_RARITY_STYLES

    _, light = TONES[category]
    pixels = armoury_walls(category).copy()
    tint = INVENTORY_RARITY_STYLES.get(getattr(item, "rarity", None) or "03", INVENTORY_RARITY_STYLES["08"])[1]
    key = told.get("key")
    if told.get("seen") != key:
        told["seen"], told["came"] = key, clock if "seen" in told else clock - 9
    since = clock - told.get("came", -9) if clock else 9
    for y, half, tone in ((40, 9, 1.45), (41, 10, 1.1), (42, 8, .8), (43, 8, .8), (44, 10, .95)):
        for dx in range(-half, half + 1):
            pixels.dot(14 + dx, y, mix(dim((98, 90, 106), tone), tint, .3 if y == 40 else .06))
    if item is not None:
        fall = ease_out(span(since, 0, .28))
        hover = 29 - 7 * (1 - fall) + math.sin(clock * 1.7) * .9
        pixels.disc(14, 29, 13, tint, .2 + .05 * math.sin(clock * 1.7), soft=True)
        for dx in range(-5, 6):
            pixels.dot(14 + dx, 40, (12, 10, 18), .3 - abs(dx) * .04)
        draw_gear(pixels, item, category, tint, 14, hover, clock, max(.05, fall))
        if since < .7:
            for index in range(12):
                angle, reach = index * 2.4, 5 + 9 * ease_out(since / .7)
                pixels.dot(14 + math.cos(angle) * reach, 29 + math.sin(angle) * reach, mix(tint, WHITE, .5), 1 - since / .7)
        for index in range(4):
            rise = (clock * .3 + index * .25) % 1
            pixels.dot(6 + index * 5.4 + math.sin(clock + index) * 1.5, 39 - rise * 22, mix(tint, WHITE, .3), .5 * math.sin(rise * math.pi))
        # Locking happens on the stand. A closed padlock stays beside the gear.
        spot, at = told.get("latched", (None, -9.0))
        since = time.monotonic() - at if clock and spot == (key or (None,))[0] else LOCK
        if since < LOCK:
            told["busy"] = True
        else:
            told.pop("busy", None)
        _latch(pixels, int(getattr(item, "locked", 0) or 0) == 1, since, hover)
    pixels.rect(25, 45, 12, 1, (10, 8, 14), .35)
    from Scripts.Screens.home_scene import flipped_hero
    flipped_hero(pixels, 25, 45, color_stops(player), True, clock=clock, hand=(11, 14))
    for index in range(7):
        x = (index * 53 + clock * (1 + index % 3 * .5)) % WIDTH
        pixels.dot(x, 14 + (index * 19 + math.sin(clock * .6 + index) * 3) % 54, light, .07 + .04 * math.sin(clock + index))
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    draw_title(canvas, 2, 3, TITLES.get(category, category), mix(light, tint, .2), clock=clock, right=71)
    return canvas

