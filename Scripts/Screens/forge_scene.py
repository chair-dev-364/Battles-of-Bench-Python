"""Pictures for upgrading a whole gear category: hearth, preview, forging and recap."""
from functools import lru_cache
import math
import random

from Scripts.Screens import duel_art as art
from Scripts.Screens.canvas import (
    BLUE, EDGE, FAINT, GOLD, GREEN, INK, MINT, MUTED, ROSE, WIDTH, Canvas, Pixels, bake, clamp, dim, draw_letters, draw_shaded,
    draw_title, fade_title, ease_both, ease_in, ease_out, flare, hint, lettering, mix, overshoot, shorten, span, text_width,
)

LEFT, RIGHT = (3, 71), (74, 124)
CARD_ROW, PAGE = 8, 9
STEP_ROW, LESS, TRACK, MORE = 26, (8, 12), (15, 59), (62, 66)
ACTION_ROW, BACK_ROW = 32, 34
RECAP_PAGE, TALL = PAGE, 5
WHITE, EMBER, HOT = (255, 255, 255), (255, 150, 70), (255, 236, 176)
RED = (232, 96, 96)
CENTER, FLOOR = 63, 62
PAPER = (16, 17, 22)  # Close to the terminal background, so fades leave no black boxes.
RARITY = {"08": (226, 230, 238), "02": (70, 198, 107), "03": (122, 195, 230), "0d": (214, 138, 230), "0e": (240, 232, 158), "0f": (255, 143, 116)}
WORDS = {"Weapons": ("weapons", "weapon"), "Bodywear": ("armor", "armor piece"), "Helmets": ("helmets", "helmet"), "Fragments": ("fragments", "fragment")}
ANVIL = bake((
    "..tttttttttttttttttttt..", "hhtttttttttttttttttttttt", ".hhhsssssssssssssssssss.", "...hhsssssssssssssssd...",
    "......dssssssssssd......", ".......dssssssssd.......", ".......dssssssssd.......", "......dssssssssssd......",
    "....ddddddddddddddddd...", "...dddddddddddddddddddd.",
), (("t", (190, 198, 214)), ("h", (152, 160, 178)), ("s", (104, 112, 130)), ("d", (70, 76, 92))))


def tint_of(row):
    return RARITY.get(row.rarity, RARITY["08"])


def count_label(count, category):
    plural, single = WORDS[category]
    return f"{count} {single}" if count == 1 else f"{count} {plural if category != 'Bodywear' else 'armor pieces'}"


