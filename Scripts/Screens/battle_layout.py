"""Battle screens as 126x36 canvases: preparation, combat, choices and defeat.

Each ``*_canvas`` function draws one moment and has no side effects. The
``*_frame`` functions return the same picture as terminal text.
"""
from functools import lru_cache
import math
from textwrap import wrap

from Scripts.Classes.duel import BEAT_GUARD, DuelState
from Scripts.Classes.fight import fight_of, forecast, meets_beat, on_beat, title as called
from Scripts.Classes.roster import class_of
from Scripts.battle import incoming_damage
from Scripts.encounters import CONDITIONS, plan_of
from Scripts.journeys import journey_of
from Scripts.Screens import battle_motion as motion
from Scripts.Screens import duel_art as art
from Scripts.Screens.canvas import (
    BLUE, EDGE, FAINT, GOLD, GREEN, HEIGHT, INK, MINT, MUTED, PEACH, ROSE, VIOLET, WIDTH, Canvas, Pixels, caption, clamp, dim, draw_title,
    ease_out, gradient_bar, high_contrast, hint, lay, mix, overshoot, readable, shorten, span, text_width,
)
from Scripts.Settings.key_labels import settings_key_label
from Scripts.player_colors import color_stops

SCENE = (3, 71)
LIST = (74, 124)
OPPONENT_ROW = 7
# Where both sides stand in the full picture behind the preparation, in pixels.
GROUND, FEET = 40, 41
PANE, DULL = (13, 14, 24), (84, 90, 106)
MODE_ROW, MODE_COLUMNS, MODE_WIDTH = 29, (0, 17, 34), 17
START_ROW = 32
BACK_ROW = 34
# The way to the pause menu, above the last column of commands.
PAUSE, PAUSE_ROWS = (112, 125), (28,)
COMMAND_ROW, COMMAND_COLUMNS, COMMAND_WIDTH = 29, (3, 44, 85), 40
REWARD_ROW, REWARD_HEIGHT = 8, 21
CAMP_ROW = 24
WHITE = (255, 255, 255)
RED = (232, 96, 96)
PLAN_INKS = {"strike": INK, "heavy": PEACH, "counter": VIOLET, "mend": GREEN, "brew": GREEN, "guard": BLUE, "drain": ROSE, "staggered": GOLD, "bubble": BLUE, "mirror": VIOLET}
# Left and right edge of every foe's plate, by how many there are.
PLATES = {1: ((69, 124),), 2: ((69, 95), (98, 124)), 3: ((69, 85), (88, 104), (107, 124))}
HERO_PLATE = (3, 58)
SOFT = (174, 180, 194)
BRIBE = (3, 34)


def normal_rows():
    # use normal-width terminal rows.
    return ''.join(f'\x1b[{row};1H\x1b#5' for row in range(1, 37)) + "\x1b[0m"


def _number(value):
    return f"{value:,.0f}" if isinstance(value, (int, float)) else str(value)


def _point(event):
    return event.get("x", -1) + 1, event.get("y", -1) + 1


def _within(event, top, left, width, height=3):
    x, y = _point(event)
    return left <= x < left + width and top <= y < top + height


def _plural(count, word):
    return f"{count} {word}" + ("" if count == 1 else "s")


def _button(canvas, row, left, right, parts, ink, *, focused=False, enabled=True, clear=True):
    edge = WHITE if focused and enabled else ink if enabled else FAINT
    canvas.box(row, left, row + 2, right, edge, clear=clear)
    if not enabled:
        parts = [(part[0], MUTED) for part in parts]
    canvas.center_spans(row + 1, left + 1, right - 1, parts)


# ------------------------------------------------------------------ preparation

def danger(player, enemy):
    """Compare how long both sides last, using the real damage formulas."""
    foes = fight_of(enemy).foes
    reach = 1 if len(foes) == 1 else .85  # ultimates hit a whole group
    strikes = math.ceil(sum(foe.hp / max(1, round(DuelState(player).damage(player, foe, "attack"))) for foe in foes) * reach)
    # A group hits less and less often as it shrinks.
    hits = math.ceil(player.total_hp / (sum(incoming_damage(player, foe) for foe in foes) * (.35 + .65 / len(foes))))
    pace = max(getattr(foe, "speed", 100) for foe in foes) / max(1, getattr(player, "speed", 100))
    pressure = strikes * pace / max(1, hits)
    levels = ((.25, "Easy", GREEN), (.5, "Fair", MINT), (.8, "Tough", GOLD), (1.15, "Risky", PEACH))
    for index, (limit, label, color) in enumerate(levels):
        if pressure < limit:
            return index + 1, label, color, strikes, hits
    return 5, "Deadly", ROSE, strikes, hits


