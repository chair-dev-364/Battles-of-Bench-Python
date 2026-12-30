"""After a victory: a chest throws three finds into the air, and the hero takes one with them."""
from functools import lru_cache
import math
from textwrap import wrap

from Scripts.potions import HEAL, POTIONS
from Scripts.spoils import CHESTS, RARE, TIERS
from Scripts.Screens import duel_art as art
from Scripts.Screens.armoury import SPRITES, _sprite
from Scripts.Screens.battle_motion import burst, ring
from Scripts.Screens.canvas import (
    BLUE, GOLD, GREEN, INK, MUTED, PEACH, VIOLET, WIDTH, Canvas, bake, caption, clamp, dim, draw_title, ease_both, ease_in, ease_out, flare, hint, mix, overshoot, span,
)
from Scripts.Screens.forge_scene import RARITY
from Scripts.Screens.potion_menu import flask

WHITE = (255, 255, 255)
FEET, CHEST, HERO = 69, 63, 33
SPOTS, HEIGHT, WIDE = (22, 63, 104), 26, 38
PANEL, PANEL_END = 19, 22
# The words about the chosen find stand right of the chest: top, left and right.
WORDS = 25, 84, 123
# Seconds: each find lands a little later than the one before, and the words appear a moment after the lid opens.
FLY, STEP, WORDS_AFTER = .55, .17, 1.03
# When the lid of each chest opens. Better ones are knocked up first, one rarity with every knock.
LIDS, KNOCK, KNOCKS = (.3, .42, 1.0, 1.4, 1.9, 2.55), .2, .36
OPENINGS = ("duel_chest_common", "duel_spoils", "duel_chest_special", "duel_chest_legendary", "duel_chest_divine", "duel_chest_ultra")
# How long taking something lasts, when a sack bursts, and how long that takes.
TAKE, BURST, REVEAL = 1.15, 1.25, 3.0
INKS = {"gold": GOLD, "gear": BLUE, "dust": (150, 190, 255), "supplies": GREEN, "fragment": (180, 244, 190), "sack": PEACH, "gem": VIOLET}
WOOD, DARK, BRASS = (142, 88, 56), (86, 50, 38), (236, 186, 92)
# Planks, the gaps between them, and the metal of every chest.
BUILT = (((118, 92, 72), (70, 54, 46), (138, 142, 152)), (WOOD, DARK, BRASS), ((58, 98, 146), (32, 54, 92), (206, 220, 234)),
         ((112, 62, 140), (62, 32, 86), (246, 192, 92)), ((226, 216, 190), (156, 138, 108), (255, 208, 96)), ((50, 34, 50), (24, 16, 28), (255, 122, 92)))

ART = {
    "gold": ("....bbb....", "...lLLLl...", "....bbb....", "...lLLLd...", "..lLLLLLd..", ".lLLgGLLLd.", ".lLLGgGLLd.", ".lLLgGgLLd.", "..dLLLLLd..", "gGg.ddd.gGg", ".ggg...ggg."),
    "dust": ("...bbbbb...", "...bbbbb...", "..w.....w..", ".w..s....w.", ".w....S..w.", ".w.s.....w.", ".w..SsS.sw.", ".wsSSsSSSw.", ".wSSSSSsSw.", "..wwwwwww.."),
    "gem": ("...wwwww...", "..wwlwllL..", ".wwllwlLLL.", "wwwwwwwLLLL", ".llLLlLLdd.", "..lLLlLdd..", "...lLlLd...", "....lLd....", ".....d....."),
    "sack": ("....b.b....", "....bbb....", "....rrr....", "...lLLLd...", "..lLLLLLd..", ".lLLqqLLLd.", ".lLLLLqLLd.", ".lLLLqLLLd.", ".lLLLLLLLd.", "..dLLqLLd..", "...ddddd..."),
    "supplies": ("...hhhhh...", "..h.....h..", ".h..pp...h.", ".hcrwwr.ch.", ".hccwwccch.", "bbbbbbbbbbb", "bBbBbBbBbBb", ".bBbBbBbBb.", ".bbbbbbbbb."),
}
PALETTE = {
    "gold": (("b", BRASS), ("l", (186, 130, 86)), ("L", (156, 100, 66)), ("d", (104, 64, 48)), ("g", (255, 222, 130)), ("G", (238, 176, 72))),
    "dust": (("b", (160, 112, 80)), ("w", (206, 222, 236)), ("s", (232, 240, 255)), ("S", (128, 170, 255))),
    "gem": (("w", (246, 236, 255)), ("l", (214, 176, 255)), ("L", (174, 122, 246)), ("d", (112, 72, 186))),
    "sack": (("b", BRASS), ("r", (190, 82, 70)), ("l", (214, 180, 136)), ("L", (184, 146, 104)), ("d", (126, 94, 70)), ("q", (92, 62, 52))),
    "supplies": (("h", (150, 104, 74)), ("b", (150, 104, 74)), ("B", (186, 136, 92)), ("c", (240, 232, 214)), ("p", (160, 112, 80)), ("w", (206, 222, 236)), ("r", HEAL.tint)),
}