@lru_cache(maxsize=8)
def _hall(width, height, center, floor):
    """The dark workshop, its stonework and the light the hearth casts on it."""
    pixels = Pixels(width, height)
    rng = random.Random(7)
    for y in range(height):
        for x in range(width):
            away = ((x - center) ** 2 + ((y - floor + 12) * 1.15) ** 2) ** .5
            warm = clamp(1 - away / (width * .56)) ** 1.5
            if y >= floor:
                color = mix((20, 19, 25), (104, 66, 46), warm)
            else:
                offset = 4 if y // 4 % 2 else 0
                joint = y % 4 == 3 or (x + offset) % 9 == 0
                color = mix((15, 16, 22), (74, 46, 42), warm)
                if joint:
                    color = dim(color, .72)
            pixels.rows[y][x] = color
    for _ in range(width // 5):
        x, y = rng.randrange(width), rng.randrange(max(1, floor - 2))
        pixels.rect(x, y, 3, 1, mix(pixels.rows[y][x], (0, 0, 0), .16))
    # Tools hang on either side and a barrel stands ready for quenching.
    for x, length in ((center - 27, 9), (center - 23, 7), (center + 23, 8), (center + 27, 10)):
        if 2 <= x < width - 3:
            pixels.line(x, floor - 21, x, floor - 21 + length, (92, 66, 52))
            pixels.rect(x - 1, floor - 22, 3, 2, (112, 116, 130))
    if center - 30 >= 0:
        for row in range(8):
            pixels.rect(center - 30, floor - 8 + row, 8, 1, (54, 56, 66) if row in (1, 6) else (96, 66, 48))
        pixels.rect(center - 29, floor - 8, 6, 1, (92, 140, 160))
    return pixels


def draw_forge(pixels, center, floor, clock, heat=.6):
    """Paint the hall, an arched hearth with live flames, and the anvil."""
    hall = _hall(pixels.width, pixels.height, center, floor)
    for target, source in zip(pixels.rows, hall.rows):
        target[:] = source
    # The opening is an arch with stones around its edge.
    half, top = 14, floor - 21
    for y in range(top - 2, floor):
        rise = clamp((top + 9 - y) / 11)
        inner = half * (1 - rise * rise) ** .5 if rise else half
        for x in range(round(-inner) - 3, round(inner) + 4):
            if abs(x) > inner or y < top:
                shade = (96, 86, 90) if (x // 3 + y // 3) % 2 else (78, 70, 76)
                pixels.dot(center + x, y, mix(shade, EMBER, .16 * heat))
            else:
                depth = clamp((y - top) / 21)
                pixels.dot(center + x, y, mix((26, 14, 18), mix((70, 26, 24), (190, 70, 36), heat), depth * depth))
    for column in range(-12, 13):
        reach = (17 - abs(column) * .75) * (.35 + .75 * heat)
        tall = reach * (.7 + .3 * math.sin(clock * 8.5 + column * 1.7) * math.cos(clock * 5.1 + column * .8))
        for step in range(max(1, round(tall))):
            part = step / max(1, tall)
            sway = math.sin(clock * 6 + step * .5 + column) * part * 1.3
            pixels.dot(center + column + sway, floor - 1 - step, mix((255, 238, 160), (226, 70, 40), clamp(part * 1.1 + abs(column) * .03)), .95)
    pixels.disc(center, floor - 9, 23, EMBER, .2 * heat + .03 * math.sin(clock * 9), soft=True)
    pixels.sprite(ANVIL, center - 12, floor - 9)
    if heat > .5:
        for x in range(-9, 10):
            pixels.dot(center + x, floor - 9, EMBER, (heat - .5) * (1 - abs(x) / 10))
    for index in range(14):
        life = (clock * (.22 + index % 4 * .05) + index * .173) % 1
        pixels.dot(center + math.sin(index * 2.3 + life * 4) * (6 + 16 * life), floor - 8 - life * (floor - 10),
                   mix((255, 214, 120), (210, 70, 44), life), (1 - life) * (.3 + .6 * heat))


def _hammer(pixels, x, y, angle):
    """A smith's hammer. The hand is at x, y and the head at the far end."""
    turn = math.radians(angle)
    ux, uy = math.cos(turn), -math.sin(turn)
    length = 21
    pixels.line(x - ux * 4, y - uy * 4, x + ux * length, y + uy * length, art.WOOD, thick=2)
    cx, cy = x + ux * length, y + uy * length
    for across in range(-12, 13):
        for along in range(-7, 8):
            a, b = across / 2, along / 2
            tone = (238, 242, 250) if a < -5 else (118, 128, 150) if b > 1.5 else (172, 182, 202)
            pixels.dot(cx + ux * b + uy * a, cy + uy * b - ux * a, tone)


def draw_frame(canvas, scene, dividers=(23, 31, 33), room=None, alpha=1.0):
    """The panel's frame and picture. room holds the wall that shows through it."""
    left, right = LEFT
    edge = lambda row: dim(mix(EDGE, RED, span(row, 28, 35)), alpha)
    if room is None:
        canvas.box(7, left, 35, right, edge, dividers=dividers)
        canvas.pixels(8, left + 1, scene)
        return
    wall = Pixels(right - left + 1, 58)
    wall.rows = [row[left - 1:right] for row in room.rows[12:70]]
    for y, row in enumerate(scene.rows):
        under = wall.rows[y + 2]
        for x, color in enumerate(row):
            if color is not None:
                # The forge glows out of the wall instead of ending at a border.
                # It stays solid until close to the frame, so tools and stones keep their shape.
                near = min(1.0, (min(x, len(row) - 1 - x) + 1) / 6, (y + 1) / 5, (len(scene.rows) - y) / 4)
                near *= (2 - near) * alpha
                under[x + 1] = mix(under[x + 1], color, near) if near < 1 else color
    canvas.pixels(7, left, wall)
    canvas.box(7, left, 35, right, edge, dividers=dividers, clear=False)


def _room(category):
    """The wall of the inventory screen this category came from."""
    from Scripts.Screens.armoury import armoury_walls

    return armoury_walls(category, plain=True)


def _arrive(canvas, category, amount):
    """Let everything appear on the wall, which stays as it is."""
    if amount >= 1:
        return canvas
    for cells, top, low in zip(canvas.rows, *(iter(_room(category).rows),) * 2):
        for index, (glyph, ink, back, bold) in enumerate(cells):
            cells[index] = glyph, ink and mix(top[index], ink, amount), back and mix(low[index], back, amount), bold
    return canvas


def _gear_card(canvas, row, left, right, item, values, *, room, edge, alpha=1.0, details=None):
    """A gear card. details adds a second line and makes the card taller."""
    canvas.box(row, left, row + (4 if details else 2), right, dim(edge, alpha), clear=False)
    col = right - 1 - sum(text_width(part[0]) for part in values)
    # Long stats shorten the name instead of covering it.
    room = min(room, col - left - 6)
    canvas.spans(row + 1, left + 2, [(item.icon + " ", dim(INK, alpha)), (shorten(item.name, room), dim(mix(INK, tint_of(item), .35), alpha), True)], room + 4)
    canvas.spans(row + 1, col, [(part[0], dim(part[1], alpha), *part[2:]) for part in values])
    if details:
        canvas.spans(row + 3, left + 5, [(part[0], dim(part[1], alpha), *part[2:]) for part in details], right - left - 6)


# ------------------------------------------------------------------ preview

def preview_target(event):
    """Name the control under a zero-based mouse position."""
    x, y = event.get("x", -1) + 1, event.get("y", -1) + 1
    if y == STEP_ROW:
        for name, (start, end) in (("less", LESS), ("more", MORE)):
            if start <= x <= end:
                return name
        if TRACK[0] <= x <= TRACK[1]:
            return "track", (x - TRACK[0]) / (TRACK[1] - TRACK[0])
    if LEFT[0] < x < LEFT[1]:
        if y == ACTION_ROW:
            return "confirm" if x < 38 else "most"
        if y == BACK_ROW:
            return "back"
        if 23 < y < 31:
            return "levels"
    return "list" if RIGHT[0] <= x <= RIGHT[1] and CARD_ROW <= y < CARD_ROW + 3 * PAGE else None


def preview_canvas(rows, category, levels, limit, page, wallet, *, clock=0.0, appear=1.0, typed="",
                   message="", hovered=None, empty="", confirm="Enter", back="B", number=str):
    from Scripts.Screens.inventory_screen import CATEGORY_TITLES

    fragments = category == "Fragments"
    currency, coin, ink = ("magic dust", "✦", BLUE) if fragments else ("gold", "◈", GOLD)
    cost = sum(row.cost for row in rows)
    canvas = Canvas()
    canvas.pixels(1, 1, _room(category))
    draw_title(canvas, 2, 3, f"Upgrade {WORDS[category][0]}", ink, clock=clock, right=124)

    left, right = LEFT
    scene = Pixels(67, 30)
    heat = .12 if not rows else .45 + .5 * clamp((levels - 1) / max(1, limit - 1))
    draw_forge(scene, 33, 27, clock, heat)
    lead = rows[page * PAGE] if rows else None
    sprite, width, height = art.emblem(category, tint_of(lead) if lead else (150, 156, 170))
    lift = math.sin(clock * 1.8) * 1.2
    scene.disc(33, 9 + lift, 12, HOT, .28 if rows else .08, soft=True)
    scene.sprite(sprite, 33 - width / 2, 9 - height / 2 + lift, flash=.18 * heat, flash_color=HOT)
    draw_frame(canvas, scene, room=_room(category))

    if rows:
        added = sum(row.gain for row in rows)
        canvas.center_spans(24, left + 2, right - 2, [(count_label(len(rows), category), INK, True), ("  ·  ", EDGE), (f"+{added} levels in total", MINT, True)])
        canvas.center_spans(25, left + 2, right - 2, [("Up to ", MUTED), (f"+{typed}▏", WHITE, True) if typed else (f"+{levels}", ink, True), (" each, stopping at your level limit", MUTED)])
        for (start, _), sign, name, live in ((LESS, "−", "less", levels > 1), (MORE, "+", "more", levels < limit)):
            tone = WHITE if hovered == name and live else ink if live else FAINT
            canvas.put(STEP_ROW, start, f"[ {sign} ]", tone, live)
        size = TRACK[1] - TRACK[0] + 1
        knob = clamp((levels - 1) / max(1, limit - 1)) * (size - 1)
        for index in range(size):
            canvas.put(STEP_ROW, TRACK[0] + index, "━", mix(dim(ink, .5), ink, index / size) if index <= knob else FAINT)
        canvas.put(STEP_ROW, TRACK[0] + round(knob), "●", WHITE, True)
        substats = sum(row.substats for row in rows)
        if substats:
            canvas.center(27, left + 2, right - 2, f"◇ Unlocks {substats} random substat{'s' if substats != 1 else ''}", MINT)
        short = cost > wallet
        spent = clamp(cost / max(1, wallet))
        for index in range(size):
            part = index / size
            canvas.put(28, TRACK[0] + index, " ", back=(ROSE if short else mix(dim(ink, .7), ink, part)) if part < spent else (38, 41, 50))
        canvas.center_spans(29, left + 2, right - 2, [
            ("Cost ", MUTED), (f"{coin} {number(cost)}", ROSE if short else ink, True), (f" of {number(wallet)} {currency}  ·  ", MUTED),
            (f"{number(cost - wallet)} short" if short else f"{number(wallet - cost)} left", ROSE if short else INK, short)])
        if typed:
            canvas.center(30, left + 2, right - 2, f"{confirm} selects +{typed} levels", INK)
        elif message:
            canvas.center(30, left + 2, right - 2, message, ROSE, True)
        else:
            canvas.center(30, left + 2, right - 2, "Drag the slider or type a number", MUTED)
        glow = .5 + .5 * math.sin(clock * 3.2)
        ready = ink if not short else MUTED
        canvas.spans(ACTION_ROW, left + 3, [(f"{confirm} ", ready, True), (f"Upgrade all {WORDS[category][0]}", mix(ready, WHITE, glow * .6 if not short else 0) if hovered != "confirm" else WHITE, True)], 33)
        canvas.spans(ACTION_ROW, 41, [("[M] ", MINT, True), ("Most you can afford", WHITE if hovered == "most" else INK)], 28)
    else:
        canvas.center(25, left + 2, right - 2, "The forge is resting", INK, True)
        for index, line in enumerate(empty.split("\n")):
            canvas.center(27 + index, left + 2, right - 2, line, MUTED)
        canvas.center(ACTION_ROW, left + 2, right - 2, "Nothing to upgrade here", MUTED)
    canvas.spans(BACK_ROW, left + 2, [(f"[{back}] ", ROSE, True), ("← Back to your " + WORDS[category][0], WHITE if hovered == "back" else ROSE, True)])

    left, right = RIGHT
    title = CATEGORY_TITLES[category].strip()
    if not rows:
        shine = Pixels(49, 40)
        shine.rows = [row[left:left + 49] for row in _room(category).rows[CARD_ROW * 2:CARD_ROW * 2 + 40]]
        shine.disc(24, 20, 17, tint_of(rows[0]) if rows else GREEN, .3, soft=True)
        for index in range(12):
            angle = index * math.tau / 12 + clock * .3
            for step in range(12, 18):
                shine.dot(24 + math.cos(angle) * step, 20 + math.sin(angle) * step, GREEN, .35 * (1 - (step - 12) / 7))
        sprite, width, height = art.emblem(category, (190, 220, 206))
        shine.sprite(sprite, 24 - width / 2, 20 - height / 2)
        canvas.pixels(CARD_ROW + 1, left + 1, shine)
        canvas.box(CARD_ROW, left, 34, right, EDGE, clear=False)
        canvas.center(30, left + 1, right - 1, "✓ All caught up", GREEN, True)
        return _arrive(canvas, category, ease_out(appear))
    pages = math.ceil(len(rows) / PAGE)
    canvas.spans(7, left, [(f"{title} → Page {page + 1}/{pages}", INK, True), (f"  ({len(rows)} ready to upgrade)", MUTED)], 51)
    for slot, item in enumerate(rows[page * PAGE:(page + 1) * PAGE]):
        slide = ease_out(span(appear, slot * .06, .5 + slot * .06))
        start = left + round((1 - slide) * 20)
        if start + 50 > WIDTH:
            continue
        price = f"{coin} {number(item.cost)}"
        _gear_card(canvas, CARD_ROW + slot * 3, start, start + 50, item,
                   [(f"↑{item.before}", MUTED), (" → ", EDGE), (f"{item.before + item.gain}", MINT, True), (f"{price:>11}", ink)],
                   room=22, edge=mix(EDGE, tint_of(item), .35))
    hint(canvas, 35, left, right, (("↑ ↓ + −", "levels"), ("← →", "pages")), ink)
    return _arrive(canvas, category, ease_out(appear))


# ------------------------------------------------------------------ forging

def _icons(rows, category):
    return [art.emblem(category, tint_of(row), small=True)[0] for row in rows[:24]]


def _source(index, page):
    """Pixel position of an item's card in the preview list."""
    slot = index - page * PAGE
    return (82, (CARD_ROW + slot * 3) * 2 - 1) if 0 <= slot < PAGE else (100 + index % 5 * 4, 70 + index % 3 * 3)


def _light(pixels, amount):
    """Fade the hall into the dark, leaving nothing drawn at the very end."""
    if amount < 1:
        cache = {}
        for row in pixels.rows:
            for index, color in enumerate(row):
                if color is None:
                    continue
                lit = cache.get(color)
                if lit is None:
                    lit = cache[color] = mix(PAPER, color, amount)
                row[index] = lit


def _drop_dark(pixels, limit):
    for row in pixels.rows:
        row[:] = [color if color and max(color) > limit else None for color in row]


def _molten(pixels, x, y, size, clock):
    pixels.disc(x, y, 6 + 13 * size, EMBER, .5 * size, soft=True)
    for step in range(5, 0, -1):
        pixels.disc(x, y, size * step * 1.05 + .3 * math.sin(clock * 12), mix(HOT, EMBER, step / 6), .5 + .1 * (5 - step))


def sparks(pixels, x, y, life, count, reach, seed):
    """Hot metal thrown to both sides of the anvil by a blow."""
    rng = random.Random(seed)
    for index in range(count):
        side = -1 if index % 2 else 1
        aim, pace = rng.uniform(.15, 1.45), rng.uniform(reach * .3, reach)
        part = life / rng.uniform(.5, 1)
        if part >= 1:
            continue
        for tail in range(3):
            late = max(0, part - tail * .035)
            pixels.dot(x + side * (5 + math.cos(aim) * pace * late), y - math.sin(aim) * pace * late + 34 * late * late,
                       mix(HOT, (226, 78, 40), part), (1 - part) * (1 - tail * .3))


def gather_canvas(backdrop, rows, category, page, t, clock):
    """Cards let go of their gear, which spirals into the heat above the anvil."""
    canvas = Canvas(backdrop).fade(1 - ease_both(span(t, 0, .24)), PAPER)
    lit = ease_both(span(t, .1, .42))
    pixels = Pixels(WIDTH, 72)
    draw_forge(pixels, CENTER, FLOOR, clock, .5 + .4 * t)
    _light(pixels, lit)
    icons = _icons(rows, category)
    aim_x, aim_y = CENTER, FLOOR - 25
    arrived = 0
    flying = []
    for index, icon in enumerate(icons):
        delay = .1 + .36 * index / len(icons)
        u = span(t, delay, delay + .5)
        arrived += u >= 1
        if not 0 < u < 1:
            continue
        start_x, start_y = _source(index, page)
        base = math.atan2((start_y - aim_y) / .8, start_x - aim_x)
        radius = math.hypot(start_x - aim_x, (start_y - aim_y) / .8)

        def place(part):
            pull = 1 - ease_both(part)
            angle = base + math.tau * 1.15 * part ** 1.6
            return aim_x + math.cos(angle) * radius * pull, aim_y + math.sin(angle) * radius * pull * .8
        for step in range(1, 9):
            x, y = place(max(0, u - step * .022))
            pixels.dot(x, y, mix(tint_of(rows[index]), HOT, step / 9), (1 - step / 9) * .75)
        x, y = place(u)
        flying.append((icon, x, y, u))
    _molten(pixels, aim_x, aim_y, .15 + .75 * arrived / len(icons), clock)
    for icon, x, y, u in flying:
        pixels.sprite(icon, x - 3, y - 3, flash=ease_in(u), flash_color=HOT, alpha=min(1, u * 7))
    if t < .24:
        # While the preview fades, only the bright parts of the hall cover it.
        _drop_dark(pixels, 44)
    canvas.pixels(1, 1, pixels)
    return canvas


def strike_canvas(rows, added, strike, beat, t, clock):
    """One of three hammer blows. The tally climbs with each."""
    pixels = Pixels(WIDTH, 72)
    hit = beat == "hit"
    flash = flare(1 - span(t, 0, .45)) if hit else 0
    draw_forge(pixels, CENTER, FLOOR, clock, .9 + .25 * flash)
    top = FLOOR - 9
    _molten(pixels, CENTER, top - 3, .62 + .16 * strike + .5 * flash, clock)
    if hit:
        angle = 199 - 26 * ease_out(span(t, .2, 1))
    else:
        angle = 173 - 98 * ease_both(t) if strike else 60 + 15 * t
    _hammer(pixels, CENTER + 23, top - 10, angle)
    if hit:
        pixels.disc(CENTER, top - 2, 34, HOT, .75 * flash, soft=True)
        life = span(t, 0, 1)
        sparks(pixels, CENTER, top - 2, life, 46 + strike * 16, 46 + strike * 8, strike * 31 + 5)
        wave = ease_out(life)
        for step in range(110):
            turn = math.tau * step / 110
            pixels.dot(CENTER + math.cos(turn) * (8 + 46 * wave), top + 4 + math.sin(turn) * (2 + 9 * wave), HOT, (1 - life) * .5)
    done = strike + (ease_out(span(t, 0, .4)) if hit else 0)
    if done:
        text = f"+{round(added * done / 3)}"
        _, width = lettering(text)
        pop = overshoot(span(t, 0, .4)) if hit else 1
        y = 12 - round(3 * (pop - 1) * 4) if hit else 12
        draw_letters(pixels, CENTER - width / 2, y, text, (HOT, WHITE), shadow=(20, 14, 16))
    canvas = Canvas()
    canvas.pixels(1, 1, pixels)
    if done:
        canvas.center(12, 1, WIDTH, " levels ", mix(GOLD, WHITE, .4), True)
    return canvas


def recap_slots(count, total):
    """Card positions for one recap page. A short list uses taller cards."""
    height = 5 if total <= TALL else 3
    return [(CARD_ROW + index * height, *RIGHT) for index in range(count)]


def landing(index, count):
    """When a card's gear lands during the bloom, as progress 0..1."""
    return .34 + .36 * index / max(1, count - 1 if count > 1 else 1)


def bloom_canvas(rows, category, recap, t, clock, **details):
    """The finished gear bursts from the light and settles into the recap."""
    shown = rows[:RECAP_PAGE]
    hall = 1 - ease_both(span(t, .1, .5))
    pixels = _room(category).copy()
    top = FLOOR - 12
    if hall > .02:
        # The forge gives way to the room the gear came from.
        forge = Pixels(WIDTH, 72)
        draw_forge(forge, CENTER, FLOOR, clock, 1.1)
        pixels.rows = [[mix(wall, lit, hall) for wall, lit in zip(*pair)] for pair in zip(pixels.rows, forge.rows)]
    glow = 1 - span(t, .02, .5)
    if glow > 0:
        reach = 6 + 60 * ease_out(span(t, 0, .4))
        for index in range(18):
            angle = index * math.tau / 18 + t * 1.2
            for step in range(4, round(reach), 2):
                pixels.dot(CENTER + math.cos(angle) * step, top - 12 + math.sin(angle) * step * .8, HOT, glow * .55 * (1 - step / 70))
        pixels.disc(CENTER, top - 12, 26, WHITE, glow, soft=True)
        for column in range(-7, 8):
            for row in range(top):
                pixels.dot(CENTER + column, row, HOT, glow * (1 - abs(column) / 8) * .7)
    rng = random.Random(12)
    for index in range(70):
        # Slow, swaying embers carry the light upward after the burst.
        life = span(t, rng.uniform(0, .25), rng.uniform(.6, 1))
        aim, pace, sway = rng.uniform(0, math.tau), rng.uniform(16, 62), rng.uniform(0, 6)
        if 0 < life < 1:
            out = ease_out(life)
            pixels.dot(CENTER + math.cos(aim) * pace * out + math.sin(life * 5 + sway) * 2, top - 12 + math.sin(aim) * pace * .5 * out - 14 * life * life,
                       mix(HOT, (240, 130, 70), life), (1 - life) * math.sin(math.pi * min(1, life * 3 + .3)) if life < .3 else 1 - life)
    # Cards cover the light and embers. Only the flying gear passes in front.
    canvas = recap_canvas(rows, category, recap, 0, clock=clock, bloom=t, under=pixels, **details)
    pixels = Pixels(WIDTH, 72)
    for index, (icon, (row, left, _)) in enumerate(zip(_icons(shown, category), recap_slots(len(shown), len(rows)))):
        lands = landing(index, len(shown))
        u = span(t, .06, lands)
        if 0 < u < 1:
            x1, y1 = left + 3, row * 2
            for step in range(5):
                part = ease_both(max(0, u - step * .035))
                x = CENTER + (x1 - CENTER) * part
                y = top - 12 + (y1 - top + 12) * part - math.sin(math.pi * part) * (13 + index % 3 * 4)
                if step:
                    pixels.dot(x, y, mix(tint_of(shown[index]), HOT, .4), .7 - step * .14)
                else:
                    pixels.sprite(icon, x - 3, y - 3, flash=1 - u, flash_color=HOT)
    canvas.pixels(1, 1, pixels)
    return canvas


# ------------------------------------------------------------------ recap

def _workshop(category, item, clock, heat, stops):
    """The hero celebrates beside the finished gear."""
    scene = Pixels(67, 32)
    draw_forge(scene, 45, 29, clock, heat)
    tint = tint_of(item)
    lift = math.sin(clock * 1.8) * 1.2
    for index in range(14):
        angle = index * math.tau / 14 + clock * .3
        for step in range(9, 20):
            scene.dot(45 + math.cos(angle) * step, 10 + lift + math.sin(angle) * step * .8, HOT, .34 * (1 - (step - 9) / 11))
    scene.disc(45, 10 + lift, 13, HOT, .4, soft=True)
    sprite, width, height = art.emblem(category, tint)
    scene.sprite(sprite, 45 - width / 2, 10 - height / 2 + lift, flash=.12 + .1 * math.sin(clock * 2.6), flash_color=HOT)
    hop = abs(math.sin(clock * 3.1)) ** 3 * 2
    scene.rect(1, 30, 16, 1, (14, 12, 16), .6)
    art.draw_hero(scene, 3, 30 - round(hop), stops, clock=clock, hand=(12, 0 + round(math.sin(clock * 6.2))))
    return scene


def recap_canvas(rows, category, recap, page, *, clock=0.0, bloom=None, hovered=False, under=None, stops=((226, 230, 238),), back="B"):
    """What was upgraded. recap holds levels, cost, left, power, substats and number."""
    canvas = Canvas()
    plural = WORDS[category][0]
    fragments = category == "Fragments"
    currency, coin, ink = ("Magic dust", "✦", BLUE) if fragments else ("Gold", "◈", GOLD)
    number = recap["number"]
    under = under or _room(category)
    canvas.pixels(1, 1, under)
    settle = 1 if bloom is None else ease_out(span(bloom, .4, .7))
    counted = 1 if bloom is None else ease_out(span(bloom, .5, 1))
    shown = rows[page * RECAP_PAGE:(page + 1) * RECAP_PAGE]
    pages = math.ceil(len(rows) / RECAP_PAGE)

    if settle > 0:
        left, right = LEFT
        draw_title(canvas, 2, 3, "Upgraded!", ink, clock=clock if bloom is None else None, right=124, alpha=settle)
        draw_frame(canvas, _workshop(category, shown[0], clock, .75, stops), (24, 33), room=under, alpha=settle)
        lines = [("↑", "Levels gained", f"+{round(recap['levels'] * counted):,}", MINT)]
        headline, amount = "Levels gained", recap["levels"]
        if recap["power"]:
            headline, amount = "Attack gained" if category == "Weapons" else "Defense gained", round(recap["power"])
            lines.append(("⚔" if category == "Weapons" else "◇", headline, f"+{number(round(amount * counted))}", MINT))
        elif recap["substats"]:
            headline, amount = "Substats unlocked", recap["substats"]
            lines.append(("◇", headline, f"+{round(amount * counted)}", MINT))
        lines += [(coin, f"{currency} spent", number(round(recap["cost"] * counted)), ink), (coin, f"{currency} left", number(recap["left"]), ink)]
        if recap["power"]:
            best = max(rows, key=lambda row: row.power)
            lines.append(("★", "Biggest boost", f"{shorten(best.name, 26)}  +{number(round(best.power))}", GOLD))
        for index, (icon, label, value, tone) in enumerate(lines):
            _leader(canvas, 25 + (8 - len(lines)) // 2 + index, left + 4, right - 4, icon, label, value, tone, settle)
        canvas.spans(34, left + 2, [(f"[{back}] ", dim(ROSE, settle), True), (f"← Back to your {plural}", dim(WHITE if hovered else ROSE, settle), True)])

        left, right = RIGHT
        canvas.spans(7, left, [(f"{count_label(len(rows), category).capitalize()} upgraded", dim(INK, settle), True),
                               (f" → Page {page + 1}/{pages}" if pages > 1 else "", dim(INK, settle), True)])
        first = CARD_ROW + len(rows) * 5
        if first <= 28:
            # A short list leaves room to celebrate the total.
            _total(canvas, first, 34, left, right, headline, f"+{round(amount * counted)}", ink, settle, under)
        if settle >= 1:
            hint(canvas, 35, left, right, ((("← →", "pages"),) if pages > 1 else ()) + (("⏎", "return"),), ink)

    slots = recap_slots(len(shown), len(rows))
    for index, (item, (row, left, right)) in enumerate(zip(shown, slots)):
        alpha = fill = 1.0
        flare = 0
        if bloom is not None:
            lands = landing(index, len(shown))
            alpha, fill = ease_out(span(bloom, lands - .03, lands + .08)), ease_out(span(bloom, lands, lands + .26))
            flare = 1 - span(bloom, lands, lands + .2)
            if alpha <= 0:
                continue
        level = f"↑{item.before + round(item.gain * fill)}"
        stat = [(f"{item.stat_name} ", MUTED), (item.stat_before, MUTED), (" → ", EDGE), (item.stat_after, MINT, True)]
        edge = mix(mix(EDGE, tint_of(item), .45), WHITE, flare)
        if len(rows) <= TALL and item.rolled:
            # New substats are the news here, so they take the whole second line.
            _gear_card(canvas, row, left, right, item, stat + [(f"{level:>5}", ink, True)], room=24, edge=edge, alpha=alpha, details=_rolled(item.rolled))
        elif len(rows) <= TALL:
            _gear_card(canvas, row, left, right, item, [(level, ink, True)], room=34, edge=edge, alpha=alpha,
                       details=stat + [("  ·  ", EDGE), (f"{item.gain} level{'s' if item.gain != 1 else ''} higher", GREEN)])
        else:
            gems = [("◆", color, True) for color, _, _ in item.rolled] + ([(" ", MUTED)] if item.rolled else [])
            _gear_card(canvas, row, left, right, item, gems + stat + [(f"{level:>5}", ink, True)], room=24, edge=edge, alpha=alpha)
    return canvas


def _rolled(substats):
    """New substats on one line. Three of them need the short names."""
    short = {"Crit Rate": "Crit", "Crit Damage": "Crit DMG"} if len(substats) > 2 else {}
    parts = []
    for color, value, name in substats:
        parts += ([("  ", EDGE)] if parts else []) + [("◆ ", color, True), (value, mix(color, WHITE, .3), True), (" " + short.get(name, name), color)]
    return parts


def _total(canvas, top, bottom, left, right, title, text, ink, alpha, room):
    canvas.box(top, left, bottom, right, dim(mix(EDGE, ink, .4), alpha), title, dim(ink, alpha), clear=False)
    space, height = right - left - 1, (bottom - top - 1) * 2
    pixels = Pixels(space, height)
    pixels.rows = [row[left:left + space] for row in room.rows[top * 2:top * 2 + height]]
    middle, reach = height // 2, lettering(text)[1] / 2 + 3
    for index in range(16):
        angle = index * math.tau / 16
        for step in range(5, 26):
            # Rays stop short of the number so it stays easy to read.
            x, y = math.cos(angle) * step, math.sin(angle) * step * .7
            if abs(x) > reach or abs(y) > 5:
                pixels.dot(space / 2 + x, middle + y, ink, alpha * .45 * (1 - step / 30))
    pixels.disc(space / 2, middle, 20, ink, .3 * alpha, soft=True)
    draw_shaded(pixels, (space - lettering(text)[1]) // 2, middle - 4, text, ink, alpha=alpha)
    canvas.pixels(top + 1, left + 1, pixels)


def _leader(canvas, row, left, right, icon, label, value, ink, alpha):
    """A house-style line: label, dotted leader, value."""
    col = canvas.spans(row, left, [(icon + " ", dim(ink, alpha)), (label, dim(INK, alpha))])
    start = right - text_width(value) + 1
    canvas.put(row, col, "." * max(0, start - col), dim(FAINT, alpha))
    canvas.put(row, start, value, dim(ink, alpha), True)


def recap_target(event):
    return LEFT[0] < event.get("x", -1) + 1 < LEFT[1] and event.get("y", -1) + 1 == 34


def salvage_storm(category, facts, t, backdrop=None):
    """Spiral gear into the forge, then send hot fragments into two reward streams."""
    from Scripts.Screens.armoury import gear_sprite

    gear = facts["batch"]
    pixels = Pixels(WIDTH, 72)
    impact = t - 1.2
    flash = max(0, 1 - abs(impact) * 3)
    draw_forge(pixels, CENTER, FLOOR, t, .55 + .65 * flash)
    y = FLOOR - 12
    if impact < 0:
        for i, item in enumerate(gear[:18]):
            part = ease_both(span(t, i * .023, .85 + .34 * i / min(18, len(gear))))
            angle = i * 2.4 + part * 3.5
            x = CENTER + math.cos(angle) * 52 * (1 - part)
            h = y + (math.sin(angle) * 19 - 24) * (1 - part)
            sprite, w, height = gear_sprite(item, category, BLUE if category == "Fragments" else tint_of(item))
            pixels.sprite(sprite, x - w / 2, h - height / 2, flash=part**3, flash_color=HOT)
    else:
        life = span(impact, 0, 1.25)
        sparks(pixels, CENTER, y, life, 108, 65, 75)
        for i in range(144):
            flight = span(impact, 0, 1 + .65 * (i % 13) / 12)
            if flight >= 1:
                continue
            paid = facts["gold"] and i % 2
            arc = math.sin(math.pi * flight)
            offset = (-20 if paid else 20) if facts["gold"] else 0
            x = CENTER + math.cos(i * 2.4) * 56 * arc + offset * flight
            h = y - (12 + i % 33) * arc - 25 * flight
            pixels.dot(x, h, mix(HOT, GOLD if paid else BLUE, flight))
    _molten(pixels, CENTER, y, .5 + flash, t)
    if impact < .65:
        retreat = ease_both(span(impact, .09, .65))
        _hammer(pixels, CENTER + 23 + 56 * retreat, y - 7, 65 + 134 * ease_both(span(t, .88, 1.2)) - 90 * retreat)
    pixels.disc(CENTER, y, 44, HOT, flash * .8, soft=True)
    # Open the full workshop out from the hearth, leaving the cabinet
    # visible until the sweep of hot metal reaches it.
    if t < .38 and backdrop is not None:
        canvas = Canvas(backdrop)
        radius = 106 * ease_both(t / .38)
        for row, cells in enumerate(pixels.rows):
            for col in range(WIDTH):
                distance = math.hypot(col - 36, row - 28)
                if distance > radius:
                    cells[col] = None
                elif radius - distance < 3:
                    cells[col] = mix(cells[col], HOT, .65 * (1 - (radius - distance) / 3))
    else:
        canvas = Canvas()
    if impact > .42:
        from Scripts.Screens.victory_scene import _amount
        count = ease_both(span(impact, .42, 1.65))
        reveal = ease_out(span(impact, .42, .78))
        fade_title(pixels, 3, 1, "Salvaged!", GOLD, reveal, right=WIDTH)
        rewards = [(CENTER, "dust", BLUE)] if not facts["gold"] else [
            (CENTER - 20, "gold", GOLD), (CENTER + 20, "dust", BLUE)]
        for x, name, color in rewards:
            value = _amount(round(facts[name] * count), facts[name], 36, facts["number"])
            pixels.disc(x, 26, 18, color, .24 * reveal, soft=True)
            draw_shaded(pixels, x - lettering(value)[1] // 2, 22, value, color, alpha=reveal)
    canvas.pixels(1, 1, pixels)
    if impact > .6:
        canvas.center(9, 1, WIDTH, count_label(len(gear), category), INK, True)
        for x, name, color in rewards:
            label = "◈ Gold" if name == "gold" else "✦ Magic dust"
            canvas.center(11, x - 17, x + 17, label, color, True)
    return canvas
