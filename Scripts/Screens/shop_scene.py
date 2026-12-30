"""Two shops in Evergreen City: Fragment™ Corp. and BigHardⓇ Tech."""
from functools import lru_cache
import math
import random

from Scripts.Screens import duel_art as art
from Scripts.Screens.canvas import (
    EDGE, HEIGHT, INK, MUTED, WIDTH, Canvas, Pixels, bake, caption, clamp, dim, ease_both, ease_in, ease_out, flare, mix, shorten, span,
)
from Scripts.Screens.battle_motion import burst
from Scripts.Screens.home_scene import IRON, Spot
from Scripts.Screens.room_scene import outline, room_words, shine, spot_target, walk_hero

WHITE, FLOOR = (255, 255, 255), 54
AMOUNTS = (1, 5, 10)
# Seconds of a purchase: the machine works, then the goods arrive.
WORK, DEAL = 1.1, .11
# A capsule flies, shakes before it cracks, and its shard takes a moment to reach the card.
FLY, SHAKE, SETTLE = .5, .55, .5
SHOPS = {
    "fragments": dict(title="Fragment Corp.", tone=(176, 244, 160), wall=((26, 46, 50), (38, 68, 66)), light=(190, 255, 190), thing="fragment",
                      labels=("1 fragment", "5 fragments", "10 fragments")),
    "potions": dict(title="BigHard Tech", tone=(134, 240, 236), wall=((24, 40, 58), (34, 60, 80)), light=(150, 240, 255), thing="potion",
                    labels=("1 potion", "5 potions", "10 potions")),
}
PLACES = ((40, 25), (70, 53), (102, 83))


def shop_spots(kind):
    shop = SHOPS[kind]
    return (Spot("back", "b", "City", 8, 10, 13, (2, 18, 18, 54), (255, 170, 160), True),) + tuple(
        Spot(str(amount), str(index + 1), label, 8, middle, stand, (middle - 13, 18, middle + 13, 54), shop["tone"])
        for index, (amount, label, (middle, stand)) in enumerate(zip(AMOUNTS, shop["labels"], PLACES))) + (
        (Spot("menu", "4", "Recipes", 10, 117, 104, (113, 36, 125, 54), (255, 214, 130)),) if kind == "potions" else ())


SPOTS = {kind: shop_spots(kind) for kind in SHOPS}
HELPER = bake((
    "...cccccc...", "..cccccccc..", "..ckkkkkkc..", "..ckwkkwkc..", "..ckkkkkkc..", "...cccccc...", ".....cc.....", "..wwwwwwww..", ".wwwwttwwww.",
    ".w.wwttww.w.", ".w.wwttww.w.", "...wwwwww...", "...ww..ww...", "...dd..dd...",
), (("c", (206, 218, 232)), ("k", (24, 34, 48)), ("w", (240, 246, 250)), ("t", (92, 200, 180)), ("d", (90, 104, 128))))


def _doors(pixels):
    pixels.rect(2, 18, 17, 36, (70, 92, 104))
    pixels.rect(3, 19, 15, 35, (24, 44, 64))
    pixels.rect(10, 19, 1, 35, (110, 140, 150))
    for index, (x, tall) in enumerate(((4, 13), (7, 20), (12, 16), (15, 10))):
        # Towers of the city stand behind the glass.
        pixels.rect(x, 54 - tall, 3, tall, (32, 62, 80))
        pixels.dot(x + 1, 56 - tall, (255, 232, 160))
        pixels.dot(x + index % 2, 60 - tall, (150, 240, 210))