def ink_of(spoil):
    return POTIONS[spoil.detail].tint if spoil.kind == "potion" else INKS[spoil.kind]


@lru_cache(maxsize=64)
def _doubled(kind, detail):
    """(pixels, width, height) of a find, every dot drawn as four."""
    if kind == "potion":
        sprite, width, height = flask(POTIONS[detail].tint), 9, 12
    elif kind == "gear":
        sprite, width, height = art.emblem(detail, (122, 195, 230), small=True)
        # Small pieces keep clear of their outline, so they get the size of the others.
    elif kind == "fragment" and detail in SPRITES:
        sprite, width, height = _sprite(detail, INKS["fragment"])
        return sprite, width, height
    else:
        lines = ART[kind]
        sprite, width, height = bake(lines, PALETTE[kind]), len(lines[0]), len(lines)
    return tuple((x * 2 + dx, y * 2 + dy, color) for x, y, color in sprite for dx in (0, 1) for dy in (0, 1)), width * 2, height * 2


def draw_find(pixels, spoil, x, y, *, size=1.0, alpha=1.0, flash=0.0, light=1.0):
    """One find around a middle. Smaller sizes are for its way out of the chest."""
    sprite, width, height = _doubled(spoil.kind, spoil.detail)
    if size < .98:
        # Every shown dot looks up its place in the full picture.
        sprite = tuple({(round(dx * size), round(dy * size)): color for dx, dy, color in sprite}.items())
        sprite = tuple((dx, dy, color) for (dx, dy), color in sprite)
    pixels.sprite(sprite, x - width * size / 2, y - height * size / 2, alpha=alpha, flash=flash, light=light)


def _chest(pixels, x, feet, lid, glow, shake=0, rarity=RARE, seam=0.0):
    """The chest from the front. lid runs from 0 (closed) to 1 (open). seam is the light that leaks out before that."""
    wood, dark, metal = BUILT[rarity]
    x = round(x + shake)
    pixels.rect(x - 15, feet, 31, 1, (6, 6, 10), .5)
    up = round(7 * clamp(lid))
    if up:
        pixels.rect(x - 12, feet - 12 - up, 25, up + 2, mix((40, 24, 24), glow, .55))
        pixels.rect(x - 10, feet - 12, 21, 2, mix(glow, WHITE, .5))
    # The front, its planks and its bands.
    pixels.rect(x - 13, feet - 10, 27, 10, wood)
    for row in (7, 4, 1):
        pixels.rect(x - 13, feet - row, 27, 1, dark)
    for band in (-13, -6, 5, 12):
        pixels.rect(x + band, feet - 10, 2, 10, metal)
        pixels.rect(x + band + 1, feet - 10, 1, 10, dim(metal, .7))
    top = feet - 15 - up
    pixels.rect(x - 12, top, 25, 1, mix(wood, WHITE, .2))
    pixels.rect(x - 13, top + 1, 27, 4 if up < 4 else 3, dim(wood, 1.1 if up < 4 else .8))
    pixels.rect(x - 13, top + (4 if up < 4 else 3), 27, 1, metal)
    for band in (-13, -6, 5, 12):
        pixels.rect(x + band, top + 1, 2, 3, metal)
    if seam and not up:
        pixels.rect(x - 12, feet - 11, 25, 1, mix(glow, WHITE, .4), seam)
    pixels.rect(x - 1, feet - 11, 3, 4, mix(metal, WHITE, .35))
    pixels.dot(x, feet - 9, dark)
    if rarity > RARE:
        # A stone in the lid. The best two also have horns and feet of metal.
        pixels.rect(x - 1, top + 1, 3, 2, mix(RARITY[CHESTS[rarity].code], WHITE, .25))
        if rarity > 3:
            for side in (-1, 1):
                pixels.rect(x + 14 * side, top - 2, 1, 4, metal)
                pixels.rect(x + (13 if side > 0 else -15), feet - 2, 3, 2, metal)


