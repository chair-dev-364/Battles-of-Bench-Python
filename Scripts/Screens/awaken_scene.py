"""The red workshop: three cards for a weapon, and the moment it wakes up."""
from functools import lru_cache
import math
import time

from Scripts import awakening as rules, functions as api
from Scripts.Screens import award_popup, cave_cards as cards, cave_rooms as rooms
from Scripts.Screens import duel_art as art
from Scripts.Screens.armoury import gear_sprite
from Scripts.Screens.battle_motion import burst, ring
from Scripts.Screens.canvas import INK, MUTED, WIDTH, Canvas, Pixels, Stage, clamp, draw_title, ease_both, ease_in, ease_out, fade_title, flare, hint, mix, play_frames, span
from Scripts.Screens.forge_scene import RARITY, _hammer, draw_forge

TALL = 72
RED, HOT, WHITE = (255, 72, 58), (255, 176, 130), (255, 255, 255)
ULTRA = RARITY[rules.ULTRA]
LENGTH, CRACKED, BLOW, CALM = 6.4, 1.1, 2.75, 4.6
MIDDLE, FLOOR, ANVIL, HIGH = 63, 58, 44, 25


def tint_of(rarity):
    return RARITY.get(rarity, RARITY[{"0b": "02", "07": "03", "0c": "03"}.get(rarity, "08")])


def _center(canvas, row, parts):
    canvas.center_spans(row, 2, WIDTH, parts)


@lru_cache(maxsize=1)
def _red_hall():
    """The workshop with its fire turned red. It stays still behind the cards."""
    pixels = Pixels(WIDTH, TALL)
    draw_forge(pixels, MIDDLE, FLOOR, 1.3, .8)
    pixels.rows = [[mix(color, (90, 14, 20), .34) for color in row] for row in pixels.rows]
    pixels.disc(MIDDLE, 40, 60, RED, .12, soft=True)
    return pixels


def _big(pixels, item, tint, x, y, *, alpha=1.0, flash=0.0, crack=0.0, clock=0.0):
    """The weapon at twice its size. crack from 0 to 1 lets red light run through it."""
    kind = str(getattr(item, "type_raw", "") or "").lower()
    if kind in ("bow", "wand"):
        # These two are thin, so they are drawn large instead of enlarged.
        reach = 44
        layer = Pixels(reach * 2, reach * 2)
        layer.rows = [[pixels.rows[py][px] if 0 <= py < TALL and 0 <= px < WIDTH else (0, 0, 0) for px in range(round(x) - reach, round(x) + reach)]
                      for py in range(round(y) - reach, round(y) + reach)]
        if kind == "bow":
            for thick in (0, 1):
                art.draw_weapon(layer, reach + thick, reach, 38, "bow", length=22, glow=tint)
        else:
            for thick in (0, 1):
                art.draw_weapon(layer, reach - 7 + thick, reach + 10, 58, "staff", length=22, glow=tint)
        width = height = reach
        sprite = [(px, py, color) for py, row in enumerate(layer.rows) for px, color in enumerate(row)
                  if 0 <= round(y) - reach + py < TALL and 0 <= round(x) - reach + px < WIDTH and color != pixels.rows[round(y) - reach + py][round(x) - reach + px]]
        left, top, size = round(x) - reach, round(y) - reach, 1
        middle = reach, reach, 40
    else:
        sprite, width, height = gear_sprite(item, "Weapons", tint)
        left, top, size = round(x - width), round(y - height), 2
        middle = width / 2, height / 2, max(width, height)
    for dx, dy, color in sprite:
        # The cracks are lines that wander through the weapon from its middle outwards.
        away = math.hypot(dx - middle[0], dy - middle[1]) / middle[2] * 2
        vein = abs(math.sin(dx * .9 + math.sin(dy * .7) * 1.6)) < .34 or abs(math.sin(dy * 1.1 + math.sin(dx * .8) * 1.4)) < .2
        if crack and vein and away < crack * 1.5:
            color = mix(color, mix(RED, HOT, .5 + .5 * math.sin(clock * 9 + dx + dy)), min(1, crack * 1.6))
        pixels.rect(left + dx * size, top + dy * size, size, size, mix(color, WHITE, flash) if flash else color, alpha)


def _rays(pixels, x, y, clock, strength, color, near=16, far=60):
    for index in range(18):
        angle = index * math.tau / 18 + clock * .16
        reach = far * (.6 + .4 * math.sin(index * 2.7 + clock * 1.3))
        for step in range(near, max(near, round(reach)), 1):
            fade = strength * (1 - (step - near) / max(1, reach - near))
            pixels.dot(x + math.cos(angle) * step, y + math.sin(angle) * step * .8, color, fade)
            pixels.dot(x + math.cos(angle + .02) * step, y + math.sin(angle + .02) * step * .8, color, fade * .6)