def _machine(kind, size):
    """A vending machine. Bigger orders come out of a bigger one."""
    middle = PLACES[size][0]
    half, top = (8, 10, 12)[size], (27, 23, 19)[size]

    def draw(pixels):
        body = (74, 104, 104) if kind == "fragments" else (62, 88, 116)
        pixels.rect(middle - half, top, half * 2 + 1, FLOOR - top, dim(body, .85))
        pixels.rect(middle - half, top, half * 2 + 1, 2, mix(body, WHITE, .3))
        pixels.rect(middle - half, top, 1, FLOOR - top, mix(body, WHITE, .16))
        pixels.rect(middle - half + 2, top + 4, half * 2 - 3, FLOOR - top - 15, (14, 26, 36))
        pixels.rect(middle - half + 2, FLOOR - 9, half * 2 - 3, 6, dim(body, .6))
        pixels.rect(middle - half + 4, FLOOR - 8, half * 2 - 7, 4, (12, 18, 26))
        pixels.rect(middle - half, FLOOR - 1, half * 2 + 1, 1, dim(body, .5))
    return draw


def _counter(pixels):
    """Where the helper stands, with the recipes on a little screen."""
    pixels.rect(112, 52, 14, 2, (70, 120, 124))


PARTS = {kind: {"back": _doors, **{str(amount): _machine(kind, index) for index, amount in enumerate(AMOUNTS)}} for kind in SHOPS}
PARTS["potions"]["menu"] = _counter


