"""Pictures for one piece of gear: a quick upgrade, a refinement and a salvage."""
from functools import lru_cache
import math
import random
import time
from textwrap import wrap

from Scripts.Screens.armoury import gear_sprite
from Scripts.Screens.battle_motion import burst, ring
from Scripts.Screens.canvas import (
    BLUE, EDGE, FAINT, GOLD, HEIGHT, INK, MINT, MUTED, ROSE, VIOLET, WIDTH, Pixels, bake, clamp, dim, draw_letters,
    draw_shaded, ease_both, ease_in, ease_out, flare, lettering, mix, overshoot, shorten, span,
)
from Scripts.Screens.forge_scene import (draw_frame,
    ACTION_ROW, BACK_ROW, RARITY, EMBER, HOT, LEFT, LESS, MORE, RED, STEP_ROW, TRACK, WHITE, WORDS, _hammer, draw_forge, sparks,
)
from Scripts.Screens.victory_scene import _amount

SCENE = 67, 30
# The two choices, and the two rewards, each stand in the middle of their half.
HALVES = (4, 36), (38, 70)
THIRDS = (4, 25), (26, 48), (49, 70)
NAME_ROW, LEVEL_ROW, SUBSTAT_ROW, STAT_ROW, COST_ROW, NOTE_ROW = 24, 25, 27, 28, 29, 30
MIDDLE, GROUND, HOVER = 33, 27, 9
# Seconds. An upgrade is over almost at once, because it is done so often.
STRIKE, HIT = .95, .1
REFINE, FORMED, LOCKED = 2.5, 1.05, 1.45
SALVAGE, BREAK = 2.3, .5
# One socket per refinement: both sides first, then below, and the crown last.
SOCKETS = ((-15, -2), (15, -2), (-9, 8), (9, 8), (0, -10))
# New substats arrive one after another. The crystals hang below the fragment.
GROWN, SET, NEXT, SHOWN, BLEND = .55, .75, 1.2, 2.0, .25
SUBSTAT_SOCKETS = ((-15, 5), (15, 5), (0, 10))
CRYSTAL = ("..w..", ".wLl.", "wLLld", "wLLld", ".Lld.", ".Lld.", "..d..")
FROST = (176, 206, 255)
AWAKE = (255, 92, 70)  # an awakening, and everything it left behind


def _gear(pixels, category, tint, y, item=None, **look):
    sprite, width, height = gear_sprite(item, category, tint)
    pixels.sprite(sprite, MIDDLE - width / 2, y - height / 2, **look)


def strength(gained):
    """How much an upgrade is celebrated: 0 for one level, rising quickly at first, 1 from twenty."""
    return clamp((gained - 1) / 19) ** .6


def strike_length(gained):
    return STRIKE + .55 * strength(gained)


def strike_cues(gained, pitch):
    """Sounds for one upgrade. More levels ring fuller and end in a short run of chimes."""
    size = 1 if gained < 5 else 2 if gained < 12 else 3
    blow = "forge_tap" if size == 1 else f"forge_strike_{size - 1}"
    chimes = (1, 5 / 4, 3 / 2, 2)[:0 if gained < 2 else size + 1]
    return [(HIT, blow, pitch)] + [(HIT + .14 + .085 * index, "forge_chime", note) for index, note in enumerate(chimes)]


def upgrade_scene(category, tint, clock, heat, t=None, gained=0, item=None):
    """The gear floats over the anvil. t is the time since the last upgrade.

    It takes one blow. More levels bring longer rays and more sparks, up to a limit.
    """
    scene = Pixels(*SCENE)
    lift = HOVER + math.sin(clock * 1.8) * 1.2
    playing = t is not None and t < strike_length(gained)
    power = strength(gained)
    after = t - HIT if playing else 9
    flash = flare(1 - span(after, 0, .32 + .2 * power)) if after >= 0 else 0
    draw_forge(scene, MIDDLE, GROUND, clock, heat + .35 * flash + (.4 * power * (1 - span(after, .1, 1.2)) if playing else 0))
    if not playing:
        scene.disc(MIDDLE, lift, 12, HOT, .28, soft=True)
        _gear(scene, category, tint, lift, item, flash=.18 * heat, flash_color=HOT)
        return scene
    # The gear drops onto the anvil, takes the blow and springs back up.
    rest = GROUND - 14
    y = lift + (rest - lift) * ease_out(span(t, 0, HIT)) if after < 0 else rest + (lift - rest) * overshoot(span(after, .1, .5))
    if after >= 0:
        glow = 1 - span(after, .05, .8 + .5 * power)
        rays, reach = 12 + 2 * round(3 * power), 16 + 15 * power
        if power > .55:
            # The strongest upgrades also send a beam up from the anvil.
            for column in range(-5, 6):
                for row in range(GROUND - 9):
                    scene.dot(MIDDLE + column, row, HOT, flare(glow ** 2, .3) * (power - .35) * (1 - abs(column) / 6))
        for index in range(rays):
            angle = index * math.tau / rays + after * .9
            for step in range(8, 8 + round(reach * ease_out(span(after, .05, .4)))):
                scene.dot(MIDDLE + math.cos(angle) * step, y + math.sin(angle) * step * .8, HOT, glow * .5 * (1 - (step - 8) / (reach + 1)))
        scene.disc(MIDDLE, y, 15 + 5 * power, HOT, .3 + .5 * flash, soft=True)
        ring(scene, MIDDLE, GROUND - 8, 5 + 27 * ease_out(span(after, 0, .45)), HOT, (1 - span(after, 0, .45)) * .7, .2)
        if power > .3:
            wave = span(after, .12, .7)
            ring(scene, MIDDLE, y, 8 + 26 * ease_out(wave), mix(HOT, tint, .6), (1 - wave) * .8 if wave else 0, .8)
        if gained > 1:
            burst(scene, MIDDLE, y, span(after, .02, .75 + .45 * power), count=round(12 + 44 * power), color=WHITE, end=tint,
                  speed=20 + 14 * power, gravity=16, seed=gained)
    _gear(scene, category, tint, y, item, flash=max(.12, .95 * flash), flash_color=HOT)
    if after < .3:
        swing = 150 + 23 * ease_in(span(t, 0, HIT)) if after < 0 else 173 - 80 * ease_out(span(after, .06, .3))
        _hammer(scene, MIDDLE + 23, GROUND - 19, swing)
    if after >= 0:
        sparks(scene, MIDDLE, GROUND - 11, span(after, 0, .7 + .3 * power), round(38 + 34 * power), 38 + 16 * power, gained * 17 + 5)
        rise = span(after, .04, .35)
        text = f"+{gained}"
        shown = min(1, rise * 3) * (1 - span(after, .6 + .5 * power, .85 + .55 * power))
        if power:
            scene.disc(52, 8, 11, HOT, .4 * power * shown * (1 - .6 * span(after, .1, .8)), soft=True)
        draw_letters(scene, 52 - lettering(text)[1] / 2, 4 + 5 * (1 - overshoot(rise)), text, (HOT, WHITE), alpha=shown, shadow=(20, 14, 16))
    return scene