def _embers(pixels, clock, strength, count=34):
    for index in range(count):
        life = (clock * (.16 + index % 5 * .035) + index * .137) % 1
        x = (index * 41) % WIDTH + math.sin(clock * 1.2 + index) * 3
        pixels.dot(x, 66 - life * 64, mix(HOT, RED, life), strength * math.sin(math.pi * life))


def _tint(pixels, first, color, share):
    """Mix a colour into all rows from first on. Most of a row looks alike, so every colour is mixed only once."""
    for y in range(first, TALL):
        part, row = share(y), pixels.rows[y]
        made = {tone: mix(tone, color, part) for tone in set(row)}
        pixels.rows[y] = [made[tone] for tone in row]


def awaken_canvas(item, before, effect, t, clock, last=False, keys=()):
    """The weapon wakes up. t is in seconds; item already carries its new rarity."""
    old, new = tint_of(before), tint_of(item.rarity)
    pixels = Pixels(WIDTH, TALL)
    rise, crack = ease_both(span(t, .15, 1.2)), span(t, CRACKED, BLOW)
    after = t - BLOW
    heat = .5 + .4 * crack if after < 0 else .95 - .35 * span(after, 0, 2)
    draw_forge(pixels, MIDDLE, FLOOR, clock, heat)
    red = .12 * rise + .34 * crack if after < 0 else .5 - .24 * span(after, .3, 2)
    _tint(pixels, 0, (96, 12, 20), lambda y: red)
    lift = ANVIL - (ANVIL - HIGH) * rise + math.sin(clock * 1.7) * .9 * rise
    if after < 0:
        # It hangs over the anvil. Red light gathers in it, and it sinks to meet the hammer.
        lift += (ANVIL - 7 - HIGH) * ease_in(span(t, BLOW - .45, BLOW))
        pixels.disc(MIDDLE, lift, 16 + 14 * crack, RED, .22 * rise + .4 * crack, soft=True)
        for index in range(56):
            life = (t * .9 + index * .173) % 1
            angle, reach = index * 2.4 + life * 2.2, 62 * (1 - life) ** 1.3 + 8
            pixels.dot(MIDDLE + math.cos(angle) * reach, lift + math.sin(angle) * reach * .7, mix(RED, HOT, life), crack * life)
        _big(pixels, item, old, MIDDLE, lift, crack=crack, clock=clock)
        swing = t - (BLOW - .75)
        if swing > 0:
            # It comes in from the left, is raised, and falls once.
            enter, fall = ease_out(span(swing, 0, .35)), span(swing, .5, .75) ** 2
            _hammer(pixels, -24 + (MIDDLE - 3) * enter, 27 + 4 * fall, 74 + 30 * enter - 98 * fall)
    else:
        open_, calm = ease_out(span(after, 0, .5)), span(t, CALM - .6, CALM + .4)
        lift = ANVIL - 7 - (ANVIL - 7 - HIGH) * ease_both(span(after, .12, 1.1)) + math.sin(clock * 1.7) * .9 * span(after, .6, 1.2)
        blaze = 1 - span(after, .25, 1.9)
        pixels.disc(MIDDLE, lift, 30 + 34 * open_, RED, .3 + .45 * flare(blaze, .35), soft=True)
        _rays(pixels, MIDDLE, lift, clock, .16 + .5 * blaze, mix(RED, HOT, .4))
        for index, begin in enumerate((0, .16, .36)):
            part = span(after, begin, begin + 1.1)
            if 0 < part < 1:
                ring(pixels, MIDDLE, lift, 8 + 66 * ease_out(part), mix(HOT, RED, index / 2), (1 - part) * .9, .72)
        burst(pixels, MIDDLE, lift, span(after, 0, 1.6), count=90, color=(255, 226, 190), end=RED, speed=64, gravity=30, seed=5)
        burst(pixels, MIDDLE, lift + 2, span(after, .1, 2.1), count=50, color=HOT, end=(150, 20, 30), speed=40, gravity=44, seed=9)
        pixels.disc(MIDDLE, lift, 17, new, .3 + .1 * math.sin(clock * 2.4), soft=True)
        _big(pixels, item, new, MIDDLE, lift, flash=flare(1 - span(after, .05, .7), .15), clock=clock)
        if after < .5:
            leave = ease_in(span(after, .08, .5))
            _hammer(pixels, MIDDLE - 27 - 60 * leave, 31 - 8 * leave, 6 + 60 * ease_out(span(after, 0, .3)))
        if calm:
            # Loose shards circle it from now on.
            for index in range(10):
                angle = index * math.tau / 10 + clock * .5
                pixels.rect(MIDDLE + math.cos(angle) * 27, lift + math.sin(angle) * 9, 2, 2, mix(new, WHITE, .3 + .3 * math.sin(clock * 3 + index)), calm * (.55 + .45 * math.sin(angle)))
    _embers(pixels, clock, .25 + .5 * max(crack if after < 0 else 1, 0))
    # The lower part gets darker for the words, without an edge.
    shown = span(t, CALM - 1.0, CALM)
    if shown:
        _tint(pixels, 38, (16, 6, 10), lambda y: shown * .84 * clamp((y - 38) / 12))
    if 0 < shown < 1:
        fade_title(pixels, 2, 3, "Awakened!", mix(RED, HOT, .4), shown, right=124)
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    dim = lambda color, amount: mix(pixels.rows[56][MIDDLE], color, amount)
    if shown:
        if shown == 1:
            draw_title(canvas, 2, 3, "Awakened!", mix(RED, HOT, .4), clock=clock, right=124)
        _center(canvas, 25, [(item.name, dim(mix(new, WHITE, .35), shown), True)])
        later = span(t, CALM - .4, CALM + .5)
        if later:
            _center(canvas, 26, [(rules.NAMES.get(before, "Common"), dim(old, later)), ("  →  ", dim(MUTED, later)), (rules.NAMES[item.rarity], dim(new, later), True)])
        final = span(t, CALM + .2, CALM + 1.1)
        if final:
            _center(canvas, 29, [(f"{effect.icon} {effect.name}", dim(mix(RED, HOT, .6), final), True)])
            _center(canvas, 30, [(effect.text, dim(INK, final))])
    if last:
        _center(canvas, 32, [("It is locked now, so nobody can salvage it by accident.", MUTED)])
        hint(canvas, 35, 1, WIDTH, keys, ink=mix(RED, HOT, .4))
    return canvas