@lru_cache(maxsize=4)
def _room(kind, bare=False):
    """The shop, or only its wall and floor."""
    shop = SHOPS[kind]
    (wall, panel), light = shop["wall"], shop["light"]
    pixels, rng = Pixels(WIDTH, HEIGHT * 2), random.Random(kind)
    for y in range(HEIGHT * 2):
        for x in range(WIDTH):
            if y < FLOOR:
                seam = x % 18 == 0 or y in (16, 36)
                tone = dim(mix(wall, panel, y / FLOOR), .72 if seam else 1.12 if x % 18 == 1 else 1)
            else:
                depth = y - FLOOR
                tone = dim(mix(panel, (16, 24, 36), depth / 20), .8 if depth in (0, 5, 12) or (x + depth * (x - 63) // 26) % 17 == 0 else 1.04)
            pixels.rows[y][x] = tone
    # A light strip runs along the wall, and its shine lies on the floor.
    pixels.rect(20, 12, 106, 1, mix(light, WHITE, .3))
    for x in range(20, WIDTH):
        for y in range(13, 21):
            pixels.dot(x, y, light, .13 * (1 - (y - 13) / 8))
    if bare:
        return pixels
    for part in PARTS[kind].values():
        part(pixels)
    for middle, _ in PLACES:
        pixels.disc(middle, 58, 12, light, .16, soft=True)
    for _ in range(5):
        x = rng.randrange(116, 125)
        pixels.rect(x, rng.randrange(24, 50), 1, 3, IRON)
    return pixels


@lru_cache(maxsize=8)
def _outline(kind, name):
    return outline(PARTS[kind][name])


@lru_cache(maxsize=16)
def _shard(tone):
    return bake(("..w..", ".wLl.", "wLLLd", "wLLLd", ".LLd.", "..d.."), (("w", mix(tone, WHITE, .75)), ("L", tone), ("l", mix(tone, WHITE, .4)), ("d", dim(tone, .55))))


TINTS = ((130, 226, 170), (150, 200, 250), (222, 170, 250), (250, 206, 130), (250, 150, 150))


def _stock(pixels, kind, clock, busy, bottle=art.FLASK):
    """What floats behind the glass of every machine."""
    for size, (middle, _) in enumerate(PLACES):
        half, top = (8, 10, 12)[size], (27, 23, 19)[size]
        working = busy is not None and busy[0] == size
        pace = 1 + 7 * working * (1 - span(busy[1], WORK - .2, WORK)) if working else 1
        light = SHOPS[kind]["light"]
        pixels.disc(middle, (top + FLOOR - 9) / 2, half + 2, light, .16 + .1 * math.sin(clock * 1.7 + size) + .3 * working, soft=True)
        inside = FLOOR - 13 - top
        for index in range((2, 4, 6)[size]):
            if kind == "fragments":
                angle = clock * .9 * pace + index * math.tau / (2, 4, 6)[size]
                x, y = middle + math.cos(angle) * (half - 5), top + 4 + inside / 2 + math.sin(angle) * (inside / 2 - 4)
                pixels.sprite(_shard(TINTS[index % 5]), x - 2, y - 3, alpha=.95)
            else:
                rows = (1, 2, 2)[size]
                x = middle + (index // rows - ((2, 4, 6)[size] / rows - 1) / 2) * 6
                y = top + 6 + index % rows * 10 + math.sin(clock * 1.6 * pace + index) * .8
                pixels.sprite(bottle, x - 2, y)
        for index in range(3):
            lamp = math.sin(clock * (3 + 6 * working) + index * 2 + size) > 0
            pixels.dot(middle + half - 2 - index * 2, FLOOR - 11, ((255, 110, 110), (255, 214, 120), (130, 240, 160))[index], 1 if lamp else .35)
        if working:
            pixels.disc(middle, FLOOR - 6, 7, light, .6 * math.sin(math.pi * span(busy[1], 0, WORK + .3)), soft=True)


def _slots(count):
    """(left column, top row, width) of every card."""
    columns, wide = min(5, count), 24
    left, top = 64 - columns * wide // 2, 13 if count <= 5 else 10
    return [(left + index % columns * wide, top + index // columns * 5, wide - 1) for index in range(count)]


def drop_time(index):
    """When a capsule leaves the machine."""
    return WORK + index * .1


def open_time(index, count):
    """When a capsule cracks. They wait for the last one to land, then open in turn."""
    return drop_time(count - 1) + FLY + SHAKE + .15 + index * (.42 if count <= 5 else .3)


def _capsule(pixels, x, y, size, tone, *, glow=0.0, gap=0.0, alpha=1.0):
    """A sealed ball: glass above, white below. gap pulls the halves apart."""
    reach = math.ceil(size)
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            away = math.hypot(dx, dy)
            if away > size + .2:
                continue
            upper = dy < 0
            color = (150, 226, 190) if upper else (236, 240, 244)
            color = dim(color, 1 - .5 * max(0, (dx + dy) / (size * 2)) - (.22 if away > size - .8 else 0))
            if dy == 0:
                color = mix((60, 84, 88), mix(tone, WHITE, .5), glow)
            if dx < 0 and dy < 0 and abs(math.hypot(dx + size * .4, dy + size * .4)) < size * .24:
                color = WHITE
            # The color of the piece shines through more and more before it opens.
            pixels.dot(x + dx + (dx * gap * .05), y + dy + (-gap if upper else gap), mix(color, tone, .45 * glow if upper else .2 * glow), alpha)


def _opening(pixels, bought, t):
    """Capsules tumble out of the tray, shake, and break open. Returns the shards still in the air."""
    pieces, flying = bought["pieces"], []
    count, start = len(pieces), PLACES[bought["size"]][0]
    size = 8 if count == 1 else 5 if count <= 5 else 4
    for index, (piece, (left, top, wide)) in enumerate(zip(pieces, _slots(count))):
        tone, x1, y1 = piece["tint"], left + wide // 2 - 1, top * 2 + 3
        fly, cracked = span(t, drop_time(index), drop_time(index) + FLY), t - open_time(index, count)
        if fly <= 0:
            continue
        if cracked < 0:
            part = ease_out(fly)
            x, y = start + (x1 - start) * part, FLOOR - 6 + (y1 - FLOOR + 6) * part - math.sin(math.pi * fly) * 9
            y += abs(math.sin((t - drop_time(index) - FLY) * 13)) * -2.5 * (1 - span(t, drop_time(index) + FLY, drop_time(index) + FLY + .35)) if fly >= 1 else 0
            stir = span(cracked, -SHAKE, 0)
            x += math.sin(cracked * 46) * 1.6 * stir
            if stir:
                pixels.disc(x, y, size + 5 * stir, tone, .55 * stir, soft=True)
            _capsule(pixels, x, y, .6 * size + .4 * size * part, tone, glow=stir)
            continue
        flash = 1 - span(cracked, 0, .45)
        if flash > 0:
            pixels.disc(x1, y1, size + 11, mix(tone, WHITE, flash), .85 * flare(flash, .2), soft=True)
            for ray in range(10):
                angle = ray * math.tau / 10 + index
                for step in range(size, round(size + 13 * ease_out(1 - flash))):
                    pixels.dot(x1 + math.cos(angle) * step, y1 + math.sin(angle) * step, mix(tone, WHITE, .5), .6 * flash)
            _capsule(pixels, x1, y1, size, tone, glow=1, gap=1 + 9 * ease_out(span(cracked, 0, .4)), alpha=flash)
        burst(pixels, x1, y1, span(cracked, 0, 1), count=30 if count == 1 else 16, color=mix(tone, WHITE, .6), end=tone, speed=26, gravity=22, seed=index + 3)
        settle = span(cracked, .1, SETTLE)
        if settle < 1:
            part = ease_both(settle)
            flying.append((tone, x1 - 2 + (left + 1 - x1 + 2) * part, y1 - 3 + (top * 2 + 1 - y1 + 3) * part - math.sin(math.pi * settle) * 6, 1 - settle))
    return flying


def _card(canvas, left, top, wide, piece, t):
    """What was inside. t counts from the moment its capsule broke."""
    if t < .12:
        return
    glow, shown = 1 - span(t, .12, .8), ease_out(span(t, .12, .45))
    tone = piece["tint"]
    ink = lambda color: mix((30, 52, 54), mix(color, WHITE, glow * .7), shown)
    canvas.box(top, left, top + 4, left + wide - 1, ink(mix(EDGE, tone, .7)), clear=False)
    if t >= SETTLE:
        shard = Pixels(5, 6)
        shard.sprite(_shard(tone), 0, 0, flash=glow * .6)
        canvas.pixels(top + 1, left + 2, shard)
    width = wide - 10
    canvas.put(top + 1, left + 9, shorten(piece["set"], width), ink(mix(tone, WHITE, .35)), True)
    canvas.put(top + 2, left + 9, piece["slot"], ink(INK))
    canvas.put(top + 3, left + 9, shorten(piece["stat"], width), ink((255, 224, 140)), True)


def _goods(canvas, pieces, t, flying):
    """The opened fragments on the bare wall."""
    for index, (piece, (left, top, wide)) in enumerate(zip(pieces, _slots(len(pieces)))):
        _card(canvas, left, top, wide, piece, t - open_time(index, len(pieces)))
    if flying:
        above = Pixels(WIDTH, HEIGHT * 2)
        for tone, x, y, flash in flying:
            above.sprite(_shard(tone), x, y, flash=flash)
        canvas.pixels(1, 1, above)


def goods_cues(count, kind):
    """(second, sound, pitch) once the machine has done its work."""
    if kind != "fragments":
        return [(WORK + index * DEAL * .7, "scene_flask", .9 + .035 * index) for index in range(count)]
    scale = (1, 9 / 8, 5 / 4, 3 / 2, 5 / 3)
    cues = [(drop_time(index) + FLY - .04, "scene_capsule", .94 + index * 7 % 5 * .03) for index in range(count)]
    # Every opening climbs a little further, so ten of them build up to the last.
    return cues + [(open_time(index, count), "scene_shard", .84 * scale[index % 5] * (1 if index < 5 else 1.5)) for index in range(count)]


def _flasks(pixels, bought, t, bottle=art.FLASK, tint=(255, 150, 170)):
    """Bought potions hop out of the tray and line up on the floor."""
    since, count = t - WORK, len(bought["pieces"])
    start = PLACES[bought["size"]][0]
    for index in range(count):
        part = span(since, index * DEAL * .7, index * DEAL * .7 + .5)
        if part <= 0:
            continue
        goal = 64 + (index - (count - 1) / 2) * 8
        x, y = start + (goal - start) * ease_out(part), FLOOR - 7 - math.sin(math.pi * part) * 14 + 5 * ease_in(part)
        pixels.disc(x, y + 3, 5, tint, .3 * (1 - span(part, .7, 1)), soft=True)
        pixels.rect(x - 2, FLOOR + 4, 4, 1, (10, 16, 24), .4 * part)
        pixels.sprite(bottle, x - 2, y, flash=1 - span(part, .5, 1))


def goods_time(count, kind):
    return open_time(count - 1, count) + 1.1 if kind == "fragments" else WORK + count * DEAL * .7 + .7


def shop_pixels(kind, look, clock):
    """The shop without words, as the ground for a closer look."""
    pixels, brew = _room(kind).copy(), look.get("brew")
    _stock(pixels, kind, clock, None, art.flask(brew.tint) if brew else art.FLASK)
    walk_hero(pixels, look, clock)
    return pixels


def shop_canvas(kind, look, clock, bought=None, t=0.0):
    """look is a room look. bought holds size and pieces while a purchase is shown."""
    shop, brew = SHOPS[kind], look.get("brew")
    pixels = _room(kind).copy()
    bottle = art.flask(brew.tint) if brew else art.FLASK
    _stock(pixels, kind, clock, None if bought is None else (bought["size"], t), bottle)
    if look["chosen"]:
        shine(pixels, _outline(kind, look["chosen"]), clock, (220, 255, 240))
    opening = bought is not None and kind == "fragments"
    gone = drop_time(len(bought["pieces"])) + .1 if opening else 0
    showing = span(t, gone, gone + .4) if opening else 0
    if showing:
        # The machines slide out of the light, so the pieces have the wall to themselves.
        bare = _room(kind, True).rows
        for y in range(FLOOR + 4):
            pixels.rows[y] = [mix(color, plain, showing) for color, plain in zip(pixels.rows[y], bare[y])] if showing < 1 else bare[y][:]
    # A helper hovers behind the counter side and follows the hero's moves.
    lean = clamp((look["hero"] - 60) / 60, -1, 1)
    pixels.sprite(HELPER, 114 + lean, 38 + math.sin(clock * 2) * .9)
    pixels.rect(112, 52, 14, 2, dim(shop["tone"], .5))
    for index in range(8):
        x = (index * 47 + clock * (1.4 + index % 3 * .5)) % WIDTH
        pixels.dot(x, 20 + (index * 19 + math.sin(clock * .7 + index) * 3) % 32, shop["light"], .16)
    if bought is not None and kind == "potions":
        _flasks(pixels, bought, t, bottle, brew.tint if brew else (255, 150, 170))
    walk_hero(pixels, look, clock)
    flying = _opening(pixels, bought, t) if opening else ()
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    entries = (("← →", "walk"), ("Enter", "see the recipes" if look["chosen"] == "menu" else "buy" if bought is None else "buy again"), (look["back"], "back to the city"))
    room_words(canvas, look, SPOTS[kind], shop["title"], shop["tone"], clock, entries)
    if brew:
        caption(canvas, 33, [(f"{brew.icon} {brew.name}", mix(brew.tint, WHITE, .4), True), (f"   {brew.effect}", INK)])
    if opening:
        _goods(canvas, bought["pieces"], t, flying)
    return canvas


def shop_target(kind, event):
    return spot_target(event, SPOTS[kind])


def price_words(price, balance, number, tone):
    """The price line below the story."""
    if price > balance:
        return ((f"◈ {number(price)} gold", (255, 150, 150), True), (f"  ·  {number(price - balance)} short", MUTED))
    return ((f"◈ {number(price)} gold", tone, True), (f"  ·  {number(balance - price)} left", MUTED))
