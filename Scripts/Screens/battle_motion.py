"""Choreography for the duel arena.

``direct`` describes one moment of a move and ``draw_arena`` paints it. Both are
pure functions of progress and clock, so any frame can be drawn on its own.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
import math
import random

from Scripts.potions import HEAL, POTIONS
from Scripts.Screens import duel_art as art
from Scripts.Screens.canvas import (
    BLUE, GOLD, GREEN, HEIGHT, MINT, WIDTH, Pixels, clamp, dim, draw_letters, ease_both, ease_in, ease_out, lettering, mix, overshoot, span,
)
from Scripts.player_colors import color_stops
from Scripts.Classes.fight import fight_of
from Scripts.Classes.roster import class_of

ARENA_WIDTH, FEET = 120, 29
# Where the arena lies on the screen: its left edge and its first row of pixels, with and without the
# battle log. The commands begin on this row of text.
MARGIN, TOP, LOW_TOP, COMMANDS = 3, 12, 18, 29
HERO_X = 20
WHITE = (255, 255, 255)
BLOOD = (255, 92, 92)
IDLE_HAND, IDLE_ANGLE = (12, 13), 58


@dataclass
class Actor:
    x: float = 0
    y: float = 0
    pose: str = "stand"
    hand: tuple = IDLE_HAND
    angle: float = IDLE_ANGLE
    weapon: str = "own"
    pull: float = 0
    glow: tuple = ()
    alpha: float = 1
    flash: float = 0
    flash_color: tuple = WHITE
    gray: float = 0
    ghosts: tuple = ()
    dissolve: float = 0
    # How far a raised guard or a new phase has come, or None for its state in the fight.
    guard: float = None
    changed: float = None
    mouth: bool = False


@dataclass
class Shot:
    hero: Actor = field(default_factory=Actor)
    foe: Actor = field(default_factory=Actor)
    shake: tuple = (0, 0)
    light: float = 1
    under: list = field(default_factory=list)
    over: list = field(default_factory=list)
    # The foe this shot is about (the target when None), and the actors of other foes by id.
    who: object = None
    also: dict = field(default_factory=dict)
    # How many foes stood here before, and how far they have moved to their new places.
    before: int = 0
    moved: float = 1
    # Helpers leave their resting place while they attack.
    resting: bool = True
    # Whether the foes are still walking in.
    arriving: bool = False


# The left edge of the foe being drawn, while a whole group stands in the arena.
_place = None
CROWD = 44, ARENA_WIDTH - 3


@contextmanager
def standing(left):
    """Let foe_left answer with this place."""
    global _place
    before, _place = _place, left
    try:
        yield
    finally:
        _place = before


def places(names):
    """The left edge of every foe in a fight."""
    if len(names) < 2:
        return [foe_left(name) for name in names]
    if names[0] in art.PARTS:
        from Scripts.Screens.dragon_art import SPOTS
        return [SPOTS[name][0] for name in names]
    widths = [art.foe(name)[1] for name in names]
    gap = min(7, (CROWD[1] - CROWD[0] - sum(widths)) / (len(names) - 1))
    left, result = CROWD[1] - sum(widths) - gap * (len(names) - 1), []
    for width in widths:
        result.append(round(left))
        left += width + gap
    return result


def foe_left(name):
    """Center opponents on the same mark, whatever their width."""
    if _place is not None:
        return _place
    return min(90 - art.foe(name)[1] // 2, ARENA_WIDTH - 3 - art.foe(name)[1])


def tremble(progress, strength):
    """A short, decaying screen shake in whole pixels."""
    power = strength * (1 - progress) ** 2
    return round(math.sin(progress * 47) * power), round(math.cos(progress * 39) * power * .5)


def burst(pixels, x, y, progress, *, count=18, color=GOLD, end=(200, 70, 40), speed=22, gravity=26, seed=1, spread=math.tau, aim=0.0):
    """Throw particles that follow a ballistic arc and burn out."""
    if not 0 < progress < 1:
        return
    rng = random.Random(seed)
    for _ in range(count):
        angle = aim + rng.uniform(-.5, .5) * spread
        pace = speed * rng.uniform(.35, 1)
        life = rng.uniform(.55, 1)
        if progress > life:
            continue
        part = progress / life
        px = x + math.cos(angle) * pace * part
        py = y - math.sin(angle) * pace * part + gravity * part * part * .5
        pixels.dot(px, py, mix(color, end, part), 1 - part ** 2)


def slash_arc(pixels, x, y, progress, *, radius=13, start=130, sweep=-190, color=WHITE, width=3):
    """A crescent whose bright head sweeps along the arc and leaves a tail."""
    if not 0 < progress < 1:
        return
    head = ease_out(clamp(progress * 1.7))
    fade = 1 - ease_in(progress)
    for step in range(64):
        part = step / 63
        if part > head:
            break
        tail = clamp(1 - (head - part) * 1.5)
        angle = math.radians(start + sweep * part)
        thick = width * math.sin(math.pi * clamp(part / max(.05, head)) * .92 + .08)
        for layer in range(max(1, round(thick))):
            reach = radius - layer
            pixels.dot(x + math.cos(angle) * reach, y - math.sin(angle) * reach, mix(color, WHITE, 1 - layer / 3), tail * fade)


def float_number(pixels, text, x, y, progress, color):
    """Pop a number up, hold it long enough to read, then let it go."""
    if progress <= 0:
        return
    rise = overshoot(clamp(progress / .28)) * 7 + progress * 2
    alpha = 1 - span(progress, .82, 1)
    _, width = lettering(text)
    left = clamp(x - width / 2, 2, ARENA_WIDTH - width - 2)
    draw_letters(pixels, left, max(1, y - rise), text, (color, mix(color, WHITE, .62)), alpha, shadow=(10, 10, 16))


def ring(pixels, x, y, radius, color, alpha, flat=1.0):
    for step in range(72):
        angle = math.tau * step / 72
        pixels.dot(x + math.cos(angle) * radius, y + math.sin(angle) * radius * flat, color, alpha)


def _recoil(progress, strength=6):
    return strength * math.exp(-progress * 7) * math.sin(min(math.pi, progress * 16)) if progress > 0 else 0


def _return(progress, distance):
    """Hop back to the starting mark after a strike."""
    back = ease_both(span(progress, .5, .9))
    return distance * (1 - back), -math.sin(math.pi * back) * 6, "air" if 0 < back < 1 else "stand" if back >= 1 else "stride"


def _dust(shot, x, progress, seed=4):
    shot.over.append(lambda pixels: burst(pixels, x, FEET - 1, progress, count=12, color=(206, 196, 176), end=(90, 84, 80),
                                          speed=12, gravity=-3, seed=seed, spread=2.2, aim=math.pi / 2))


def _hero_strike(shot, move, beat, t, name, amount, critical, tint=None):
    left, height = foe_left(name), art.foe(name)[2]
    reach = left - HERO_X - 19
    middle = FEET - art.heart(name)
    hero = shot.hero
    if beat == "windup":
        coil = ease_out(span(t, 0, .34))
        dash = ease_in(span(t, .4, 1))
        hero.x = -4 * coil * (1 - dash) + reach * dash
        hero.pose = "crouch" if dash <= 0 else "stride"
        hero.hand = (4, 9) if dash <= 0 or move != "riposte" else (12, 11)
        hero.angle = 58 + 82 * coil if move != "riposte" else 8
        if move == "skill":
            hero.y = -math.sin(math.pi * dash) * 9
            hero.pose = "crouch" if dash <= 0 else "air"
        if dash > .05:
            hero.ghosts = tuple((hero.x - 7 * step, .34 - step * .09) for step in (1, 2, 3))
        _dust(shot, HERO_X + 4, span(t, .4, .95))
        return
    hit = span(t, 0, .5)
    hero.x, hero.y, hero.pose = _return(t, reach)
    swing = ease_out(span(t, 0, .16))
    settle = ease_both(span(t, .5, .85))
    hero.hand = (13, 10 + round(3 * swing))
    hero.angle = (140 - 178 * swing) * (1 - settle) + IDLE_ANGLE * settle
    if move == "riposte":
        hero.angle = 0 if settle <= 0 else IDLE_ANGLE * settle
    shot.foe.x = _recoil(t, 8 if critical or move == "skill" else 5)
    shot.foe.flash = 1 - span(t, .03, .2)
    shot.shake = tremble(span(t, 0, .4), 3 if critical or move == "skill" else 1.4)
    x = left + 4
    tint = tint or {"attack": (255, 236, 170), "skill": BLUE, "riposte": MINT}[move]
    if critical:
        tint = GOLD
    if move == "riposte":
        shot.over.append(lambda pixels: [pixels.line(x - 16, FEET - 7 + row, x + 10 - abs(row) * 3, FEET - 7 + row, tint,
                                                    (1 - hit) * (1 - abs(row) * .3)) for row in (-2, -1, 0, 1, 2)] if hit < 1 else None)
    elif move == "skill":
        shot.over.append(lambda pixels: _shatter(pixels, x, middle, t))
    else:
        shot.over.append(lambda pixels: slash_arc(pixels, x - 1, middle, hit, color=tint))
        if critical:
            shot.over.append(lambda pixels: slash_arc(pixels, x + 1, middle, span(t, .08, .55), start=-120, sweep=190, radius=11, color=(255, 170, 90)))
    shot.over.append(lambda pixels: burst(pixels, x + 2, middle, hit, count=34 if critical else 18, color=mix(tint, WHITE, .3),
                                          end=dim(tint, .5), speed=30 if critical else 20, seed=round(amount) + 3))


def _shatter(pixels, x, y, t):
    """A guard of light cracks, then its shards scatter."""
    crack = span(t, 0, .14)
    scatter = span(t, .12, .75)
    rng = random.Random(5)
    for row in range(-9, 10):
        half = 7 - abs(row) * (.35 if row < 0 else .62)
        for col in range(round(-half), round(half) + 1):
            angle, pace = math.atan2(row, col + .01), rng.uniform(6, 26)
            edge = abs(col) >= half - 1 or abs(row) == 9
            color = (220, 240, 255) if edge or (crack > .3 and (col * 3 + row * 5) % 7 == 0) else BLUE
            if scatter <= 0:
                pixels.dot(x + col, y + row, color, .82 if edge else .42 + .3 * crack)
            elif rng.random() < .5:
                pixels.dot(x + col + math.cos(angle) * pace * scatter + 5 * scatter,
                           y + row + math.sin(angle) * pace * scatter * .7 + 16 * scatter * scatter, color, (1 - scatter) * .95)


def _hammerfall(shot, beat, t, name, amount):
    left, width = foe_left(name), art.foe(name)[1]
    target = left + min(width / 2, 14)
    reach = target - HERO_X - 16
    hero = shot.hero
    hero.weapon = "hammer"
    if beat == "windup":
        rise = ease_both(span(t, .12, .7))
        shot.light = 1 - .55 * span(t, 0, .3)
        hero.y, hero.x = -1.5 * rise, reach * ease_in(span(t, .62, 1))
        hero.pose = "crouch" if rise <= 0 else "air"
        hero.hand, hero.angle = (8, 5), 108 + math.sin(t * 40) * 3 * span(t, .4, 1)
        head_x, head_y = HERO_X + hero.x + 4, FEET - 22 + hero.y

        def gather(pixels):
            for index in range(26):
                phase = (t * 2.6 + index * .137) % 1
                angle = index * 2.4 + t * 5
                distance = 30 * (1 - phase) ** 1.4
                pixels.dot(head_x + math.cos(angle) * distance, head_y + math.sin(angle) * distance * .7,
                           mix((255, 170, 80), (255, 250, 220), phase), phase * span(t, .08, .3))
            pixels.disc(head_x, head_y, 9 + 3 * t, (255, 206, 112), .7 * t, soft=True)
        shot.over.append(gather)
        return
    fall = ease_in(span(t, 0, .1))
    back = span(t, .55, .92)
    hero.x, _, _ = _return(t, reach)
    hero.y = -1.5 * (1 - fall) if fall < 1 else -math.sin(math.pi * ease_both(back)) * 7
    hero.pose = "air" if fall < 1 or 0 < back < 1 else "crouch" if back <= 0 else "stand"
    hero.hand = (8, 5) if fall < .5 else (13, 11)
    hero.angle = 108 - 146 * fall if back <= 0 else -38 + (IDLE_ANGLE + 38) * ease_both(back)
    if back >= .6:
        hero.weapon, hero.hand = "own", IDLE_HAND
    landed = span(t, .09, 1)
    if landed <= 0:
        shot.light = .45
        return
    shot.light = .45 + .55 * ease_out(span(landed, 0, .5))
    shot.foe.flash = 1 - span(landed, .02, .25)
    shot.foe.flash_color = (255, 240, 200)
    shot.foe.x = _recoil(landed, 7)

    def beam(pixels):
        fade = 1 - span(landed, .02, .32)
        half = 9 * fade
        for col in range(-10, 11):
            glow = clamp(1 - abs(col) / max(.5, half)) * fade
            if glow > .04:
                for row in range(FEET):
                    pixels.dot(target + col, row, (255, 232, 170), glow)

    def shock(pixels):
        wave = ease_out(span(landed, 0, .6))
        fade = 1 - span(landed, .1, .65)
        for side in (-1, 1):
            for step in range(12):
                x = target + side * (4 + 46 * wave - step * 1.4)
                tall = round((7 - step * .5) * fade)
                for row in range(tall):
                    pixels.dot(x, FEET - 1 - row, mix((255, 244, 206), (232, 118, 62), step / 11), fade * (1 - row / 9))
        ring(pixels, target, FEET - 1, 4 + 40 * wave, (255, 226, 160), fade * .7, .22)
    shot.under.append(beam)
    shot.over.extend((shock, lambda pixels: burst(pixels, target, FEET - 3, span(landed, 0, .85), count=54, color=(255, 236, 180),
                                                  speed=44, gravity=44, seed=round(amount) + 9, spread=2.6, aim=math.pi / 2)))


def _drink(shot, beat, t, kind="heal"):
    hero, tint = shot.hero, POTIONS.get(kind, HEAL).tint
    # Healing glows green, whatever the bottle looked like.
    glow = GREEN if kind not in POTIONS or kind == "heal" else tint
    hero.weapon = ""
    x, y = HERO_X + 5, FEET - 12
    if beat == "windup":
        lift = ease_both(span(t, 0, .45))
        hero.hand = (12, 13 - round(8 * lift))
        shot.over.append(lambda pixels: pixels.sprite(art.flask(tint), HERO_X + 10, FEET - 20 + 11 - 8 * lift))
        return
    hero.hand = (12, 5 + round(8 * ease_both(span(t, 0, .3))))
    hero.flash, hero.flash_color = .5 * (1 - span(t, .1, .6)), glow

    def bloom(pixels):
        pixels.disc(x, y, 6 + 14 * ease_out(span(t, 0, .4)), glow, .5 * (1 - span(t, .1, .8)), soft=True)
        for index in range(14):
            life = span(t, index * .035, .5 + index * .035)
            if 0 < life < 1:
                px = x + math.sin(index * 2.4) * 11 + math.sin(life * 6 + index) * 1.5
                py = FEET - 2 - 23 * ease_out(life)
                color, alpha = mix(mix(glow, WHITE, .75), dim(glow, .85), life), 1 - life ** 2
                pixels.dot(px, py, color, alpha)
                if index % 3 == 0:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        pixels.dot(px + dx, py + dy, color, alpha * .85)
    shot.over.append(bloom)


def _foe_strike(shot, beat, t, name, amount, prevented, guard=""):
    from Scripts.Screens import dragon_art

    _, width, height, accent, style, muzzle = art.foe(name)
    left = foe_left(name)
    mouth_x, mouth_y = left + muzzle[0], FEET - height + muzzle[1]
    chest_x, chest_y = HERO_X + 7, FEET - 11
    foe, hero = shot.foe, shot.hero
    ranged, limb = style in ("fire", "magic", "gust", "sweep"), style in ("gust", "sweep")
    reach = left - HERO_X - 13
    if beat == "windup":
        if not ranged:
            coil, dash = ease_out(span(t, 0, .4)), ease_in(span(t, .46, 1))
            foe.x = 5 * coil * (1 - dash) - reach * dash
            foe.y = -math.sin(math.pi * dash) * (7 if style == "smash" else 3)
            if dash > .05:
                foe.ghosts = tuple((foe.x + 8 * step, .26 - step * .07) for step in (1, 2))
            _dust(shot, left + width / 2, span(t, .46, 1))
            return
        if limb:
            dragon_art.charge(shot, name, t, left)
            return
        foe.x = 2 * ease_out(t)
        foe.mouth = t > .3
        color = (120, 240, 184) if style == "magic" else (255, 190, 92)

        def charge(pixels):
            for index in range(18):
                phase = (t * 2.2 + index * .17) % 1
                angle = index * 2.4
                distance = 17 * (1 - phase)
                pixels.dot(mouth_x + foe.x + math.cos(angle) * distance, mouth_y + math.sin(angle) * distance, color, phase)
            pixels.disc(mouth_x + foe.x, mouth_y, 3 + 5 * t, color, .9, soft=True)
        shot.over.append(charge)
        return
    if ranged:
        flight = span(t, 0, .2)
        landed = span(t, .16 if not limb else .1, 1)
        if limb:
            dragon_art.land(shot, name, t, (chest_x, chest_y))
        elif style == "fire":
            pour = 1 - span(t, .34, .6)
            foe.x, foe.mouth = 2 * pour, pour > .1

            def flame(pixels):
                rng = random.Random(int(t * 40))
                for index in range(120):
                    part = rng.random()
                    if part > ease_out(flight) or rng.random() > pour:
                        continue
                    x = mouth_x + (chest_x - mouth_x) * part
                    y = mouth_y + (chest_y - mouth_y) * part + rng.uniform(-1, 1) * (1 + 7 * part)
                    color = mix((255, 246, 190), (240, 88, 44), clamp(part * .7 + rng.random() * .4))
                    pixels.dot(x, y, color)
                    pixels.dot(x + 1, y, color, .8)
                pixels.disc(chest_x, chest_y, 12, (255, 150, 70), .55 * pour * ease_out(flight), soft=True)
            shot.over.append(flame)
        else:
            def orb(pixels):
                if flight < 1:
                    x = mouth_x + (chest_x - mouth_x) * ease_in(flight)
                    y = mouth_y + (chest_y - mouth_y) * flight - math.sin(math.pi * flight) * 5
                    for step in range(6):
                        pixels.disc(x + step * 3, y - step * .4, 4 - step * .5, (120, 240, 184), .7 - step * .1, soft=True)
                    pixels.disc(x, y, 1.6, (232, 255, 244))
                for step in range(3):
                    wave = span(landed, step * .09, .5 + step * .09)
                    if 0 < wave < 1:
                        ring(pixels, chest_x, chest_y, 3 + 15 * ease_out(wave), (150, 240, 200), 1 - wave)
            shot.over.append(orb)
    else:
        landed = t
        back = ease_both(span(t, .42, .85))
        foe.x = -reach * (1 - back)
        foe.y = -math.sin(math.pi * back) * 4
        wave = span(t, 0, .42)
        if style == "claw":
            shot.over.append(lambda pixels: [slash_arc(pixels, chest_x + 9 + step * 3, chest_y - 2 + step, wave, radius=11, start=50,
                                                       sweep=170, color=accent, width=2) for step in range(3)])
        else:
            tint = (206, 140, 226) if style == "blade" else (255, 214, 156)
            shot.over.append(lambda pixels: slash_arc(pixels, chest_x + 6, chest_y, wave, radius=14, start=60, sweep=180, color=tint, width=4))
            if style == "smash":
                shot.over.append(lambda pixels: ring(pixels, chest_x, FEET - 1, 4 + 26 * ease_out(wave), (232, 214, 180), (1 - wave) * .8, .2)
                                 if 0 < wave < 1 else None)
    if landed <= 0:
        return
    hero.x = -_recoil(landed, 3 if prevented else 7)
    hero.flash, hero.flash_color = (1 - span(landed, .03, .28)) * (.45 if prevented else .9), BLUE if prevented else BLOOD
    hero.pose = "crouch" if span(landed, .02, .35) < 1 else "stand"
    shot.shake = tremble(span(landed, 0, .45), 1.5 if prevented else 3)
    if prevented and guard not in ("", "warrior"):
        from Scripts.Screens.class_moves import guarded
        guarded(shot, guard, landed, chest_x, chest_y)
    elif prevented:
        def dome(pixels):
            fade = 1 - span(landed, .1, .7)
            for step in range(60):
                angle = -math.pi / 2 + math.pi * step / 59
                for layer in range(3):
                    pixels.dot(chest_x + 2 + math.cos(angle) * (13 - layer), chest_y + math.sin(angle) * (13 - layer),
                               mix(WHITE, BLUE, layer / 2), fade * (1 - layer * .25))
        shot.over.append(dome)
        shot.over.append(lambda pixels: pixels.sprite(art.SHIELD, chest_x + 7 + hero.x, chest_y - 3, alpha=1 - span(landed, .55, .8)))
        shot.over.append(lambda pixels: burst(pixels, chest_x + 13, chest_y, span(landed, 0, .5), color=(210, 236, 255), end=BLUE, seed=8))
    else:
        shot.over.append(lambda pixels: burst(pixels, chest_x, chest_y, span(landed, 0, .5), count=16, color=(255, 170, 150), end=(150, 40, 48),
                                              speed=18, seed=round(amount) + 2))


def lands_at(kind, move):
    """When a blow connects, as a share of its impact beat."""
    if move == "enemy" or move == "ult":
        return .1
    return .13 if kind in ("ranger", "mage") and move in ("attack", "skill", "riposte") else .03


def direct(move, beat, t, name, *, amount=0, critical=False, prevented=0, kind="warrior", blows=1, guard="", plan="strike"):
    """Describe a move at progress t of its windup, impact, or finish."""
    from Scripts.Screens import class_moves, foe_moves
    shot = Shot()
    if move in foe_moves.MOVES:
        foe_moves.perform(shot, move, beat, t, name, amount)
    elif (kind, move) in class_moves.MOVES or move in class_moves.WOUNDS:
        class_moves.perform(shot, kind, move, beat, t, name, amount, critical, blows)
    elif move in ("attack", "skill", "riposte"):
        _hero_strike(shot, move, beat, t, name, amount, critical)
    elif move == "ult":
        _hammerfall(shot, beat, t, name, amount)
    elif move == "heal":
        _drink(shot, beat, t, plan)
    elif move == "enemy":
        _foe_strike(shot, beat, t, name, amount, prevented, guard)
        foe_moves.dress(shot, plan, beat, t, name, amount)
    elif move == "enter":
        slide, shot.arriving = ease_out(span(t, .06, .5)), True
        shot.hero.x, shot.foe.x = -46 * (1 - slide), 64 * (1 - ease_out(span(t, .22, .68)))
        shot.hero.pose = "stride" if slide < .96 and int(t * 26) % 2 else "stand"
        shot.light = .25 + .75 * ease_both(span(t, .1, .8))
        _dust(shot, foe_left(name) + art.foe(name)[1] / 2, span(t, .62, 1))
    elif move == "victory":
        shot.foe.dissolve = max(.001, ease_both(span(t, .08, .92)))
        shot.foe.flash = 1 - span(t, 0, .12)
        raised = ease_out(span(t, .3, .6))
        shot.hero.hand, shot.hero.angle = (12, 13 - round(12 * raised)), IDLE_ANGLE + 32 * raised
        shot.hero.y = -math.sin(math.pi * span(t, .3, .62)) * 4
    elif move == "defeat":
        fallen = t > .34
        shot.hero.pose = "fallen" if fallen else "crouch"
        shot.hero.weapon = "" if fallen else "own"
        shot.hero.gray, shot.hero.angle = ease_both(span(t, .1, .9)), -30
        shot.light = 1 - .5 * span(t, .2, 1)
        shot.shake = tremble(span(t, .34, .6), 2) if t > .34 else (0, 0)
        if fallen:
            _dust(shot, HERO_X + 6, span(t, .34, .8))
    if beat == "impact" and amount:
        where = (HERO_X + 7, FEET - 21) if move in ("enemy", "heal", "rescue", "splinter") else (foe_left(name) + art.foe(name)[1] / 2, FEET - min(art.foe(name)[2], 21) + 1)
        healed = move in ("heal", "rescue", "mend")
        color = GREEN if healed else BLOOD if move in ("enemy", "bleed", "splinter") else class_moves.WOUNDS[move] if move in class_moves.WOUNDS else GOLD if critical or move == "ult" else (255, 244, 214)
        text = f"{'+' if healed else '-'}{round(amount)}"
        late = span(t, .16 if art.foe(name)[4] in ("fire", "magic") and move == "enemy" else .34 if move == "shark" else lands_at(kind, move), 1)
        shot.over.append(lambda pixels: float_number(pixels, text, *where, late, color))
    return shot


def _draw_foe(pixels, name, actor, clock, light):
    sprite, width, height, _, style, muzzle = art.foe(name)
    x, y = foe_left(name) + actor.x, FEET - height + actor.y
    if name == "Dragon" and actor.changed and not actor.dissolve:
        # In the air, with the wind of its wings on the ground.
        y -= (5 + 1.4 * math.sin(clock * 3.4)) * actor.changed
        for index in range(8):
            life = (clock * 1.3 + index * .125) % 1
            pixels.dot(x + width / 2 + (index % 2 * 2 - 1) * (5 + 22 * life), FEET - 1 - life * 3, (206, 160, 130), (1 - life) * .6 * actor.changed)
    breath = 1 if math.sin(clock * 2.1) > .55 and not actor.flash else 0
    if actor.dissolve:
        part = actor.dissolve
        for dx, dy, color in sprite:
            # Each pixel leaves in its own time, so the figure drifts apart.
            leave = ((dx * 73 + dy * 151 + dx * dy * 13) % 97) / 97 * .62
            gone = clamp((part - leave) / .38)
            if gone < 1:
                glow = mix(color, (255, 236, 196), min(1, gone * 1.6))
                pixels.dot(x + dx + gone * gone * (8 + dy % 5), y + dy - gone * (10 + (dx * 7) % 13), glow, 1 - gone)
        return
    for ghost_x, alpha in actor.ghosts:
        pixels.sprite(sprite, foe_left(name) + ghost_x, y, alpha=alpha)
    pixels.sprite(sprite, x, y + breath, flash=actor.flash, flash_color=actor.flash_color, alpha=actor.alpha, light=light)
    if name == "Dark Knight":
        art.draw_weapon(pixels, x + 2, y + muzzle[1] + breath, 112, "dark", alpha=actor.alpha)
    elif style == "magic":
        pixels.disc(x + muzzle[0], y + muzzle[1] + breath, 5 + math.sin(clock * 3), (120, 240, 184), .45, soft=True)
    elif style == "fire" and math.sin(clock * .9) > .7:
        for step in range(3):
            pixels.dot(x + muzzle[0] - 1 - step, y + muzzle[1] - step * 2 - clock * 5 % 2, (190, 180, 180), .4 - step * .1)


def _lineup(fight, shot):
    """Where every foe stands right now, even while the group makes room."""
    names = [foe.name for foe in fight.foes]
    now = places(names)
    if shot.before and shot.moved < 1:
        old = places(names[:shot.before])
        old += now[len(old):]
        return [a + (b - a) * ease_both(shot.moved) for a, b in zip(old, now)]
    return now


def _draw_body(pixels, fight, shot, who, clock, state):
    """Three foes that are one animal: painted as one, with what each part suffers from on top."""
    from Scripts.Screens import class_moves, dragon_art, foe_moves

    body, looks = fight.body, {}
    for foe in fight.foes:
        actor = shot.foe if foe is who else shot.also.get(id(foe)) or Actor()
        gone = id(foe) in fight.gone
        # A beaten part sinks down instead of drifting apart, unless the whole dragon is beaten.
        looks[foe.name] = actor, 1.0 if gone else ease_both(actor.dissolve) if actor.dissolve else 0.0
    over = shot.foe.dissolve if who is body.head or body.head.hp <= 0 else 0
    if over:
        # The beaten dragon lies down. It is only tired, and nobody crumbles here.
        looks = {name: (actor, float(id(foe) in fight.gone)) for foe, (name, (actor, _)) in zip(fight.foes, looks.items())}
        shot.foe.x = shot.foe.y = 0
    flight = float(body.flying) if shot.foe.changed is None else shot.foe.changed if body.flying else 1 - shot.foe.changed if body.grounded and body.flew else 0.0
    shift = shot.foe.x if shot.arriving else 0
    if shift:
        shot.foe.x = 0
    for col in range(66, 110):
        pixels.dot(col + shift, FEET, (8, 9, 14), .4)
    if flight:
        pixels.disc(84, 14, 36, (255, 176, 96), .16 * flight, soft=True)
    dragon_art.draw(pixels, clock, looks, sleep=1.0 if body.asleep else ease_both(over), flight=flight * (1 - over), x=shift, blanket=body.asleep)
    if over or shift:
        return
    for foe, left in zip(fight.foes, places([foe.name for foe in fight.foes])):
        if id(foe) in fight.gone or foe.hp <= 0:
            continue
        with standing(left):
            actor = looks[foe.name][0]
            if state is not None:
                marks = state.marks_of(foe)
                class_moves.draw_ailments(pixels, foe.name, actor, marks, clock)
                foe_moves.wounds(pixels, foe.name, actor, marks, clock)
            if getattr(foe, "intent", "") == "staggered":
                foe_moves.dazed(pixels, foe.name, clock, actor)


def _draw_foes(pixels, player, enemy, shot, clock, state):
    from Scripts.Screens import class_moves, foe_moves
    fight = fight_of(enemy)
    who = shot.who or enemy
    if fight.body is not None:
        _draw_body(pixels, fight, shot, who, clock, state)
        return
    for foe, left in zip(fight.foes, _lineup(fight, shot)):
        if id(foe) in fight.gone:
            continue
        actor = shot.foe if foe is who else shot.also.get(id(foe)) or Actor()
        if actor.guard is None:
            actor.guard = float(bool(getattr(foe, "guarding", False)))
        if actor.changed is None:
            actor.changed = float(bool(getattr(foe, "phase", None)))
        # Companions breathe at their own pace.
        own = clock + fight.foes.index(foe) * .9
        with standing(left if fight.crowded or shot.moved < 1 else None):
            width = art.foe(foe.name)[1]
            center = foe_left(foe.name) + width / 2 + actor.x
            for col in range(round(-width * .36), round(width * .36) + 1):
                pixels.dot(center + col, FEET, (8, 9, 14), .45 * (1 - actor.dissolve))
            if shot.before and shot.moved < 1 and fight.foes.index(foe) >= shot.before:
                foe_moves.climb(pixels, foe.name, ease_out(shot.moved))
                continue
            if actor.changed and not actor.dissolve:
                foe_moves.aura(pixels, foe.name, actor, own)
            _draw_foe(pixels, foe.name, actor, own, 1)
            if actor.dissolve:
                continue
            if state is not None:
                marks = state.marks_of(foe)
                class_moves.draw_ailments(pixels, foe.name, actor, marks, own)
                foe_moves.wounds(pixels, foe.name, actor, marks, own)
            if actor.guard:
                foe_moves.shield(pixels, foe.name, actor.guard, own, actor)
            if getattr(foe, "intent", "") == "staggered":
                foe_moves.dazed(pixels, foe.name, own, actor)


class Scene(Pixels):
    """The whole screen, measured from the corner of the arena.

    Moves know only the arena. What leaves it goes on over the rest of the screen.
    """
    __slots__ = ("top",)

    def __init__(self, source, top):
        super().__init__(source.width, source.height, source=source)
        self.top = top

    def dot(self, x, y, color, alpha=1.0):
        super().dot(round(x) + MARGIN, round(y) + self.top, color, alpha)

    def rect(self, x, y, width, height, color, alpha=1.0):
        # Cut off what lies above the screen, so it does not come back below.
        top, height = round(y) + self.top, round(height)
        super().rect(round(x) + MARGIN, max(0, top), width, height + min(0, top), color, alpha)

    def disc(self, x, y, radius, color, alpha=1.0, soft=False):
        super().disc(x + MARGIN, y + self.top, radius, color, alpha, soft)

    def sprite(self, sprite, x, y, **looks):
        super().sprite(sprite, round(x) + MARGIN, round(y) + self.top, **looks)

    def flat(self):
        """The same picture with its real corner."""
        result = Pixels(0, 0)
        result.width, result.height, result.rows = self.width, self.height, self.rows
        return result


@lru_cache(maxsize=16)
def surroundings(name, top):
    """The battlefield over the whole screen. It melts into the dark behind the names and the commands."""
    ground = top + FEET - 1
    pixels = art.backdrop(name, WIDTH, HEIGHT * 2, ground).copy()
    deep = mix(pixels.rows[-1][0], (9, 10, 15), .82)
    start, end = ground + 4, max(2 * COMMANDS - 3, ground + 17)
    for y, row in enumerate(pixels.rows):
        if y < 14:
            shade, part = dim(pixels.rows[0][0], .5), .8 * (1 - y / 14) ** .8
        elif y > start:
            # Both pixels of a row of text are equally dark, so letters rest on an even ground.
            shade, part = deep, clamp((y // 2 * 2 + 1 - start) / (end - start)) ** .8
        else:
            continue
        pixels.rows[y] = [mix(color, shade, part) for color in row]
    return pixels


def draw_arena(player, enemy, clock=0.0, shot=None, *, top=TOP, state=None):
    """Paint the battlefield. Returns pixels for the whole screen; the arena begins at this row of pixels."""
    from Scripts.Screens import class_moves, foe_moves
    shot = shot or Shot()
    kind = class_of(player)
    armed, ready = state is not None and state.armed, state is not None and state.ultimate >= state.full
    condition = getattr(enemy, "condition", "Clear skies")
    pixels = Scene(surroundings(getattr(fight_of(enemy), "place", None) or fight_of(enemy).foes[0].name, top), top)
    if shot.light < 1:
        cache = {}
        for row in pixels.rows:
            for index, color in enumerate(row):
                lit = cache.get(color)
                if lit is None:
                    lit = cache[color] = dim(color, shot.light)
                row[index] = lit
    art.draw_weather(pixels, condition, clock, FEET - 2)
    if fight_of(enemy).ground is not None:
        art.draw_ground(pixels, fight_of(enemy).ground, clock, FEET)
    for paint in shot.under:
        paint(pixels)
    hero = shot.hero
    for col in range(-7, 8):
        pixels.dot(HERO_X + 5 + hero.x + col, FEET, (8, 9, 14), .45)
    _draw_foes(pixels, player, enemy, shot, clock, state)
    if state is not None and state.gift and shot.resting and hero.pose != "fallen":
        foe_moves.helper_at_rest(pixels, state.gift, clock)

    stops = color_stops(player)
    breath = 1 if math.sin(clock * 2.4 + 1) > .5 and hero.pose == "stand" and not hero.y else 0
    x, feet = HERO_X + hero.x, FEET + hero.y
    for ghost_x, alpha in hero.ghosts:
        art.draw_hero(pixels, HERO_X + ghost_x, feet, stops, hero.pose, hand=hero.hand, clock=clock, alpha=alpha, kind=kind.key)
    if ready and hero.pose == "stand":
        # A full ultimate charge rises off the ground around the fighter.
        for index in range(10):
            life = (clock * .8 + index * .1) % 1
            pixels.dot(x + 5 + math.sin(index * 2.3) * 9, FEET - 1 - life * 20, (255, 214, 120), (1 - life) * .8)
    hand = hero.hand[0], hero.hand[1] + breath
    hand_x, hand_y = art.draw_hero(pixels, x, feet, stops, hero.pose, clock=clock, hand=hand, alpha=hero.alpha,
                                   flash=hero.flash, flash_color=hero.flash_color, gray=hero.gray, kind=kind.key)
    if hero.weapon:
        arms = kind.arms if hero.weapon == "own" else hero.weapon
        glow = hero.glow or ((255, 206, 112) if arms == "hammer" else class_moves.POWER_LIGHT[kind.key] if armed else None)
        art.draw_weapon(pixels, hand_x, hand_y, hero.angle, arms, glow=glow, alpha=hero.alpha, pull=hero.pull)
    if hero.pose == "fallen":
        art.draw_weapon(pixels, x + 24, FEET - 1, 8, kind.arms)
    elif state is not None and state.ward:
        class_moves.draw_ward(pixels, x + 5, FEET - 10 + hero.y, clock)
    if state is not None and state.guarding and hero.pose == "stand" and not hero.x:
        foe_moves.hero_shield(pixels, clock)
    for paint in shot.over:
        paint(pixels)
    return pixels.flat().shifted(*shot.shake)