def _beam(pixels, x1, y1, x2, y2, color, strength):
    """Light from the chest that widens on its way up."""
    for y in range(round(y2), round(y1)):
        part = (y1 - y) / max(1, y1 - y2)
        middle, half = x1 + (x2 - x1) * part, 3 + 9 * part
        for x in range(round(middle - half), round(middle + half) + 1):
            pixels.dot(x, y, color, strength * (1 - abs(x - middle) / (half + 1)) * (1 - .55 * part))


@lru_cache(maxsize=4)
def _ground(place):
    pixels = art.backdrop(place, WIDTH, 72, 60).copy()
    for y, row in enumerate(pixels.rows):
        row[:] = [mix(dim(color or (12, 13, 18), .5), (16, 14, 34), .3) for color in row]
    return pixels


def spoils_target(event, count=3):
    """The find under a zero-based mouse position."""
    x, y = event.get("x", -1), event.get("y", -1)
    if not 6 <= y < PANEL_END:
        return None
    return next((index for index, middle in enumerate(SPOTS[:count]) if abs(x - middle) <= WIDE // 2), None)


def rarity_of(finds):
    return finds[0].rarity


def ready(finds):
    """The second from which something can be taken."""
    return LIDS[rarity_of(finds)] + WORDS_AFTER


def opening_cue(finds):
    return OPENINGS[rarity_of(finds)]


def _knocks(rarity):
    return [KNOCK + KNOCKS * index for index in range(rarity)] if rarity > RARE else []


def _landing(index, lid):
    return lid + index * STEP


def cues(finds):
    """(second, sound, pitch) of the chest opening."""
    rarity = rarity_of(finds)
    lid = LIDS[rarity]
    result = [(at, "duel_chest_knock", (1, 9 / 8, 5 / 4, 3 / 2, 5 / 3)[index]) for index, at in enumerate(_knocks(rarity))]
    # The rattle of a rare chest is part of its sound.
    result.append((0 if rarity == RARE else lid, OPENINGS[rarity], 1.0))
    for index, spoil in enumerate(finds):
        result.append((_landing(index, lid) + FLY * .8, "duel_spoils_land", (1, 9 / 8, 5 / 4)[index]))
        # From a legendary chest on, the opening itself is the big chord.
        if spoil.tier == 2 and rarity < 3:
            result.append((_landing(index, lid) + FLY, "duel_spoils_rare", 1.0))
    return sorted(result)


def _choice(canvas, spoil, middle, index, here, clock):
    """The words below a find. They rest on the scene, and arrows mark the chosen one."""
    left, right, ink = middle - WIDE // 2 + 1, middle + WIDE // 2 + 1, ink_of(spoil)
    glow = mix(ink, WHITE, .4 + .2 * math.sin(clock * 3.2))
    title = (spoil.title, mix(ink, WHITE, .35) if here else mix(ink, MUTED, .35), True)
    caption(canvas, PANEL + 1, [("› ", glow, True), title, (" ‹", glow, True)] if here else [title], left, right)
    caption(canvas, PANEL + 2, [(spoil.brief, INK if here else MUTED)], left, right)
    stars = [("  " + "★" * spoil.tier, mix(GOLD, WHITE, .3 if here else 0), True)] if spoil.tier else []
    caption(canvas, PANEL_END, [(f"[{index + 1}]", glow if here else MUTED, here), *stars], left, right)


def _behind(pixels, rarity, tone, clock, since, strength):
    """What a better chest does to the air behind it. since counts from the opening."""
    if rarity < 3 or since <= 0:
        return
    rise = ease_out(span(since, 0, .5))
    if rarity > 3:
        # A column of light reaches the sky and thins out again.
        half = 5 + 11 * rise
        level = strength * (.16 + .4 * (1 - span(since, .1, 1.3)))
        for x in range(round(CHEST - half), round(CHEST + half) + 1):
            edge = 1 - abs(x - CHEST) / (half + 1)
            for y in range(round((FEET - 14) * (1 - rise)), FEET - 14):
                pixels.dot(x, y, mix(tone, WHITE, .45 * edge), level * edge)
    count, reach = (10, 14, 20)[rarity - 3], (34, 44, 56)[rarity - 3] * rise
    for ray in range(count):
        angle = clock * .22 + ray * math.tau / count
        shade = mix(tone, GOLD, .7) if rarity == 5 and ray % 2 else tone
        for step in range(14, round(reach)):
            y = FEET - 14 + math.sin(angle) * step
            if y < FEET:
                pixels.dot(CHEST + math.cos(angle) * step * 1.15, y, shade, strength * .34 * (1 - step / 60))


def _around(pixels, rarity, tone, clock, since, strength):
    """Rings, sparks and embers of the opening."""
    if since <= 0:
        return
    for index in range((0, 0, 1, 1, 2, 3)[rarity]):
        out = span(since, index * .14, .75 + index * .14)
        if 0 < out < 1:
            ring(pixels, CHEST, FEET - 14, 8 + (34 + 9 * rarity) * ease_out(out), mix(tone, WHITE, .5 * (1 - out)), .75 * (1 - out), .72)
    if rarity == 0:
        # Mostly dust.
        burst(pixels, CHEST, FEET - 12, span(since, 0, .9), count=14, color=(172, 160, 146), end=(84, 78, 74), speed=20, gravity=16, seed=5)
        return
    color, end = ((255, 238, 178), (220, 130, 70)) if rarity == RARE else (mix(tone, WHITE, .6), tone)
    burst(pixels, CHEST, FEET - 15, span(since, 0, 1.1 + .12 * (rarity - 1)), count=34 + 16 * (rarity - 1), color=color, end=end, speed=36 + 7 * (rarity - 1), gravity=34, seed=5)
    if rarity > 3:
        # Divine light falls like snow, and ultra-divine embers rise.
        for spark in range(16 if rarity == 4 else 26):
            life = (clock * (.16 + .02 * (spark % 4)) + spark * .381) % 1
            y = 68 * (life if rarity == 4 else 1 - life)
            x = (spark * 47.3) % 124 + 4 * math.sin(clock * 1.3 + spark)
            pixels.dot(x, y, mix(tone, GOLD if spark % 3 else WHITE, .5), .75 * strength * math.sin(math.pi * life) * span(since, .2, 1))


def spoils_canvas(finds, chosen, clock, t, *, place="Goblin", stops=((156, 236, 216),), facts=(), taken=None):
    """t counts from the first moment, taken from the moment something was picked."""
    pixels, count = _ground(place).copy(), len(finds)
    ink, spoil = ink_of(finds[chosen]), finds[chosen]
    sack = spoil.inside is not None
    closing = 0 if taken is None else ease_in(span(taken, .3, .6))
    rarity = rarity_of(finds)
    opens, settled, knocks = LIDS[rarity], ready(finds), _knocks(rarity)
    lid = overshoot(span(t, opens - .12, opens + .16)) * (1 - closing)
    # Every knock shows the next rarity, until the chest is what it really is.
    done = sum(t >= at for at in knocks)
    look = done if knocks else rarity
    tone = RARITY[CHESTS[look].code]
    if knocks:
        since = t - knocks[done - 1] if done else 9
        rattle = math.sin(t * 60) * (1.2 + .3 * done) * (1 - span(since, 0, .22)) + math.sin(t * 74) * 1.1 * span(t, knocks[-1] + .2, opens - .05) * (t < opens)
        seam = span(done, 0, rarity) * (.55 + .45 * (1 - span(since, 0, .3)))
    else:
        since, seam = 9, 0
        rattle = math.sin(t * 60) * (1.4 if rarity else .8) * span(t, 0, .25) * (1 - span(t, opens - .1, opens))
    glow = mix((255, 226, 150) if rarity <= RARE else mix(tone, WHITE, .3), ink, .35 if t >= settled else 0)
    calm = 1 - .55 * span(t, opens + .9, opens + 1.7)
    if rarity == 5:
        # The world holds its breath before the last one.
        hush = .6 * span(t, knocks[-1] + .1, opens - .15) * (1 - span(t, opens, opens + .5))
        if hush:
            for row in pixels.rows:
                row[:] = [dim(color, 1 - hush) for color in row]
    _behind(pixels, rarity, tone, clock, t - opens, calm * (1 - closing))
    if since < .3:
        pixels.disc(CHEST, FEET - 8, 17 + 3 * done, tone, flare(.6 * (1 - since / .3), .15), soft=True)
    pixels.disc(CHEST, FEET - 13, 13 + 16 * lid, glow, .5 * lid + .06 * math.sin(clock * 2.3) * lid, soft=True)
    flash = flare(span(t, opens - .08, opens) * (1 - span(t, opens, opens + .4)) * (.4, 1, 1, 1.1, 1.3, 1.6)[rarity], .15)
    if flash:
        pixels.disc(CHEST, FEET - 15, (30, 46, 46, 52, 60, 72)[rarity], WHITE, .5 * flash, soft=True)
    if t >= settled and taken is None:
        _beam(pixels, CHEST, FEET - 14, SPOTS[chosen], HEIGHT + 6, ink, .2 + .04 * math.sin(clock * 3))
    # The hero stands beside the chest and lifts what they took.
    lift = 0 if taken is None else ease_out(span(taken, .12, .5))
    art.draw_hero(pixels, HERO, FEET, stops, clock=clock, hand=(12, 13 - round(9 * lift)))
    _chest(pixels, CHEST, FEET, lid, glow, rattle, look, seam)
    _around(pixels, rarity, tone, clock, t - opens, calm * (1 - closing))

    for index in sorted(range(count), key=lambda one: one == chosen):
        one, x1, here = finds[index], SPOTS[index], index == chosen
        out = span(t, _landing(index, opens), _landing(index, opens) + FLY)
        if out <= 0:
            continue
        part = ease_out(out)
        x, y = CHEST + (x1 - CHEST) * part, FEET - 16 + (HEIGHT - FEET + 16) * part - 7 * math.sin(math.pi * out)
        size, alpha, tone = .35 + .65 * part, 1.0, ink_of(one)
        light = 1 if here or t < settled else .75
        if out >= 1:
            y += math.sin(clock * 2.1 + index * 1.7) * 1.3 - 2 * here * span(t, settled - .2, settled)
        if taken is not None and here:
            continue
        if taken is not None:
            back = ease_in(span(taken, .04 + .05 * index, .4 + .05 * index))
            x, y, size, alpha = x + (CHEST - x) * back, y + (FEET - 15 - y) * back, 1 - .7 * back, 1 - span(back, .85, 1)
            if back >= 1:
                continue
        elif out >= 1:
            pixels.disc(x, y, 15, tone, .32 if here else .13, soft=True)
            if one.tier == 2 or here:
                for ray in range(10):
                    angle = clock * .5 + ray * math.tau / 10
                    for step in range(12, 20 if here else 17):
                        pixels.dot(x + math.cos(angle) * step, y + math.sin(angle) * step * .8, mix(GOLD if one.tier == 2 else tone, WHITE, .4), .3 * (1 - step / 22))
        draw_find(pixels, one, x, y, size=size, alpha=alpha, flash=1 - span(out, .5, 1), light=light)
        burst(pixels, x1, HEIGHT, span(t, _landing(index, opens) + FLY * .8, _landing(index, opens) + FLY + .5), count=16 + 14 * (one.tier == 2), color=mix(tone, WHITE, .6), end=tone, speed=20, gravity=14, seed=index + 3)
        for spark in range(5 if one.kind in ("dust", "gem") or one.tier == 2 else 0):
            life = (clock * .6 + spark * .2 + index * .13) % 1
            if out >= 1 and taken is None:
                pixels.dot(x + math.sin(spark * 2.6) * 12, y + 8 - 18 * life, mix(tone, WHITE, .7), math.sin(math.pi * life))
    if taken is not None:
        _taken(pixels, spoil, chosen, clock, taken, sack)

    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    if taken is None:
        if t >= opens:
            draw_title(canvas, 2, 3, f"{CHESTS[rarity].name} chest", RARITY[CHESTS[rarity].code], clock=clock, right=124)
        if t >= settled:
            for index, one in enumerate(finds):
                _choice(canvas, one, SPOTS[index], index, index == chosen, clock)
            top, left, right = WORDS
            caption(canvas, top - 1, [("Take one with you", MUTED)], left, right)
            caption(canvas, top + 1, [(" · ".join(filter(None, (spoil.title, TIERS[spoil.tier][0] if not spoil.title.startswith(TIERS[spoil.tier][0]) else ""))), mix(ink, WHITE, .35), True)], left, right)
            for row, line in enumerate(wrap(spoil.words, right - left - 3)[:6]):
                caption(canvas, top + 2 + row, [(line, INK)], left, right)
            if facts:
                caption(canvas, 34, facts, left, right)
            hint(canvas, 36, 1, WIDTH, (("← →", "look"), ("Enter", "take it"), (f"1–{count}", "take")), ink=GOLD)
        return canvas
    shown = spoil.inside if sack else spoil
    since = taken - BURST if sack else taken - .3
    if since > .1:
        draw_title(canvas, 2, 3, "Surprise!" if sack else "Yours!", ink_of(shown), clock=clock, right=124)
        caption(canvas, 9, [(("★" * shown.tier + " ") * bool(shown.tier) + shown.gained, mix(ink_of(shown), WHITE, .5), True)])
        if sack:
            caption(canvas, 10, [(shown.words, INK)])
            if taken >= REVEAL:
                hint(canvas, 36, 1, WIDTH, (("Enter", "continue"),), ink=GOLD)
    return canvas


def _taken(pixels, spoil, chosen, clock, taken, sack):
    """The find flies to the hero. A sack stops in the air first, and does not stay a sack."""
    x0, y0, ink = SPOTS[chosen], HEIGHT, ink_of(spoil)
    if sack:
        fly = ease_both(span(taken, .05, .45))
        x, y = x0 + (CHEST - x0) * fly, y0 + 8 * fly
        if taken < BURST:
            stir = span(taken, .45, BURST)
            pixels.disc(x, y, 14 + 10 * stir, ink, .3 + .5 * stir, soft=True)
            draw_find(pixels, spoil, x + math.sin(taken * 52) * 2.6 * stir, y - abs(math.sin(taken * 15)) * 3 * stir, flash=.7 * stir ** 3)
            return
        spoil, ink, since = spoil.inside, ink_of(spoil.inside), taken - BURST
        fade = 1 - span(since, 0, .5)
        pixels.disc(x, y, 18 + 26 * (1 - fade), mix(ink, WHITE, fade), .4 + .45 * fade, soft=True)
        burst(pixels, x, y, span(since, 0, .9), count=46, color=(236, 206, 160), end=(150, 100, 70), speed=34, gravity=40, seed=9)
        for ray in range(12):
            angle = clock * .6 + ray * math.tau / 12
            for step in range(13, 25):
                pixels.dot(x + math.cos(angle) * step, y + math.sin(angle) * step * .85, mix(ink, WHITE, .4), .4 * (1 - step / 27))
        draw_find(pixels, spoil, x, y + math.sin(clock * 2.2), size=.5 + .5 * overshoot(span(since, 0, .3)), flash=fade)
        return
    part = ease_both(span(taken, 0, .42))
    goal_x, goal_y = HERO + 13, FEET - 32
    x, y = x0 + (goal_x - x0) * part, y0 + (goal_y - y0) * part - 8 * math.sin(math.pi * part)
    pixels.disc(x, y, 15, ink, .4, soft=True)
    draw_find(pixels, spoil, x, y, flash=.8 * span(taken, .34, .44) * (1 - span(taken, .44, .8)))
    burst(pixels, goal_x, goal_y, span(taken, .4, 1.15), count=30, color=mix(ink, WHITE, .6), end=ink, speed=26, gravity=18, seed=2)