@lru_cache(maxsize=2)
def _shrine(width, height):
    """A quiet chamber lit by crystals, used only for refining."""
    pixels = Pixels(width, height)
    rng = random.Random(11)
    for y in range(height):
        for x in range(width):
            light = clamp(1 - math.hypot((x - MIDDLE) / 1.5, y - 10) / 26) ** 1.4
            if y >= GROUND:
                color = mix((22, 18, 36), (92, 66, 122), light + .1)
            else:
                color = mix((15, 14, 27), (66, 48, 104), light)
                if y % 6 == 5 or (x + (6 if y // 6 % 2 else 0)) % 13 == 0:
                    color = dim(color, .78)
            pixels.rows[y][x] = color
    for x, tall in ((4, 9), (8, 14), (12, 7), (54, 8), (58, 15), (62, 10)):
        lean = rng.choice((-1, 1))
        for step in range(tall):
            half = 2 if step < tall - 3 else (tall - 1 - step) / 1.5
            middle = x + lean * step * .16
            for dx in range(round(-half), round(half) + 1):
                tone = (156, 130, 226) if dx < 0 else (104, 82, 174)
                pixels.dot(middle + dx, GROUND - step, mix(tone, (206, 190, 255), .5 * step / tall), .85)
        pixels.disc(x, GROUND - tall / 2, tall * .8, (140, 110, 220), .16, soft=True)
    return pixels


def _crystal(pixels, x, y, *, alpha=1.0, flash=0.0, ghost=False, tint=VIOLET):
    if ghost:
        for dx, dy, _ in _gem():
            edge = CRYSTAL[dy][dx] in "wd"
            pixels.dot(x - 2 + dx, y - 3 + dy, (150, 132, 196), .5 if edge else .12)
        return
    pixels.disc(x, y, 6, tint, .4 * alpha, soft=True)
    pixels.sprite(_gem(tint), x - 2, y - 3, alpha=alpha, flash=flash)


@lru_cache(maxsize=16)
def _gem(tint=VIOLET):
    if tint != VIOLET:
        return bake(CRYSTAL, (("w", mix(tint, WHITE, .8)), ("L", mix(tint, WHITE, .3)), ("l", tint), ("d", dim(tint, .64))))
    return bake(CRYSTAL, (("w", (250, 240, 255)), ("L", (222, 180, 250)), ("l", (184, 132, 232)), ("d", (128, 84, 186))))


def _circle(scene, clock, charge, tint=VIOLET, alpha=1.0):
    """The rune circle turns below the gear and brightens while dust gathers."""
    for index in range(56):
        angle = index * math.tau / 56 + clock * (.25 + .2 * charge)
        for reach, dash in ((22, index % 4 != 0), (16, index % 7 < 4)):
            if dash:
                scene.dot(MIDDLE + math.cos(angle) * reach, GROUND - 1 + math.sin(angle) * reach * .13, tint, (.4 + .5 * charge) * alpha)


def _motes(scene, clock):
    """A few motes always drift upward through the chamber."""
    for index in range(9):
        life = (clock * (.11 + index % 3 * .03) + index * .137) % 1
        scene.dot(8 + index * 6.4 + math.sin(clock + index) * 2, GROUND - life * 26, FROST, math.sin(math.pi * life) * .6)


def _gather(scene, x, y, t, count, seed, start, end):
    """Dust spirals into one point during the first FORMED seconds."""
    rng = random.Random(seed)
    for _ in range(count):
        late, turn, reach = rng.uniform(0, .5), rng.uniform(0, math.tau), rng.uniform(24, 40)
        u = span(t, late, late + .62)
        if not 0 < u < 1:
            continue
        for tail in range(4):
            part = max(0, u - tail * .025)
            pull = 1 - ease_both(part)
            angle = turn + 4.2 * part ** 1.4
            scene.dot(x + math.cos(angle) * reach * pull, y + math.sin(angle) * reach * pull * .55,
                      mix(start, end, part), min(1, u * 5) * (1 - tail * .24))


def reveal_length(new):
    return NEXT * (new - 1) + SHOWN


def revealed(new, r):
    """How many of the new substats have locked in."""
    return sum(r >= NEXT * index + SET for index in range(new))


def substat_scene(category, tint, substats, new, clock, r, item=None):
    """New substats grow as crystals in their own color and lock onto the fragment.

    substats holds (color, value, name). The last few of them, counted by new, are new.
    """
    scene = Pixels(*SCENE, source=_shrine(*SCENE))
    step = min(new - 1, int(r / NEXT))
    t, index = r - step * NEXT, len(substats) - new + step
    color, value, _ = substats[index]
    after = t - SET
    charge = ease_both(span(t, 0, GROWN)) * (1 - span(after, .1, .8))
    flash = flare(1 - span(after, 0, .5)) if after >= 0 else 0
    # The circle makes room for the value.
    _circle(scene, clock, charge, mix(VIOLET, color, charge), span(t, 0, .15) * (1 - span(after, -.12, .05)))
    _motes(scene, clock)
    lift = HOVER - 1 + math.sin(clock * 1.5) * .7
    spot = lambda number: (MIDDLE + SUBSTAT_SOCKETS[number][0], lift + SUBSTAT_SOCKETS[number][1])
    scene.disc(MIDDLE, lift, 13, color, .26 + .5 * max(charge, flash), soft=True)
    for number in range(len(SUBSTAT_SOCKETS)):
        if number < index:
            _crystal(scene, *spot(number), tint=substats[number][0])
        elif number != index or after < 0:
            _crystal(scene, *spot(number), ghost=True)
    _gear(scene, category, tint, lift, item, flash=max(.3 * charge, .85 * flash), flash_color=mix(color, WHITE, .6))
    x, y = spot(index)
    far_x, far_y = MIDDLE + (24 if x >= MIDDLE else -24), lift - 1
    _gather(scene, far_x, far_y, t * FORMED / GROWN, 52, index + 3, color, WHITE)
    if t > GROWN - .3:
        grown, pull = span(t, GROWN - .3, GROWN), ease_in(span(t, GROWN, SET))
        at_x, at_y = far_x + (x - far_x) * pull, far_y + (y - far_y) * pull
        scene.disc(at_x, at_y, 9 * grown, color, .7 * (1 - pull), soft=True)
        _crystal(scene, at_x, at_y, alpha=grown, flash=max(1 - span(t, GROWN - .1, GROWN + .15), flash), tint=color)
    if after >= 0:
        fade = 1 - span(after, 0, .7)
        for ray in range(16):
            angle = ray * math.tau / 16 + after * .5
            for reach in range(7, 7 + round(25 * ease_out(span(after, 0, .35)))):
                scene.dot(MIDDLE + math.cos(angle) * reach, lift + math.sin(angle) * reach * .75, mix(color, WHITE, .5), fade * .6 * (1 - reach / 34))
        ring(scene, MIDDLE, lift, 6 + 32 * ease_out(span(after, 0, .55)), color, fade * .8, .7)
        burst(scene, x, y, span(after, 0, .85), count=30, color=WHITE, end=color, speed=24, gravity=9, seed=index + 9)
        left, _ = _reveal_line(substats[index])
        rise = span(after, 0, .25)
        for row in range(18, SCENE[1]):
            # A soft shadow keeps the words clear of the crystals behind them.
            for column in range(SCENE[0]):
                near = 1 - math.hypot((column - MIDDLE) / 31, (row - 25.5) / 8)
                if near > 0:
                    scene.dot(column, row, (20, 15, 32), min(.85, near * 2.4) * min(1, rise * 2))
        draw_letters(scene, left, 22 + 3 * (1 - overshoot(rise)), value, (mix(color, WHITE, .45), color), alpha=min(1, rise * 2), shadow=(20, 14, 34))
    return scene


def _reveal_line(substat):
    """Where the large value starts and, in pixels, where its name follows."""
    _, value, name = substat
    width = lettering(value)[1]
    left = round((SCENE[0] - width - 2 - len(name)) / 2)
    return left, left + width + 2


def substat_name(canvas, substats, new, r):
    """The name beside the large value. Both stay until the next crystal starts to grow."""
    step = min(new - 1, int(r / NEXT))
    t, substat = r - step * NEXT, substats[len(substats) - new + step]
    shown = span(t, SET, SET + .2) * (1 - span(r, reveal_length(new) - BLEND, reveal_length(new)))
    if shown > 0:
        row, col = 20, LEFT[0] + 1 + _reveal_line(substat)[1]
        under = canvas.rows[row - 1][col - 1][2] or (20, 18, 34)
        canvas.put(row, col, substat[2], mix(under, mix(substat[0], WHITE, .25), shown), True)


def refine_scene(category, tint, stage, clock, t=None, item=None, red=False):
    """Magic dust gathers into a crystal that locks onto the weapon.

    stage counts the crystals already earned, including the one being formed.
    """
    scene = Pixels(*SCENE, source=_shrine(*SCENE))
    moving = t is not None and t < REFINE
    after = t - LOCKED if moving else 9
    charge = ease_both(span(t, 0, FORMED)) * (1 - span(after, .1, .9)) if moving else 0
    _circle(scene, clock, charge)
    lift = HOVER + 4 + math.sin(clock * 1.5) * .9 - charge
    settled = stage - moving
    for index, (dx, dy) in enumerate(SOCKETS):
        x, y = MIDDLE + dx, lift + dy + math.sin(clock * 1.9 + index * 2) * .7
        if index < settled:
            for step in range(3, 9):
                scene.dot(x - dx * step / 14, y - dy * step / 14, VIOLET, .28 + .1 * math.sin(clock * 5 + step))
            _crystal(scene, x, y)
        elif not (moving and index == settled):
            _crystal(scene, x, y, ghost=True)
    flash = flare(1 - span(after, 0, .55)) if after >= 0 else 0
    scene.disc(MIDDLE, lift, 13, VIOLET, .26 + .5 * max(charge, flash), soft=True)
    _gear(scene, category, tint, lift, item, flash=max(.35 * charge, .9 * flash), flash_color=(240, 226, 255))
    _motes(scene, clock)
    if not moving:
        if red:
            # Something in there wants to get out.
            beat = max(0, math.sin(clock * 2.1)) ** 3
            scene.disc(MIDDLE, lift, 15 + 3 * beat, AWAKE, .2 + .24 * beat, soft=True)
            for index in range(12):
                life = (clock * (.24 + index % 3 * .05) + index * .19) % 1
                scene.dot(MIDDLE + math.sin(index * 2.1 + life * 3) * (5 + 13 * life), lift + 7 - life * 24, mix((255, 210, 160), AWAKE, life), math.sin(math.pi * life))
        return scene

    dx, dy = SOCKETS[settled]
    far_x, far_y = MIDDLE + dx * 1.6 + (0 if dx else 9), max(5, min(GROUND - 6, lift + dy * 1.2 - 2))
    _gather(scene, far_x, far_y, t, 74, stage, BLUE, WHITE)
    if t > FORMED - .4:
        grown = span(t, FORMED - .4, FORMED)
        pull = ease_in(span(t, LOCKED - .2, LOCKED))
        # The new crystal hangs for a moment, draws back a little, then snaps into its socket.
        back = math.sin(math.pi * span(t, FORMED, LOCKED - .05)) * .16
        x = far_x + (MIDDLE + dx - far_x) * (pull - back)
        y = far_y + (lift + dy - far_y) * (pull - back)
        scene.disc(x, y, 9 * grown, (236, 214, 255), .7 * (1 - pull), soft=True)
        _crystal(scene, x, y, alpha=grown, flash=max(1 - span(t, FORMED - .1, FORMED + .3), flash))
    if after >= 0:
        fade = 1 - span(after, 0, .75)
        for index in range(16):
            angle = index * math.tau / 16 + after * .5
            for step in range(7, 7 + round(27 * ease_out(span(after, 0, .4)))):
                scene.dot(MIDDLE + math.cos(angle) * step, lift + math.sin(angle) * step * .75, (238, 220, 255), fade * .6 * (1 - step / 36))
        ring(scene, MIDDLE, lift, 6 + 34 * ease_out(span(after, 0, .6)), VIOLET, fade * .8, .7)
        burst(scene, MIDDLE + dx, lift + dy, span(after, 0, .9), count=34, color=WHITE, end=VIOLET, speed=26, gravity=9, seed=stage * 3)
        rise = span(after, .05, .4)
        text = f"R{stage}"
        side = 58 if dx <= 0 else 9
        draw_letters(scene, side - lettering(text)[1] / 2, 9 - 5 * overshoot(rise), text, (WHITE, VIOLET),
                     alpha=min(1, rise * 3) * (1 - span(after, .75, 1.0)), shadow=(24, 16, 40))
    return scene


@lru_cache(maxsize=32)
def _cracks(sprite, width, height):
    """Points that split a piece of gear, ordered from its middle outward."""
    solid = {(x, y) for x, y, _ in sprite}
    rng = random.Random(len(sprite))
    points = []
    for index in range(6):
        x, y, angle = width / 2, height / 2, index * math.tau / 6 + rng.uniform(-.4, .4)
        for step in range(11):
            spot = round(x), round(y)
            if spot in solid:
                points.append((step + rng.random(), *spot))
            angle += rng.uniform(-.7, .7)
            x, y = x + math.cos(angle), y + math.sin(angle)
    return tuple((x, y) for _, x, y in sorted(points))


def bundle(items, category, tint):
    """Give each piece a socket, shrinking the spacing for a full page."""
    stride = min(12, 63 // len(items))
    points = []
    for i, item in enumerate(items):
        sprite, w, h = gear_sprite(item, category, BLUE if category == "Fragments" else RARITY.get(item.rarity, tint))
        scale = min(1, (stride - 2) / w, 14 / h)
        for x, y, color in sprite:
            points.append((stride * i + stride // 2 + round((x - w / 2) * scale), 7 + round((y - h / 2) * scale), color))
    return tuple(points), stride * len(items), 14


def salvage_scene(category, tint, clock, held, t=None, item=None, batch=None):
    """held runs from 0 to 1 while the player confirms. t starts the break."""
    scene = Pixels(*SCENE)
    broken = t is not None
    after = 9 if not broken else t
    draw_forge(scene, MIDDLE, GROUND, clock, .16 + .5 * held if not broken else .66 + .4 * (1 - span(t, 0, .5)))
    if broken:
        flash = flare(1 - span(after, 0, .4), .25)
        scene.disc(MIDDLE, HOVER + 2, 17, HOT, flash, soft=True)
        ring(scene, MIDDLE, HOVER + 2, 4 + 30 * ease_out(span(after, 0, .5)), HOT, flash * .8, .8)
        return scene
    lift = HOVER + 2 + math.sin(clock * 1.8) * 1.2 * (1 - held)
    shiver = held ** 1.5 * 1.3
    sprite, width, height = bundle(batch, category, tint) if batch else gear_sprite(item, category, tint)
    left = MIDDLE - width / 2 + math.sin(clock * 71) * shiver
    top = lift - height / 2 + math.cos(clock * 57) * shiver * .5
    scene.disc(MIDDLE, lift, 12 + 3 * held, mix(ROSE, EMBER, held), .2 + .45 * held, soft=True)
    scene.sprite(sprite, left, top, flash=.3 * held, flash_color=EMBER)
    cracks = _cracks(sprite, width, height)
    for x, y in cracks[:round(len(cracks) * held)]:
        scene.dot(round(left) + x, round(top) + y, mix(HOT, WHITE, held))
    if held > .1:
        rng = random.Random(int(clock * 14))
        for _ in range(round(held * 7)):
            scene.dot(MIDDLE + rng.uniform(-9, 9), lift + rng.uniform(-5, 9), HOT, rng.uniform(.4, 1))
    return scene


def treasure(category, tint, t, gold, item=None, batch=None):
    """Full-screen shards. They burst apart, then fly into the counters as coins and dust."""
    pixels = Pixels(WIDTH, HEIGHT * 2)
    sprite, width, height = bundle(batch, category, tint) if batch else gear_sprite(item, category, tint)
    ox, oy = LEFT[0], 14
    rng = random.Random(len(sprite))
    columns = reward_columns(gold)
    for x, y, color in sprite:
        angle = math.atan2(y - height / 2, x - width / 2) + rng.uniform(-.5, .5)
        pace, leave = rng.uniform(9, 24), rng.uniform(BREAK - .12, BREAK + .5)
        paid = gold and rng.random() < .62
        start_x, start_y = ox + MIDDLE - width / 2 + x, oy + HOVER + 2 - height / 2 + y
        aim = columns[0 if paid or not gold else 1] + rng.uniform(-7, 7)
        ends = leave + .5

        def place(at):
            out = ease_out(span(at, 0, .55))
            px, py = start_x + math.cos(angle) * pace * out, start_y + math.sin(angle) * pace * .62 * out + 7 * span(at, 0, .6) ** 2
            fly = ease_in(span(at, leave, ends))
            return px + (aim - px) * fly, py + (55 - py) * fly
        if t >= ends:
            continue

        def dot(px, py, *look):
            # The title above and the list beside the panel stay untouched.
            if LEFT[0] <= px < LEFT[1] - 1 and 14 <= py < 60:
                pixels.dot(px, py, *look)
        turned = span(t, .2, .55)
        goal = GOLD if paid else BLUE
        px, py = place(t)
        if t > leave:
            for tail in range(1, 5):
                bx, by = place(t - tail * .016)
                dot(bx, by, goal, .6 - tail * .12)
        glint = .5 + .5 * math.sin(t * 22 + x * 3 + y)
        dot(px, py, mix(color, mix(goal, WHITE, .5 * glint), turned))
        if paid and turned > .5:
            dot(px + 1, py, dim(goal, .82))
    return pixels


def reward_columns(gold):
    """Middle columns of the reward counters, in full-screen pixels."""
    return (19, 53) if gold else (36,)


# ------------------------------------------------------------------- words

def _choices(canvas, main, other, ready, hovered, clock, ink, most=None):
    glow = .5 + .5 * math.sin(clock * 3.2)
    tone = ink if ready else MUTED
    places = HALVES if most is None else (THIRDS[0], THIRDS[2])
    canvas.center_spans(ACTION_ROW, *places[0], [(f"[{main[0]}] ", tone, True), (main[1], WHITE if hovered == "confirm" else mix(tone, WHITE, glow * .6 if ready else 0), True)])
    if most is not None:
        text, live = most
        canvas.center_spans(ACTION_ROW, *THIRDS[1], [("[M] ", MINT if live else FAINT, True), (text, (WHITE if hovered == "most" else INK) if live else FAINT)])
    canvas.center_spans(ACTION_ROW, *places[1], [("[U] ", MINT, True), (other, WHITE if hovered == "batch" else INK)])


def _name(canvas, item, tint):
    left, right = LEFT
    canvas.center_spans(24, left + 2, right - 2, [(item.icon + " ", INK), (shorten(item.name, 52), mix(INK, tint, .55), True)])


def _price(canvas, cost, wallet, coin, currency, ink, number):
    """What it costs and what remains."""
    left, right = LEFT
    short = cost > wallet
    canvas.center_spans(COST_ROW, left + 2, right - 2, [
        ("Cost ", MUTED), (f"{coin} {number(cost)} {currency}", ROSE if short else ink, True), ("  ·  ", EDGE),
        (f"{number(cost - wallet)} short" if short else f"{number(wallet - cost)} left", ROSE if short else INK, short)])


def _stats(canvas, stats, ink, done=False):
    """Every value this changes, on one line."""
    parts = []
    for name, before, after in stats:
        parts += ([("   ·   ", EDGE)] if parts else []) + [(name + " ", MUTED)] + ([] if done else [(before, INK), (" → ", EDGE)]) + [(after, ink, True)]
    canvas.center_spans(STAT_ROW, LEFT[0] + 2, LEFT[1] - 2, parts)


def _note(canvas, facts, row=NOTE_ROW):
    if facts["message"]:
        canvas.center(row, LEFT[0] + 2, LEFT[1] - 2, facts["message"], facts["tone"], True)


def _footer(canvas, back, text, hovered):
    canvas.center_spans(BACK_ROW, LEFT[0] + 2, LEFT[1] - 2, [(f"[{back}] ", ROSE, True), (text, WHITE if hovered == "back" else ROSE, True)])


def _substat_line(canvas, facts, hidden):
    """Every substat in its own color, and the level that brings the next one."""
    parts, known = [], facts["owned_substats"]
    for index in range(len(SUBSTAT_SOCKETS)):
        parts += [("   ", EDGE)] if parts else []
        if index < len(known) - hidden:
            color, value, name = known[index]
            parts += [("◆ ", color, True), (value, mix(color, WHITE, .3), True), (" " + name, color)]
        elif index < len(known) + facts["substats"]:
            parts.append(("◇ New substat", MINT, True))
        else:
            parts.append((f"◇ Level {(index + 1) * 5}", MUTED))
    canvas.center_spans(SUBSTAT_ROW, LEFT[0] + 2, LEFT[1] - 2, parts)


def upgrade_words(canvas, item, facts, clock, hovered, hidden=0):
    """hidden counts new substats that the picture has not revealed yet."""
    left, right = LEFT
    levels, room, number = facts["levels"], facts["room"], facts["number"]
    fragments = facts["category"] == "Fragments"
    currency, coin, ink = ("magic dust", "✦", BLUE) if fragments else ("gold", "◈", GOLD)
    size = TRACK[1] - TRACK[0] + 1
    _name(canvas, item, facts["tint"])
    if fragments:
        _substat_line(canvas, facts, hidden)
    if room <= 0:
        canvas.center_spans(LEVEL_ROW, left + 2, right - 2, [("Level ", MUTED), (str(item.level), INK, True), (f" of {facts['maximum']}", MUTED)])
        full = round(size * item.level / max(1, facts["maximum"]))
        for index in range(size):
            canvas.put(STEP_ROW, TRACK[0] + index, "━", mix(dim(ink, .5), ink, index / size) if index < full else FAINT)
        _stats(canvas, [(facts["stat"], "", facts["before"])], MINT, True)
        _note(canvas, facts, COST_ROW)
    else:
        canvas.center_spans(LEVEL_ROW, left + 2, right - 2, [
            ("Level ", MUTED), (str(item.level), INK, True), (" → ", EDGE),
            (facts["typed"] + "▏", WHITE, True) if facts["typed"] else (str(item.level + levels), MINT, True), (f" of {facts['maximum']}", MUTED)])
        for (start, _), sign, name, live in ((LESS, "−", "less", levels > 1), (MORE, "+", "more", levels < room)):
            canvas.put(STEP_ROW, start, f"[ {sign} ]", (WHITE if hovered == name else ink) if live else FAINT, live)
        knob = clamp((levels - 1) / max(1, room - 1)) * (size - 1)
        for index in range(size):
            canvas.put(STEP_ROW, TRACK[0] + index, "━", mix(dim(ink, .5), ink, index / size) if index <= knob else FAINT)
        canvas.put(STEP_ROW, TRACK[0] + round(knob), "●", WHITE, True)
        _stats(canvas, [(facts["stat"], facts["before"], facts["after"])], MINT)
        _price(canvas, facts["cost"], facts["wallet"], coin, currency, ink, number)
        if facts["typed"]:
            canvas.center(NOTE_ROW, left + 2, right - 2, f"{facts['confirm']} selects level {facts['typed']}", INK)
        elif facts["message"]:
            _note(canvas, facts)
        else:
            canvas.center(NOTE_ROW, left + 2, right - 2, "Drag the slider or type a level", MUTED)
    best = facts["best"]
    _choices(canvas, (facts["confirm"], "Upgrade"), f"All {WORDS[facts['category']][0]}", room > 0 and facts["cost"] <= facts["wallet"],
             hovered, clock, ink, (f"Max level {item.level + best}" if best else "Max level", best > 0))
    _footer(canvas, facts["back"], "← Back to your " + WORDS[facts["category"]][0], hovered)


def _awaken_words(canvas, item, facts, clock, hovered):
    """A finished weapon: what waking it up costs and gives, or what it gained."""
    left, right = LEFT[0] + 2, LEFT[1] - 2
    red, awaken = mix(AWAKE, WHITE, .25), facts.get("awaken")
    _name(canvas, item, facts["tint"])
    if awaken is None:
        effect = facts["awake"]
        canvas.center_spans(LEVEL_ROW, left, right, [("Fully refined and awake", red, True)])
        canvas.center_spans(STEP_ROW + 1, left, right, [(f"{effect.icon} {effect.name}", red, True)])
        for row, line in enumerate(wrap(effect.text, right - left - 4), STAT_ROW):
            canvas.center_spans(row, left, right, [(line, INK)])
        _choices(canvas, ("✓", "Awakened"), f"Upgrade all {WORDS[facts['category']][0]}", False, hovered, clock, red)
    else:
        canvas.center_spans(LEVEL_ROW, left, right, [("Fully refined. ", VIOLET), ("Ready to awaken", red, True)])
        canvas.center_spans(STEP_ROW, left, right, [("One new effect of your choice, and it becomes ", MUTED), (awaken["rarity"], red, True)])
        _stats(canvas, facts["gains"], red)
        parts = [("Paid. Three cards are waiting for you.", red, True)] if awaken["waiting"] else [("Cost ", MUTED)]
        for index, (words, enough) in enumerate(() if awaken["waiting"] else awaken["price"]):
            parts += [("  ·  ", EDGE)] * bool(index) + [(words, INK if enough else ROSE, True)]
        canvas.center_spans(COST_ROW, left, right, parts)
        _note(canvas, facts)
        _choices(canvas, (facts["confirm"], "Choose its effect" if awaken["waiting"] else "Awaken"), f"Upgrade all {WORDS[facts['category']][0]}",
                 awaken["waiting"] or all(enough for _, enough in awaken["price"]), hovered, clock, red)
    _footer(canvas, facts["back"], "← Back to your " + WORDS[facts["category"]][0], hovered)


def refine_words(canvas, item, facts, clock, hovered):
    """The same lines as an upgrade. Crystals on the track take the place of levels."""
    left, right = LEFT
    stage, top = facts["stage"], facts["maximum"]
    done = stage >= top
    if done and ("awaken" in facts or "awake" in facts):
        return _awaken_words(canvas, item, facts, clock, hovered)
    _name(canvas, item, facts["tint"])
    canvas.center_spans(LEVEL_ROW, left + 2, right - 2, [("Fully refined", VIOLET, True)] if done else [
        ("Refinement ", MUTED), (str(stage), INK, True), (" → ", EDGE), (str(stage + 1), VIOLET, True), (f" of {top}", MUTED)])
    size = TRACK[1] - TRACK[0] + 1
    spots = [TRACK[0] + round(index * (size - 1) / max(1, top - 1)) for index in range(top)]
    reached = spots[stage - 1] if stage else 0
    for col in range(TRACK[0], TRACK[1] + 1):
        canvas.put(STEP_ROW, col, "━", mix(dim(VIOLET, .5), VIOLET, (col - TRACK[0]) / size) if col <= reached else FAINT)
    for index, col in enumerate(spots):
        pulse = .4 + .4 * math.sin(clock * 3.2)
        canvas.put(STEP_ROW, col, "◆" if index < stage else "◇", mix(VIOLET, WHITE, .35) if index < stage else mix(VIOLET, WHITE, pulse) if index == stage else MUTED, True)
    _stats(canvas, facts["gains"], VIOLET, done)
    if not done:
        _price(canvas, facts["cost"], facts["wallet"], "✦", "magic dust", BLUE, facts["number"])
        _note(canvas, facts)
    _choices(canvas, (facts["confirm"], "Refine"), f"Upgrade all {WORDS[facts['category']][0]}", not done and facts["cost"] <= facts["wallet"],
             hovered, clock, VIOLET)
    _footer(canvas, facts["back"], "← Back to your " + WORDS[facts["category"]][0], hovered)


def salvage_words(canvas, item, facts, clock, hovered, held, t=None):
    """The rewards as large numbers. They count up while the shards arrive."""
    left, right = LEFT
    gold, dust, number = facts["gold"], facts["dust"], facts["number"]
    counted = 1.0 if t is None else ease_both(span(t, BREAK + .3, BREAK + 1.0))
    if t is not None:
        canvas.center(24, left + 2, right - 2, "Salvaged!", mix(GOLD, WHITE, 1 - span(t, 0, .6)), True)
    elif "batch" in facts:
        from Scripts.Screens.forge_scene import count_label
        canvas.center(24, left, right, count_label(len(facts["batch"]), facts["category"]) + " to salvage", HOT, True)
    else:
        canvas.center_spans(24, left + 2, right - 2, [("Salvage ", ROSE, True), (shorten(item.name, 48), mix(INK, facts["tint"], .55), True), ("?", ROSE, True)])
    rewards = ([("◈ Gold", gold, GOLD)] if gold else []) + [("✦ Magic dust", dust, BLUE)]
    lamp = 0 if t is None else math.sin(math.pi * counted) * .5
    for middle, (label, amount, ink) in zip(reward_columns(gold), rewards):
        cell = middle + 1
        canvas.center(25, cell - 14, cell + 14, label, mix(ink, WHITE, lamp), True)
        text = _amount(round(amount * counted), amount, 30, number)
        pixels = Pixels(34, 10)
        width = lettering(text)[1]
        if width <= 32:
            # The label and the number share one middle column.
            draw_shaded(pixels, 17 - width // 2, 0, text, mix(ink, WHITE, lamp), alpha=1 if t is not None else .8)
            canvas.pixels(26, cell - 17, pixels)
        else:
            canvas.center(27, cell - 14, cell + 14, text, ink, True)
    if t is not None:
        shown = ease_out(span(t, BREAK + .9, BREAK + 1.2))
        owned = [("You now have ", MUTED)] + ([(f"◈ {number(facts['owned'][0])}", GOLD, True), (" gold  ·  ", MUTED)] if gold else []) + [
            (f"✦ {number(facts['owned'][1])}", BLUE, True), (" magic dust", MUTED)]
        under = canvas.rows[32][36][2] or (18, 19, 24)
        if shown > 0:
            canvas.center_spans(33, left + 2, right - 2, [(part[0], mix(under, part[1], shown), *part[2:]) for part in owned])
        return
    if "batch" not in facts:
        canvas.center(30, left + 2, right - 2, "Backspace again for mass salvage", MUTED)
    # The confirmation row fills like molten metal while the key is held.
    fill = held * (right - left - 1)
    for index in range(right - left - 1):
        if index < fill:
            canvas.put(ACTION_ROW, left + 1 + index, " ", back=mix((120, 40, 38), (232, 128, 72), index / (right - left)))
    glow = .5 + .5 * math.sin(clock * 3.2)
    canvas.center_spans(ACTION_ROW, left + 2, right - 2, [
        (facts["gesture"] + " ", INK), (facts["confirm"], WHITE if held else mix(ROSE, WHITE, glow * .6), True),
        (" to salvage", WHITE if hovered == "confirm" else INK, hovered == "confirm")])
    if "batch" not in facts:
        _footer(canvas, facts["back"], f"← Keep this {facts['label']}", hovered)


def target(event, action):
    """What the pointer is on: a control name, a position on the level track, or None."""
    x, y = event.get("x", -1) + 1, event.get("y", -1) + 1
    if not LEFT[0] < x < LEFT[1]:
        return None
    if y == BACK_ROW:
        return "back"
    if y == ACTION_ROW:
        if action == "upgrade" and THIRDS[0][1] < x:
            return "most" if x <= THIRDS[1][1] else "batch"
        return "confirm" if action != "refine" or x <= HALVES[0][1] else "batch"
    if action == "upgrade" and y == STEP_ROW:
        if LESS[0] <= x <= LESS[1]:
            return "less"
        if MORE[0] <= x <= MORE[1]:
            return "more"
        if TRACK[0] <= x <= TRACK[1]:
            return "track", (x - TRACK[0]) / (TRACK[1] - TRACK[0])
    return "panel"


def mass_salvage_canvas(picker, clock, broken=None):
    """The cabinet and the hearth are one picture, even while the key repeats."""
    from Scripts.Screens.canvas import Canvas, draw_title, hint
    from Scripts.Screens.forge_scene import CARD_ROW, PAGE, RIGHT, tint_of

    facts, category = picker.facts, picker.category
    marked, selected = picker.marked, picker.selected
    batch, held = facts["batch"], picker.shown_held
    canvas = Canvas()
    canvas.pixels(1, 1, picker.room)
    draw_title(canvas, 2, 3, "Mass salvage", mix(ROSE, EMBER, .35 + held * .65), clock=clock, right=124)
    page = picker.order.index(selected) // PAGE
    first = page * PAGE
    left, right = RIGHT
    canvas.spans(7, left, [(WORDS[category][0].capitalize(), INK, True),
                           (f"  →  Page {page + 1}/{math.ceil(len(picker.order)/PAGE)}", MUTED)])
    canvas.right(7, right, f"✓ {len(marked)} " + ("salvaged" if broken is not None else "marked"), EMBER, True)
    for slot, n in enumerate(picker.order[first:first + PAGE]):
        item = picker.items[n]
        row = CARD_ROW + slot * 3
        chosen, active = n in marked, n == selected
        tint = tint_of(item)
        edge = mix(EDGE, tint, .25)
        if chosen:
            edge = mix(ROSE, HOT, held)
            for y in range(row, row + 3):
                cells = canvas.rows[y - 1]
                for x in range(left - 1, right):
                    glyph, ink, back, bold = cells[x]
                    cells[x] = glyph, mix(ink or back, edge, .15), mix(back or ink, edge, .15), bold
        if n == picker.focus:
            edge = mix(edge, WHITE, .42)
        if active:
            edge = HOT if picker.pending else WHITE
        canvas.box(row, left, row + 2, right, edge, clear=False)
        if chosen:
            canvas.put(row, left + 3, " ✓ Salvaged " if broken is not None else " ✓ Salvage ", HOT, True)
        if active:
            canvas.put(row + 1, left + 1, "→", HOT, True)
        if n in picker.blocked:
            values = [(picker.blocked[n], MUTED)]
        else:
            gold, dust = picker.rewards[n]
            values = ([(f"◈ {facts['number'](gold)}  ", GOLD)] if gold else []) + [(f"✦ {facts['number'](dust)}", BLUE)]
        col = right - 1 - sum(len(part[0]) for part in values)
        canvas.spans(row + 1, left + 3, [(picker.icons[n] + " ", INK),
                      (shorten(item.name, max(3, col - left - 8)), mix(INK, tint, .38) if active or chosen else MUTED, active or chosen)],
                     col - left - 4)
        canvas.spans(row + 1, col, values)
    if broken is None:
        hint(canvas, 35, left, right - 14, (("↑ ↓", "choose"), ("← →", "pages")), EMBER)
        canvas.put(35, right - 13, "[F] Filters" + (" ✓" if picker.filters else ""), EMBER, True)

    item = picker.items[selected]
    tint = tint_of(batch[-1] if batch else item) if category != "Fragments" else BLUE
    facts["tint"] = tint
    picture = salvage_scene(category, tint, clock, held, broken, item, batch[-PAGE:])
    if clock and batch and broken is None:
        age = time.monotonic() - picker.changed
        if age < .48:
            shown = min(PAGE, len(batch))
            sparks(picture, MIDDLE + min(12, 63 // shown) * (shown - 1) / 2, HOVER + 3, age / .48, 18, 12, len(batch))
    draw_frame(canvas, picture, (23, 31, 33) if broken is None else (23, 31), room=picker.room)
    if broken is not None:
        canvas.pixels(1, 1, treasure(category, tint, broken, facts["gold"], item, batch))
    if batch:
        salvage_words(canvas, item, facts, clock, None, held, broken)
    else:
        canvas.center(25, *LEFT, shorten(item.name, 56), mix(INK, tint, .55), True)
        canvas.center(28, *LEFT, "Choose the gear to break down", INK, True)
        canvas.center(29, *LEFT, "Marked pieces will gather on the anvil", MUTED)
        canvas.center(32, *LEFT, picker.blocked.get(selected, "Enter, click or drag to mark gear"), HOT, True)
    if broken is None:
        if held:
            canvas.center(34, *LEFT, "Release to cancel  ·  Salvage is permanent", ROSE, True)
        elif batch:
            action = "unmark" if selected in marked else "mark"
            if selected in picker.blocked:
                canvas.center(34, *LEFT, f"{picker.blocked[selected]}  ·  Esc to cancel", MUTED)
            else:
                hint(canvas, 34, LEFT[0] + 1, LEFT[1] - 1, (("Enter / click", action), ("Drag", "across gear"), ("Esc", "cancel")), ROSE)
        else:
            _footer(canvas, facts["back"], "← Back to your " + WORDS[category][0], None)
    return canvas