def effect_card(effect):
    own = effect.gift and True
    foot = ((("Only for this weapon", ULTRA, True),),) if own else ((("Awakening", mix(RED, HOT, .5), True),),)
    return cards.Card(effect.icon, ULTRA if own else mix(RED, HOT, .5), effect.name, ((effect.text, INK),), foot=foot)


def choose(player, number, item):
    """Lay out the waiting cards and wake the weapon up. Returns the new weapon, or None when nothing was chosen yet."""
    keys = rules.waiting(item)
    effects = [rules.EFFECTS[key] for key in keys]
    rarity = rules.HIGHER[item.rarity]
    words = [[(item.name, mix(tint_of(rarity), WHITE, .3), True), (" keeps everything it can do, and gains one of these.", INK)],
             [("It becomes ", MUTED), (rules.NAMES[rarity], tint_of(rarity), True), (", with 12% more attack and 20% more critical damage.", MUTED)]]
    picked = rooms.pick_card("Choose its spirit", [effect_card(effect) for effect in effects], _red_hall(), ink=mix(RED, HOT, .4), words=words,
                             keys=(("← →", "look"), ("Enter", "take it"), (rooms._esc(), "decide later")))
    if picked is None:
        return None
    before = item.rarity
    awake = rules.finish(player, number, keys[picked])
    watch(awake, before, effects[picked])
    return awake


def watch(item, before, effect):
    """Play the awakening. It can be skipped, and it ends as one calm picture."""
    from Scripts.console_input import key

    stage, animated = Stage(), api.animations_enabled()
    clock = lambda: time.monotonic() % 3600 if animated else 0.0
    api.sound("forge_awaken", channel="sfx")
    if animated:
        award_popup.wait(LENGTH / max(.1, api.animation_rate()))
        play_frames(LENGTH / max(.1, api.animation_rate()), lambda part: stage.show(awaken_canvas(item, before, effect, part * LENGTH, clock())), skip=rooms._skip)
        award_popup.wait(0)
    while True:
        stage.show(awaken_canvas(item, before, effect, LENGTH, clock(), last=True, keys=(("Enter", "back to the workshop"),)))
        event = key(timeout=stage.pace() if animated else None, mouse=getattr(api.setting, "mouse_controls", False))
        if event in (None, "TIMEOUT") or isinstance(event, dict) and not (event.get("event") == "down" and event.get("button") == "left"):
            continue
        return