def preparation_target(event, count):
    """Return ('enemy', index), ('mode', 0 to 2), ('start', 0), ('back', 0) or None."""
    x, y = _point(event)
    if LIST[0] <= x <= LIST[1]:
        if OPPONENT_ROW <= y < OPPONENT_ROW + 3 * count:
            return "enemy", (y - OPPONENT_ROW) // 3
        if MODE_ROW <= y < MODE_ROW + 3:
            return "mode", min(2, (x - LIST[0]) // MODE_WIDTH)
        if START_ROW <= y < START_ROW + 3:
            return "start", 0
    if SCENE[0] <= x <= SCENE[1] and y == BACK_ROW:
        return "back", 0
    return None


def _versus(canvas, row, label, mine, theirs, tint, suffix=""):
    """A bar that grows from the middle toward the stronger side."""
    center, width = 37, 17
    peak = max(1, mine, theirs)
    canvas.center(row, center - 5, center + 5, label, INK, True)
    left, right = round(width * mine / peak), round(width * theirs / peak)
    for index in range(width):
        canvas.put(row, center - 7 - index, "━", mix(dim(MINT, .55), MINT, index / width) if index < left else DULL)
        canvas.put(row, center + 7 + index, "━", mix(dim(tint, .55), tint, index / width) if index < right else DULL)
    canvas.right(row, center - 8 - width, _number(mine) + suffix, MINT if mine >= theirs else SOFT, mine >= theirs)
    canvas.put(row, center + 8 + width, _number(theirs) + suffix, tint if theirs >= mine else SOFT, theirs >= mine)


MODE_LINES = {
    "single": ("One fight at full health.", "Your rewards are safe the moment you win."),
    "group": ("Several foes at once. Ultimates reach them all.", "Tab or a click picks who you hit."),
    "expedition": ("3–5 fights in a row. Your health carries over between them.", "Leave from camp to keep your loot, or risk it for more."),
}


@lru_cache(maxsize=8192)
def _tinted(upper, lower, tone, amount):
    return mix(mix(upper, lower, .5), tone, amount)


def _pane(scene, top, left, bottom, right, tone=PANE, amount=.54):
    """Darken the picture behind these cells, so words can rest on it and it still shows through.

    Both halves of a cell get one color, because a letter has only one behind it.
    """
    first, last = max(0, left - 1), min(scene.width, right)
    for y in range((top - 1) * 2, bottom * 2, 2):
        upper, lower = scene.rows[y], scene.rows[y + 1]
        upper[first:last] = lower[first:last] = [_tinted(a, b, tone, amount) for a, b in zip(upper[first:last], lower[first:last])]


def _line_up(scene, fight, shift, clock):
    """Everyone the hero is about to meet, the leader in front."""
    foes = fight.foes
    if len(foes) == 1:
        width = art.foe(foes[0].name)[1]
        art.draw_portrait(scene, foes[0].name, min(44 - width // 2 + 2, 65 - width) + shift, FEET, clock=clock)
        return
    widths = [art.foe(foe.name)[1] for foe in foes]
    left, room = 17, 48
    step = min(widths[0] - 3, (room - widths[-1]) / (len(foes) - 1))
    for index in reversed(range(len(foes))):
        x = left + (step * index if index else 0) + (max(0, room - widths[0]) * (len(foes) - 1 - index) * .04)
        art.draw_portrait(scene, foes[index].name, round(x) + shift, FEET - (2 if index % 2 else 0), clock=clock + index, light=1 if not index else .86)


def preparation_canvas(player, enemies, difficulty, back_key, selected=0, mode="single", *,
                       clock=0.0, appear=1.0, previous=None, change=1.0, hovered=None):
    chosen = enemies[selected]
    fight = fight_of(chosen)
    tint = art.accent(chosen.name)
    canvas = Canvas()
    left, right = SCENE
    red_edge = lambda row: mix(EDGE, RED, span(row, 28, 35))
    if previous is not None and change < 1:
        old, new = enemies[previous], chosen
    else:
        old, new = None, chosen
    scene = art.backdrop(new.name, WIDTH, HEIGHT * 2, GROUND).copy()
    if old is not None:
        # The next foe brings its homeland along from the right.
        edge = round(WIDTH * (1 - ease_out(change)))
        for row, before in zip(scene.rows, art.backdrop(old.name, WIDTH, HEIGHT * 2, GROUND).rows):
            row[:edge] = before[:edge]
    art.draw_weather(scene, getattr(new, "condition", "Clear skies"), clock, GROUND - 2)
    for foe, shift in ((old, 3 + 60 * ease_out(change)), (new, 3 + (60 * (1 - ease_out(change)) if old else 60 * (1 - ease_out(appear))))):
        if foe is not None:
            _line_up(scene, fight_of(foe), shift, clock)
    breath = 1 if math.sin(clock * 2.4 + 1) > .5 else 0
    x = 5 - 34 * (1 - ease_out(appear))
    hero = class_of(player)
    hand = art.draw_hero(scene, x, FEET, color_stops(player), clock=clock, hand=(12, 13 + breath), kind=hero.key)
    art.draw_weapon(scene, *hand, 74, hero.arms)
    _pane(scene, 22, left, 35, right)
    slides = [LIST[0] + round((1 - ease_out(span(appear, index * .07, .5 + index * .07))) * 30) for index in range(len(enemies))]
    for index, col in enumerate(slides):
        row = OPPONENT_ROW + index * 3
        _pane(scene, row, col, row + 2, LIST[1] + col - LIST[0], mix(PANE, art.accent(enemies[index].name), .16 if index == selected else 0), .52)
    for start in MODE_COLUMNS:
        _pane(scene, MODE_ROW, LIST[0] + start, MODE_ROW + 2, LIST[0] + start + MODE_WIDTH - 1)
    _pane(scene, START_ROW, LIST[0], START_ROW + 2, LIST[1])
    canvas.pixels(1, 1, scene)
    draw_title(canvas, 2, SCENE[0], "Arena", GOLD, clock=clock, right=SCENE[1])
    canvas.box(22, left, 35, right, red_edge, dividers=(29, 33), clear=False)

    canvas.put(23, left + 2, shorten(player.name, 26), MINT, True)
    canvas.right(23, right - 2, fight.name, tint, True)
    canvas.center(23, left + 2, right - 2, f"Lv {player.level}  vs  Lv {chosen.level}", SOFT)
    _versus(canvas, 24, "♥ Health", player.total_hp, fight.total("hp"), tint)
    _versus(canvas, 25, "⚔ Attack", player.total_dmg, fight.total("attack"), tint)
    _versus(canvas, 26, "◇ Defense", player.total_def, chosen.defense, tint, "%")
    _versus(canvas, 27, "➟ Speed", getattr(player, "speed", 100), getattr(chosen, "speed", 100), tint)
    level, label, color, strikes, hits = danger(player, chosen)
    canvas.center_spans(28, left + 2, right - 2, [
        (label, color, True), (f" · you need about {_plural(strikes, 'strike')} · it needs about {_plural(hits, 'hit')}", SOFT)])

    canvas.center_spans(30, left + 2, right - 2, [
        ("Victory  ", SOFT), (f"✦ {_number(fight.total('xp_reward'))} XP", BLUE, True), ("  ·  ", EDGE),
        (f"◈ {_number(fight.total('gold_reward'))} gold", GOLD, True), ("  ·  ", EDGE), ("◇ your pick of 3 rewards", VIOLET, True)])
    lines = MODE_LINES[mode]
    for index, line in enumerate(lines):
        canvas.center(31 + index, left + 2, right - 2, line, INK if index == 0 else SOFT)
    hover_back = hovered == ("back", 0)
    canvas.spans(BACK_ROW, left + 2, [(f"[{settings_key_label(back_key)}] ", ROSE, True), ("← Back to the village", WHITE if hover_back else ROSE, True)])

    left, right = LIST
    lay(canvas, 4, left, [("Battle preparation", INK, True)])
    lay(canvas, 5, left, [(f"{difficulty} difficulty", GOLD, True), ("  ·  ↑ ↓ choose · [E] change mode", INK)])
    for index, enemy in enumerate(enemies):
        slide = ease_out(span(appear, index * .07, .5 + index * .07))
        col, ink = slides[index], art.accent(enemy.name)
        row = OPPONENT_ROW + index * 3
        active, hover = index == selected, hovered == ("enemy", index)
        edge = ink if active else mix(EDGE, ink, .45) if hover else EDGE
        if col + 50 > 126:
            canvas.put(row + 1, col, f"[{index + 1}] {fight_of(enemy).name}", dim(ink, .5 * slide), limit=127 - col)
            continue
        canvas.box(row, col, row + 2, right + col - left, edge, clear=False)
        glow = .5 + .5 * math.sin(clock * 3) if active else 0
        name_ink = mix(ink, WHITE, .3 * glow) if active else mix(ink, SOFT, .3)
        canvas.spans(row + 1, col + 2, [(f"[{index + 1}] ", ink if active else SOFT, active), ("→ " if active else "› ", WHITE if active else EDGE),
                                        (fight_of(enemy).name, name_ink, active)], 32)
        level, label, color, *_ = danger(player, enemy)
        canvas.spans(row + 1, col + 34, [(f"{label:>7} ", color if active else dim(color, .62)),
                                         ("◆" * level, color if active else dim(color, .62)), ("◇" * (5 - level), DULL)], 14)

    inks = {"single": BLUE, "group": VIOLET, "expedition": GOLD}
    for index, (name, label) in enumerate((("single", "⚔ Single"), ("group", "⚑ Group"), ("expedition", "▲ Expedition"))):
        start, ink, on = left + MODE_COLUMNS[index], inks[name], name == mode
        hover = hovered == ("mode", index)
        canvas.box(MODE_ROW, start, MODE_ROW + 2, start + MODE_WIDTH - 1, ink if on else WHITE if hover else EDGE, clear=False)
        canvas.center(MODE_ROW + 1, start + 1, start + MODE_WIDTH - 2, label, ink if on else SOFT, on)
    pulse = .5 + .5 * math.sin(clock * 3.2)
    ink = inks[mode]
    label = f"Set out against the {chosen.name}" if mode == "expedition" else f"Fight the {fight.name}"
    _button(canvas, START_ROW, left, right, [("⏎ ", ink, True), (label, mix(ink, WHITE, .5 * pulse), True)], mix(dim(ink, .7), ink, pulse),
            focused=hovered == ("start", 0), clear=False)
    return canvas if appear >= 1 else canvas.fade(.25 + .75 * ease_out(appear))


def preparation_frame(*args, **kwargs):
    return preparation_canvas(*args, **kwargs).paint()


# ------------------------------------------------------------------ combat

def command_target(event):
    """Map zero-based mouse coordinates to a command. 6 is the small pause entry, 7 the bribe on the other side."""
    x, y = _point(event)
    if y in PAUSE_ROWS and BRIBE[0] <= x <= BRIBE[1]:
        return 7
    if y in PAUSE_ROWS and PAUSE[0] <= x <= PAUSE[1]:
        return 6
    for index, left in enumerate(COMMAND_COLUMNS):
        if left <= x < left + COMMAND_WIDTH and COMMAND_ROW <= y < COMMAND_ROW + 8:
            return (y - COMMAND_ROW) // 4 * 3 + index
    return None


def foe_target(event, fight):
    """The foe under the mouse, on its plate or in the arena."""
    x, y = _point(event)
    if 1 <= y <= 4:
        spots = PLATES[min(3, len(fight.foes))]
    elif 7 <= y <= 26:
        names = [foe.name for foe in fight.foes]
        spots = [(left + 4, left + 3 + art.foe(name)[1]) for left, name in zip(motion.places(names), names)]
    else:
        return None
    return next((foe for foe, (left, right) in zip(fight.foes, spots) if left <= x <= right and foe.hp > 0), None)


def _pips(filled, total, on="●", off="○"):
    return on * filled + off * (total - filled)


def command_cards(player, enemy, keys, state, run=None):
    """Describe every command: label, right-hand value, detail, accent and availability."""
    hero = state.hero

    def damage(move):
        amount = state.damage(player, enemy, move)
        if hero.key == "ranger" and move == "ult":
            amount *= state.arrows / 5
        return f"~{_number(round(amount))}"

    def name(move, icon):
        return f"{hero.icon if move == 'attack' else icon} {hero.moves[move].name}"
    armed = "Armed for your next move" + (" + Brace" if hero.key == "warrior" and state.block else "")
    potions = journey_of(run).potions_for(player)
    hurt = player.hp < player.total_hp
    free = getattr(player, "duel_turn", 1) >= getattr(player, "next_free_drink", 1) or bool(state.boons and state.boons.best("snack"))
    values = {
        "attack": (name("attack", ""), damage("attack"), hero.moves["attack"].ready, PEACH, state.available("attack")),
        "skill": (name("skill", "◇"), damage("skill"),
                  f"Ready in {_plural(state.cooldown, 'turn')}  {_pips(max(0, state.rest - state.cooldown), state.rest)}" if state.cooldown
                  else hero.moves["skill"].ready, BLUE, state.available("skill")),
        "ult": (name("ult", "✦"), damage("ult"), f"{_pips(state.ultimate, state.full)}  "
                + ("Fully charged!" if state.ultimate >= state.full else f"{state.ultimate}/{state.full} charge"), GOLD, state.available("ult")),
        "empower": (f"▲ {hero.power}", "Critical" if hero.key == "ranger" else f"+{_number(state.boost)}%", armed if state.armed
                    else f"{_pips(state.resolve, state.limit, *hero.pips)}  {state.resolve}/{state.limit} {hero.resource}", VIOLET, state.available("empower")),
        "heal": (f"✚ Drink ×{potions}", "Free" if free else "Ends turn",
                 "Pouch empty" if not potions else "Health full" if not hurt else "Heals you and keeps your turn" if free else "Heals, but slows you by 15%",
                 GREEN, bool(potions and hurt)),
        "guard": ("◇ Guard", f"-{BEAT_GUARD if on_beat(enemy) else 65 if getattr(enemy, 'condition', '') == 'Crosswind' else 50}%", "Softens the next hit, builds power", MINT, state.available("guard")),
    }
    for action, card in values.items():
        if action != "heal" and state.forbidden(action):
            values[action] = (*card[:2], "You swore not to", *card[3:])
    return [(settings_key_label(binding), *values[action]) for action, binding in keys.items() if action in values]


def _health_bar(pixels, left, right, shown, ghost, maximum, tint, pulse, mirrored=False):
    """A slanted bar in the scene, one row high. Mirrored bars empty away from the middle."""
    width, strong = right - left, high_contrast()
    fraction, trail = clamp(shown / max(1, maximum)), clamp(ghost / max(1, maximum))
    color = tint if fraction > .5 else GOLD if fraction > .25 else mix(ROSE, WHITE, .35 * pulse)
    if strong:
        color = readable(color, (0, 0, 0))
    for line in (0, 1):
        start = left - 1 + (1 - line if not mirrored else line)
        for index in range(width):
            place = width - 1 - index if mirrored else index
            part, late = clamp(fraction * width - place), clamp(trail * width - place)
            tone = (8, 9, 14) if strong else (30, 33, 44) if line else (20, 22, 31)
            tone = mix(tone, mix(ROSE, WHITE, .45), late)
            full = color if strong else mix(dim(color, .72), mix(color, WHITE, .22 if not line else 0), .35 + .65 * place / width)
            if line and not strong:
                full = dim(full, .74)
            tone = mix(tone, full, part)
            if not strong and width > 30 and place and place % (width / 4) < 1:
                tone = dim(tone, .72)
            pixels.dot(start + index, 2 + line, tone)


def _plate(canvas, limits, actor, maximum, tint, display, shown, chips, stats, active, clock, mirrored=False):
    """Name, health, numbers and conditions of one fighter, straight on the sky."""
    left, right = limits
    glow = .5 + .5 * math.sin(clock * 4) if active else 0
    value = f"{_number(max(0, round(shown)))} / {_number(maximum)}"
    level = f"Lv {actor.level}"
    room = right - left - text_width(value) - text_width(level) - 6
    name = [(shorten(called(actor), room), mix(tint, WHITE, .5 * glow), True), (f"  {level}", SOFT)]
    health = [("♥ ", tint if shown > maximum / 2 else GOLD if shown > maximum / 4 else ROSE, True), (value, INK, True)] if display != "Bar" else []
    marks = [part for text, ink in chips for part in ((text, ink, True), ("  ", INK))]
    if mirrored:
        name, stats = [(f"{level}  ", SOFT), name[0]], marks + stats
    else:
        stats = stats + marks
    size = lambda parts: sum(text_width(part[0]) for part in parts)
    while size(stats) > right - left:
        stats = stats[2:] if mirrored else stats[:-2]
    for row, parts, end in ((1, name, mirrored), (1, health, not mirrored), (3, stats, mirrored)):
        if parts:
            lay(canvas, row, right - size(parts) + 1 if end else left, parts)


def _plan_words(player, foe, short=False, beat=False):
    """(icon and name, damage it would do, color) of a foe's next move."""
    plan = plan_of(foe)
    amount = f"~{_number(incoming_damage(player, foe, beat))}" if plan.hits and not short else ""
    return f"{plan.icon} {plan.name}", amount, PLAN_INKS.get(getattr(foe, "intent", "strike"), INK)


def _ailments(foe, marks, short=False):
    """(text, color) for everything a foe suffers from."""
    found = []
    if getattr(foe, "guarding", False):
        found.append(("◇ Guarding", BLUE, "◇"))
    if marks.poison:
        found.append((f"Poison · {marks.poison}", GREEN, "●"))
    if marks.burns:
        found.append((f"Burning ×{marks.burns}", PEACH, "▲"))
    if marks.oil:
        found.append((f"Burning oil · {marks.oil}", PEACH, "▲"))
    if marks.weakened:
        found.append((f"Weakened · {marks.weakened}", GOLD, "▼"))
    if marks.bleeding:
        found.append((f"Bleeding ×{len(marks.bleeding)}", ROSE, "♦"))
    if marks.dizzy:
        found.append((f"Dizzy ×{marks.dizzy}", VIOLET, "✶"))
    return [(icon if short else text, ink) for text, ink, icon in found]


def _small_plate(canvas, left, right, foe, shown, marks, plan, chosen, active, clock):
    """One foe of a group: name, health and next move in a narrow column."""
    tint, inner = art.accent(foe.name), right - left - 1
    beaten = foe.hp <= 0 and shown <= 0
    glow = .5 + .5 * math.sin(clock * 4)
    chosen = chosen and not beaten
    name = shorten(called(foe), inner - 2 * chosen)
    lay(canvas, 1, left, [("▸ ", WHITE, True)] * chosen + [(name, MUTED if beaten else mix(tint, WHITE, .5 * glow if active else .55 if chosen else 0), not beaten)])
    if beaten:
        lay(canvas, 3, left, [("Defeated", MUTED)])
        return
    lay(canvas, 3, left, [(_number(max(0, round(shown))), INK, True)])
    signs = _ailments(foe, marks, short=True)
    if signs:
        lay(canvas, 3, right - 2 * len(signs) + 1, [part for icon, ink in signs for part in ((icon, ink, True), (" ", INK))])
    lay(canvas, 4, left, [(plan[0], plan[2], True)])


def _plan_bubbles(canvas, fight, player, clock, top):
    """Say above every foe what it is about to do."""
    lefts = motion.places([foe.name for foe in fight.foes])
    for index, (foe, left) in enumerate(zip(fight.foes, lefts)):
        if foe.hp <= 0:
            continue
        _, width, height, *_ = art.foe(foe.name)
        text, amount, ink = _plan_words(player, foe, short=fight.crowded, beat=meets_beat(player, foe, getattr(player, "duel_state", None)))
        lift = 6 if foe.name == "Dragon" and getattr(foe, "phase", None) else 0
        row = max(7, top // 2 + (motion.FEET - height - lift) // 2)
        middle = left + 4 + width // 2
        if fight.crowded and row > 7 and index % 2 and width < 18:
            row -= 1
        glow = .5 + .5 * math.sin(clock * 3 + index)
        parts = [(f" {text} ", mix(ink, WHITE, .3 * glow), True)] + ([(f"{amount} ", MUTED)] if amount else [])
        size = sum(text_width(part[0]) for part in parts)
        start = max(4, min(123 - size, middle - size // 2))
        for part in parts:
            start = canvas.put(row, start, *part[:2], len(part) > 2, back=(24, 25, 34))


def combat_canvas(player, enemy, settings, attack_key, player_turn, history=(), expedition=None, bindings=None, *,
                  clock=0.0, shot=None, view=None, focus=None, banner=0.0, heading=""):
    keys = bindings or dict(attack=attack_key, skill="s", ult="w", empower="e", heal="h", guard="g", forfeit="f")
    fight = fight_of(enemy)
    # Whoever acts right now. On the hero's turn that is the foe being aimed at.
    acting = enemy if player_turn else (shot.who if shot is not None and shot.who is not None else fight.actor) or enemy
    state = getattr(player, "duel_state", None) or DuelState(player)
    canvas = Canvas()
    tint = art.accent(enemy.name)
    view = view or {}
    hero_hp = view.get("hero", player.hp)
    seen = lambda foe: (view.get(id(foe), foe.hp), view.get((id(foe), "ghost"), view.get(id(foe), foe.hp)))
    detailed = settings.battle_details == "Detailed"

    def stats(actor, attack, defense):
        speed = getattr(actor, "speed", 100)
        return [("⚔ ", PEACH), (_number(attack), INK), (" ◇ ", BLUE), (f"{_number(defense)}%", INK),
                (" ➟ ", MINT), (f"{_number(speed)}  ", INK)] if detailed else []
    chips = []
    if state.guarding:
        chips.append(("◇ Guard", MINT))
    if state.armed:
        chips.append(("▲ Armed", VIOLET))
    if state.braced:
        chips.append(({"warrior": "◇ Brace", "ranger": "➶ Sidestep"}.get(state.kind, "✹ Blessed"), BLUE))
    if state.ward:
        chips.append((f"✧ Ward {_number(state.ward)}", VIOLET))
    if state.boons and state.boons.shield:
        chips.append((f"◇ Shield {_number(state.boons.shield)}", GREEN))
    if state.tent:
        chips.append((f"◇ Tent {_number(state.tent)}", GREEN))
    if getattr(player, "potion_slow", 0):
        chips.append((f"Slowed · {player.potion_slow}", GOLD))
    logged, short = getattr(settings, "battle_log", True), getattr(settings, "battle_short_action_log", False)
    top = motion.TOP if logged else motion.LOW_TOP
    scene = motion.draw_arena(player, enemy, clock, shot, top=top, state=state)
    pulse = .5 + .5 * math.sin(clock * 4)
    plates = PLATES[min(3, len(fight.foes))]
    if settings.player_health_display != "Number":
        _health_bar(scene, *HERO_PLATE, hero_hp, view.get(("hero", "ghost"), hero_hp), player.total_hp, MINT, pulse)
    for foe, limits in zip(fight.foes, plates):
        if fight.crowded or settings.battle_health_display != "Number":
            _health_bar(scene, *limits, *seen(foe), foe.max_hp, art.accent(foe.name), pulse, mirrored=not fight.crowded)
    canvas.pixels(1, 1, scene)

    _plate(canvas, HERO_PLATE, player, player.total_hp, MINT, settings.player_health_display, hero_hp, chips,
           stats(player, getattr(player, "total_dmg", 0), getattr(player, "total_def", 0)), player_turn, clock)
    if fight.crowded:
        for foe, limits in zip(fight.foes, plates):
            _small_plate(canvas, *limits, foe, seen(foe)[0], state.marks_of(foe), _plan_words(player, foe, short=True), foe is enemy, not player_turn and foe is acting, clock)
    else:
        _plate(canvas, plates[0], enemy, enemy.max_hp, tint, settings.battle_health_display, seen(enemy)[0], _ailments(enemy, state.marks_of(enemy)),
               stats(enemy, enemy.attack, getattr(enemy, "defense", 0)), not player_turn, clock, mirrored=True)
        if enemy.hp > 0:
            words, amount, ink = _plan_words(player, enemy, beat=meets_beat(player, enemy, state))
            parts = [("Next  ", SOFT), (words, ink, True), (f"  {amount}" if amount else "", SOFT)]
            lay(canvas, 4, plates[0][1] + 1 - sum(text_width(part[0]) for part in parts), parts)
    caption(canvas, 1, [(expedition.word if expedition else "vs", SOFT)], 60, 67)
    caption(canvas, 2, [(expedition.counted() if expedition else "⚔", GOLD, True)], 60, 67)

    owner = called(acting)
    turn = ("Your turn", MINT) if player_turn else (f"{owner}’{'' if owner.endswith('s') else 's'} turn", art.accent(acting.name))
    order = [(turn[0], mix(turn[1], WHITE, .4 * pulse), True)]
    if fight.beat is not None and fight.beat.now:
        order.append(("  ◉ On the beat", mix(GOLD, WHITE, .5 * pulse), True))
    order.append(("   then  ", SOFT))
    coming = 5 if fight.crowded or fight.beat is not None else 6
    drums = fight.beat.ahead(fight.alive, coming) if fight.beat is not None else [False] * coming
    for index, foe in enumerate(forecast(player, fight.alive or [enemy], state, coming)):
        ink = mix(art.accent(foe.name) if foe else MINT, SOFT, min(.5, index * .1))
        if index:
            order.append((" › ", MUTED))
        if drums[index]:
            order.append(("◉ ", GOLD, True))
        order.append((called(foe) if foe else "You", ink, index == 0))
    caption(canvas, 5, order)
    condition = getattr(enemy, "condition", "Clear skies")
    speech = journey_of(expedition).speech
    if speech:
        caption(canvas, 6, [(f"“{speech}”", art.accent(enemy.name))])
    elif condition in CONDITIONS and condition != "Clear skies":
        caption(canvas, 6, [(f"{condition}: {CONDITIONS[condition]}", SOFT)])
    if fight.ground is not None:
        words = fight.ground.words()
        if words:
            caption(canvas, 7 if speech or condition in CONDITIONS and condition != "Clear skies" else 6, [(words, mix(art.accent("Bubble Witch"), SOFT, .4))])

    if player_turn and shot is None:
        _plan_bubbles(canvas, fight, player, clock, top)
        if fight.crowded:
            left = dict(zip(map(id, fight.foes), motion.places([foe.name for foe in fight.foes])))[id(enemy)]
            row, middle = (top + motion.FEET) // 2 + 3, left + 4 + art.foe(enemy.name)[1] // 2
            several = len(fight.alive) > 1
            lay(canvas, row, middle - 2 * several, [("‹ ", WHITE, True)] * several + [("▲", mix(tint, WHITE, pulse), True)] + [(" ›", WHITE, True)] * several)
    entries = history[-1:] if short else history[-2:]
    lines = 0 if not logged else 1 if short else 2
    plan = plan_of(enemy)
    if enemy.hp > 0:
        caption(canvas, 28 - lines - (lines > 0), [(f"{plan.icon} {plan.name}  ", PLAN_INKS.get(getattr(enemy, "intent", "strike"), INK), True), (plan.advice, SOFT)])
    if player_turn:
        ink = WHITE if focus == 6 else SOFT
        parts = [("[Esc] ", ink, True), ("Pause", ink)]
        lay(canvas, 28, 125 - sum(text_width(part[0]) for part in parts), parts)
        price = journey_of(expedition).bribe_price()
        if price is not None:
            ink = WHITE if focus == 7 else GOLD
            lay(canvas, 28, 4, [("[B] ", ink, True), (f"Bribe it for {_number(price)} gold", ink)])
    if lines and not entries:
        caption(canvas, 27, [("The fight is about to begin. Choose your first move.", SOFT)])
    for index, (actor, detail) in enumerate(entries[:lines]):
        latest = index == len(entries) - 1
        mine = str(actor).lower() in ("player", "you")
        ink = MINT if mine else tint
        name = "You" if mine else called(enemy) if str(actor).lower() == "enemy" else str(actor)
        words = shorten(detail.replace("\n", " "), 116 - text_width(name))
        caption(canvas, 28 - lines + index, [(f"{name}  ", ink if latest else dim(ink, .7), latest), (words, INK if latest else MUTED)])

    for index, (action, (key_label, label, value, detail, ink, ready)) in enumerate(zip((name for name in keys if name != "forfeit"), command_cards(player, enemy, keys, state, expedition))):
        left, row = COMMAND_COLUMNS[index % 3], COMMAND_ROW + index // 3 * 4
        right, enabled = left + COMMAND_WIDTH - 1, ready and player_turn
        focused = focus == index
        special = enabled and action in ("ult", "empower")
        glow = (.5 + .5 * math.sin(clock * 4.5 + index)) if special else 0
        edge = WHITE if focused and enabled else mix(ink, WHITE, .5 * glow) if special else dim(ink, .72) if enabled else MUTED if focused else FAINT
        canvas.box(row, left, row + 3, right, edge, clear=False)
        tone = ink if enabled else dim(ink, .5) if ready else MUTED
        canvas.spans(row + 1, left + 2, [(f"[{key_label}] ", tone, True), (label, INK if enabled else MUTED, enabled)], COMMAND_WIDTH - 5 - text_width(value))
        canvas.right(row + 1, right - 2, value, tone if ready else MUTED, enabled)
        canvas.put(row + 2, left + 2, detail, mix(tone, INK, .25) if enabled else dim(MUTED, .8), limit=COMMAND_WIDTH - 4)
    if banner:
        # The opponent's name crosses the arena when an encounter begins.
        fade = span(banner, .12, .3) * (1 - span(banner, .84, 1))
        shift = round((1 - ease_out(span(banner, .1, .4))) * 30 - 24 * span(banner, .84, 1) ** 2)
        draw_title(canvas, 9, 4 + shift, heading or fight.name, tint, right=123 + shift, alpha=fade)
        if expedition and not heading and fade > .3:
            canvas.center(14, 4, 123, expedition.announced(), dim(GOLD, fade), True)
    return canvas


def combat_frame(*args, **kwargs):
    return combat_canvas(*args, **kwargs).paint()


# ------------------------------------------------------------------ rewards

def reward_columns(count):
    """Spread up to three cards evenly over the screen."""
    if count >= 3:
        return tuple((left, left + 39) for left in COMMAND_COLUMNS[:count])
    total = count * 40 + (count - 1)
    start = 3 + (122 - total) // 2
    return tuple((start + index * 41, start + index * 41 + 39) for index in range(count))


def decision_target(event, count, shop=False):
    """Return the option under the pointer, 'shop' for the camp shop, or None."""
    x, y = _point(event)
    if shop:
        if LIST[0] <= x <= LIST[1] and CAMP_ROW <= y < CAMP_ROW + 4 * (count + 1):
            index = (y - CAMP_ROW) // 4
            return "shop" if index == count else index
        return None
    for index, (left, right) in enumerate(reward_columns(count)):
        if left <= x <= right and REWARD_ROW - 1 <= y <= REWARD_ROW + REWARD_HEIGHT:
            return index
    return None


def _reward_art(pixels, kind, clock, lively, category="Weapons"):
    width, ground = pixels.width, pixels.height - 3
    tint = {"gold": GOLD, "rest": GREEN}.get(kind, BLUE)
    strength = .34 if lively else .14
    pixels.disc(width / 2, ground - 7, 17, tint, strength + .05 * math.sin(clock * 2), soft=True)
    if kind == "gold":
        rows = (15, 13, 11, 7, 4)
        for level, size in enumerate(rows):
            for coin in range(size // 2 + 1):
                x = width / 2 - size + coin * 4 + level % 2
                y = ground - level * 2
                pixels.rect(x, y, 4, 2, (246, 196, 88) if (coin + level) % 2 else (228, 168, 64))
                pixels.rect(x, y, 3, 1, (255, 232, 158))
        for index in range(7 if lively else 3):
            life = (clock * .7 + index * .29) % 1
            pixels.dot(width / 2 + math.sin(index * 2.7) * 15, ground - 3 - life * 14, (255, 244, 200), math.sin(math.pi * life))
    elif kind == "rest":
        art.draw_fire(pixels, width / 2 - 6, ground, clock, 1.15 if lively else .9)
        pixels.line(width / 2 - 12, ground + 1, width / 2, ground + 1, art.WOOD)
        for dy, line in enumerate(("..cc..", "..ww..", ".wwww.", "wrrrrw", "wrRrrw", "wrrrrw", ".wwww.")):
            for dx, mark in enumerate(line):
                color = {"c": art.WOOD, "w": (206, 222, 236), "r": (232, 84, 104), "R": (255, 176, 186)}.get(mark)
                if color:
                    pixels.dot(width / 2 + 7 + dx, ground - 5 + dy, color)
    else:
        sprite, size, height = art.emblem(category, (122, 195, 230))
        lift = math.sin(clock * 2) * (1.4 if lively else .4)
        if lively:
            for index in range(10):
                angle = clock * .5 + index * math.tau / 10
                for step in range(8, 19):
                    pixels.dot(width / 2 + math.cos(angle) * step, ground - 8 + math.sin(angle) * step * .8, (190, 226, 255), .2 * (1 - step / 20))
        pixels.sprite(sprite, width / 2 - size / 2, ground - height - 1 + lift)
        for col in range(-6, 7):
            pixels.dot(width / 2 + col, ground + 1, (8, 9, 14), .4)


def rewards_canvas(title, lines, options, selected=0, message="", *, clock=0.0, appear=1.0, taken=None, category="Weapons"):
    canvas = Canvas()
    draw_title(canvas, 2, 3, "Rewards", GOLD, clock=clock, right=124)
    canvas.center(6, 3, 124, "Victory rewards · take one with you", INK, True)
    kinds = ("gold", "rest", "gear")
    inks = (GOLD, GREEN, BLUE)
    for index, ((name, description), (left, right)) in enumerate(zip(options, reward_columns(len(options)))):
        rise = overshoot(span(appear, index * .16, .6 + index * .16))
        active = index == selected
        ink = inks[index % 3]
        top = REWARD_ROW + round((1 - rise) * 26) - (1 if active and appear >= 1 else 0)
        if top >= 36:
            continue
        gone = taken is not None and index != selected
        fade = 1 - .85 * ease_out(taken) if gone else 1
        pulse = .5 + .5 * math.sin(clock * 3.2)
        edge = mix(ink, WHITE, .45 * pulse) if active else EDGE
        if active and taken is not None:
            edge = mix(ink, WHITE, 1 - taken)
        bottom = min(36, top + REWARD_HEIGHT)
        canvas.box(top, left, bottom, right, dim(edge, fade), f"[{index + 1}]", dim(ink if active else MUTED, fade))
        pixels = Pixels(38, 22)
        for row in range(22):
            pixels.rows[row] = [mix((16, 18, 26), dim(ink, .3), row / 21)] * 38
        _reward_art(pixels, kinds[index % 3], clock, active, category)
        if fade < 1 or not active:
            for row in pixels.rows:
                row[:] = [color and dim(color, fade * (1 if active else .62)) for color in row]
        canvas.pixels(top + 1, left + 1, pixels)
        canvas.center(top + 13, left + 2, right - 2, name, dim(mix(ink, WHITE, .3) if active else mix(ink, MUTED, .5), fade), True)
        canvas.put(top + 14, left + 9, "─" * (right - left - 17), dim(ink if active else FAINT, fade * .6))
        for row, line in enumerate(wrap(description, right - left - 5)[:5]):
            canvas.center(top + 15 + row, left + 2, right - 2, line, dim(INK if active else MUTED, fade))
    if appear >= 1:
        facts = [part for line in lines for part in wrap(line, 114)][:4]
        if facts:
            canvas.box(30, 3, 31 + len(facts), 124, EDGE, "Your haul", MUTED)
            for row, line in enumerate(facts):
                canvas.center(31 + row, 5, 122, line, INK if row == 0 else MUTED)
        if message:
            canvas.center(34, 3, 124, message, GOLD)
        hint(canvas, 35, 3, 124, (("← →", "Browse"), ("Enter", "Take it"), (f"1–{len(options)}", "Choose")), GOLD)
    return canvas


# ------------------------------------------------------------------ camp

def _camp_scene(player, clock, stage):
    pixels = art.backdrop("Camp", 67, 32, 26).copy()
    art.draw_weather(pixels, "Clear skies", clock, 22)
    # Tent, logs, fire and a resting fighter.
    for row in range(13):
        half = row * .95 + 1
        for col in range(round(-half), round(half) + 1):
            color = (178, 120, 78) if col < 0 else (138, 88, 62)
            if row > 5 and abs(col) < (row - 5) * .45:
                color = (40, 28, 32)
            pixels.dot(13 + col, 14 + row, color)
    pixels.line(13, 11, 13, 14, art.WOOD)
    art.draw_fire(pixels, 38, 26, clock, 1.25)
    pixels.line(32, 27, 44, 27, art.WOOD)
    pixels.line(34, 28, 42, 28, dim(art.WOOD, .7))
    stops = color_stops(player)
    breath = 1 if math.sin(clock * 1.9) > .4 else 0
    warm = .1 + .05 * math.sin(clock * 9)
    art.draw_hero(pixels, 50, 28 + breath * 0, stops, "crouch", clock=clock, hand=(3, 13 + breath), flash=warm, flash_color=(255, 170, 90))
    art.draw_weapon(pixels, 64, 24, 96, length=9)
    for index in range(9):
        life = (clock * .45 + index * .111) % 1
        pixels.dot(38 + math.sin(index * 2.1 + life * 5) * (2 + 6 * life), 22 - life * 20, mix((255, 220, 130), (220, 80, 50), life), 1 - life)
    return pixels


def _route(canvas, row, left, right, stage, length, clock):
    """Cleared, next and later encounters as a trail."""
    step = (right - left) // max(1, length - 1)
    for index in range(length):
        col = left + index * step
        done, upcoming = index <= stage, index == stage + 1
        if index:
            for cell in range(col - step + 1, col):
                canvas.put(row, cell, "━" if done else "╌", GREEN if done else GOLD if upcoming else FAINT)
        pulse = .5 + .5 * math.sin(clock * 4)
        canvas.put(row, col, "●" if done else "◆" if upcoming else "○", GREEN if done else mix(GOLD, WHITE, pulse * .6) if upcoming else MUTED, True)


def camp_canvas(title, lines, options, selected=0, message="", *, clock=0.0, appear=1.0, run=None, upcoming=None, player=None, price=None,
                hovered=None):
    canvas = Canvas()
    draw_title(canvas, 2, SCENE[0], "Camp", GOLD, clock=clock, right=SCENE[1])
    left, right = SCENE
    canvas.box(6, left, 35, right, EDGE, dividers=(23,))
    if player is not None:
        canvas.pixels(7, left + 1, _camp_scene(player, clock, run.stage if run else 0))
    if run is not None and player is not None:
        canvas.spans(24, left + 3, [("Expedition status", INK, True), (f"  ·  {run.stage + 1} of {run.length} cleared", MUTED)], 62)
        _route(canvas, 25, left + 6, right - 6, run.stage, run.length, clock)
        fraction = player.hp / max(1, player.total_hp)
        canvas.put(27, left + 3, "♥ Health", ROSE, True)
        gradient_bar(canvas, 27, left + 14, 30, fraction, MINT if fraction > .5 else GOLD if fraction > .25 else ROSE)
        canvas.right(27, right - 3, f"{_number(player.hp)} / {_number(player.total_hp)}", INK, True)
        potions = _plural(player.healing_potions, "potion")
        canvas.spans(29, left + 3, [("Carried  ", MUTED), (f"◈ {_number(run.gold)} gold", GOLD, True), ("  ·  ", EDGE),
                                    (f"◇ {_plural(len(run.gear), 'piece')} of gear", BLUE, True), ("  ·  ", EDGE), (f"✚ {potions}", GREEN, True)], 63)
        canvas.put(31, left + 3, "Your gold and gear are only safe once you cash out.", INK)
        canvas.put(32, left + 3, "Losing, forfeiting or closing the game drops both.", MUTED)
        canvas.put(33, left + 3, "Your XP and potions are always yours.", MUTED)
    else:
        for row, line in enumerate([part for line in lines for part in wrap(line, 63)][:10]):
            canvas.put(24 + row, left + 3, line, INK)

    left, right = LIST
    if upcoming is not None:
        tint = art.accent(upcoming.name)
        slide = 1 - ease_out(appear)
        canvas.box(1, left, 22, right, dim(tint, .8), f"Next · {fight_of(upcoming).name}", tint)
        scene = art.backdrop(upcoming.name, 49, 28, 23).copy()
        art.draw_weather(scene, upcoming.condition, clock, 21)
        gang = fight_of(upcoming)
        if gang.crowded:
            _line_up(scene, gang, round(slide * 40) - 9, clock)
        else:
            art.draw_portrait(scene, upcoming.name, 25 - art.foe(upcoming.name)[1] // 2 + slide * 40, 24, clock=clock)
        canvas.pixels(2, left + 1, scene)
        level, label, color, strikes, hits = danger(player, upcoming) if player is not None else (0, "", INK, 0, 0)
        canvas.spans(17, left + 2, [(f"Lv {upcoming.level}  ", MUTED), (upcoming.personality, tint, True), ("  ·  ", EDGE), (label + " ", color, True),
                                    ("◆" * level, color), ("◇" * (5 - level), FAINT)], 47)
        canvas.spans(18, left + 2, [("♥ ", ROSE), (_number(gang.total("hp")), INK, True), ("   ⚔ ", PEACH), (_number(gang.total("attack")), INK, True),
                                    ("   ◇ ", BLUE), (f"{_number(upcoming.defense)}%", INK, True), ("   ➟ ", MINT), (_number(upcoming.speed), INK, True)], 47)
        effect = CONDITIONS.get(upcoming.condition, "")
        canvas.spans(20, left + 2, [("Weather  ", MUTED), (upcoming.condition, GOLD, True), (f"  {effect}", INK)], 48)
        canvas.spans(21, left + 2, [("Worth  ", MUTED), (f"✦ {_number(gang.total('xp_reward'))} XP", BLUE, True), ("   ", INK),
                                    (f"◈ {_number(gang.total('gold_reward'))} gold", GOLD, True)], 47)
    else:
        canvas.put(4, left, title.title() if title.isupper() else title, INK, True)
    entries = [(f"[{index + 1}]", name, description, (GOLD, GREEN)[index % 2]) for index, (name, description) in enumerate(options)]
    if price is None:
        shop = message or "Spend carried gold on a potion."
    else:
        shop = message or f"Healing potion for {_number(price)} carried gold."
    entries.append(("[P]", "Camp shop", shop, VIOLET))
    for index, (key_label, name, description, ink) in enumerate(entries):
        row = CAMP_ROW + index * 4
        active = index == selected or hovered == "shop" and index == len(options)
        glow = .5 + .5 * math.sin(clock * 3.2)
        canvas.box(row, left, row + 3, right, mix(ink, WHITE, .4 * glow) if active else EDGE)
        canvas.spans(row + 1, left + 2, [(key_label + " ", ink if active else dim(ink, .7), True), ("→ " if active else "› ", WHITE if active else EDGE),
                                         (name, ink if active else dim(ink, .75), True)], 47)
        canvas.put(row + 2, left + 2, shorten(description, 47), INK if active else MUTED)
    return canvas if appear >= 1 else canvas.fade(.2 + .8 * ease_out(appear))


def decision_canvas(title, lines, options, selected=0, shop=False, message="", **scene):
    return (camp_canvas if shop else rewards_canvas)(title, lines, options, selected, message, **scene)


def decision_frame(*args, **kwargs):
    return decision_canvas(*args, **kwargs).paint()


# ------------------------------------------------------------------ defeat
