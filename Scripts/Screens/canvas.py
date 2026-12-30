"""Cell canvas, half-block pixels and changed-cell output for animated screens.

A ``Canvas`` holds one 126x36 frame. ``Pixels`` holds two square pixels per cell.
A ``Stage`` sends the whole first frame, then only the cells that changed.
"""
from functools import lru_cache
import re
import sys
import time

from Scripts.Screens.terminal_frame import cell_width

WIDTH, HEIGHT = 126, 36
BLANK = (" ", None, None, False)
UNKNOWN = ("?", None, None, False)
VARIATION = "\ufe0f"

INK = (232, 235, 241)
MUTED = (150, 160, 178)
EDGE = (96, 104, 120)
FAINT = (58, 64, 76)
MINT = (186, 243, 219)
ROSE = (255, 146, 151)
GOLD = (255, 207, 112)
BLUE = (139, 202, 248)
VIOLET = (217, 173, 240)
PEACH = (255, 219, 187)
GREEN = (126, 226, 150)


def _option(name, default):
    """A setting, or its default while the game is not running."""
    game = sys.modules.get("Scripts.functions")
    value = getattr(getattr(game, "setting", None), name, default)
    return value if isinstance(value, bool) else default


def busy_frame():
    """Seconds between frames while something moves, from the Max FPS setting."""
    game = sys.modules.get("Scripts.functions")
    value = getattr(getattr(game, "setting", None), "max_fps", 30)
    return 1 / (max(30, min(180, value)) if isinstance(value, (int, float)) else 30)


def high_contrast():
    return _option("high_contrast_colors", False)


def flashes():
    """Whether sudden bright light and a shaking picture are welcome."""
    return _option("flash_effects", True)


def flare(amount, calm=0.0):
    """The strength of a sudden light, which stays at calm when flashes are off."""
    return amount if amount <= calm or flashes() else calm


def clamp(value, low=0.0, high=1.0):
    return low if value < low else high if value > high else value


def span(value, start, end):
    """Progress of value between two moments, limited to 0..1."""
    return clamp((value - start) / (end - start))


def mix(first, second, amount):
    # Colors are never negative, so adding a half and cutting rounds them quickly.
    a, b, c = first
    return (int(a + (second[0] - a) * amount + .5), int(b + (second[1] - b) * amount + .5), int(c + (second[2] - c) * amount + .5))


def dim(color, amount):
    return int(color[0] * amount + .5), int(color[1] * amount + .5), int(color[2] * amount + .5)


def ease_out(t):
    return 1 - (1 - t) ** 3


def ease_in(t):
    return t * t * t


def ease_both(t):
    return t * t * (3 - 2 * t)


def overshoot(t):
    return 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2


@lru_cache(maxsize=4096)
def _style(ink, back, bold):
    codes = "0"
    if bold:
        codes += ";1"
    if ink is not None:
        codes += f";38;2;{ink[0]};{ink[1]};{ink[2]}"
    if back is not None:
        codes += f";48;2;{back[0]};{back[1]};{back[2]}"
    return f"\x1b[{codes}m"


@lru_cache(maxsize=16384)
def _restyle(old, new):
    """The shortest codes that turn one (ink, back, bold) into another."""
    (ink, back, bold), (new_ink, new_back, new_bold) = old, new
    if bold != new_bold or new_ink is None and ink is not None or new_back is None and back is not None:
        return _style(*new)
    codes = []
    if new_ink != ink:
        codes.append(f"38;2;{new_ink[0]};{new_ink[1]};{new_ink[2]}")
    if new_back != back:
        codes.append(f"48;2;{new_back[0]};{new_back[1]};{new_back[2]}")
    return f"\x1b[{';'.join(codes)}m"


@lru_cache(maxsize=2048)
def glyphs(text):
    """Split text into (glyph, cell width), keeping combining marks attached."""
    result = []
    for char in text:
        if char == VARIATION and result:
            result[-1] = (result[-1][0] + char, 2)
        elif cell_width(char) == 0:
            if result:
                result[-1] = (result[-1][0] + char, result[-1][1])
        elif char >= " ":
            result.append((char, cell_width(char)))
    return tuple(result)


@lru_cache(maxsize=4096)
def text_width(text):
    return sum(size for _, size in glyphs(text))


def shorten(text, width):
    """Cut text to its cell width, ending in an ellipsis when it is longer."""
    if text_width(text) <= width:
        return text
    kept, used = [], 0
    for glyph, size in glyphs(text):
        if used + size > width - 1:
            break
        kept.append(glyph)
        used += size
    return "".join(kept).rstrip() + "…"


class Canvas:
    __slots__ = ("rows",)

    def __init__(self, source=None):
        self.rows = [row[:] for row in source.rows] if source else [[BLANK] * WIDTH for _ in range(HEIGHT)]

    def put(self, row, col, text, ink=INK, bold=False, back=None, limit=None):
        """Write text at a one-based cell and return the following column."""
        if not 1 <= row <= HEIGHT:
            return col
        cells = self.rows[row - 1]
        end = WIDTH if limit is None else min(WIDTH, col + limit - 1)
        for glyph, size in glyphs(text):
            if col + size - 1 > end:
                break
            if col >= 1:
                index = col - 1
                old = cells[index]
                if old[0] == "" and index:
                    cells[index - 1] = BLANK
                if index + size < WIDTH and cells[index + size][0] == "":
                    cells[index + size] = BLANK
                fill = old[2] if back is None else back
                cells[index] = (glyph, ink, fill, bold)
                if size == 2:
                    cells[index + 1] = ("", ink, fill, bold)
            col += size
        return col

    def spans(self, row, col, parts, limit=None):
        """Write (text, ink[, bold]) parts one after another."""
        start = col
        for part in parts:
            room = None if limit is None else limit - (col - start)
            if room is not None and room <= 0:
                break
            col = self.put(row, col, part[0], part[1], len(part) > 2 and part[2], limit=room)
        return col

    def center(self, row, left, right, text, ink=INK, bold=False):
        text = shorten(text, right - left + 1)
        return self.put(row, left + (right - left + 1 - text_width(text)) // 2, text, ink, bold)

    def center_spans(self, row, left, right, parts):
        width = sum(text_width(part[0]) for part in parts)
        return self.spans(row, max(left, left + (right - left + 1 - width) // 2), parts, right - left + 1)

    def right(self, row, right, text, ink=INK, bold=False):
        return self.put(row, right - text_width(text) + 1, text, ink, bold)

    def clear(self, top, left, bottom, right, back=None):
        cell = BLANK if back is None else (" ", None, back, False)
        for row in range(max(1, top), min(HEIGHT, bottom) + 1):
            self.rows[row - 1][left - 1:right] = [cell] * (min(WIDTH, right) - left + 1)

    def box(self, top, left, bottom, right, ink=EDGE, title="", title_ink=None, dividers=(), clear=True, back=None):
        """Rounded frame. ink may be a color or a function of the row."""
        shade = ink if callable(ink) else lambda _row: ink
        rule = "─" * (right - left - 1)
        if clear:
            self.clear(top, left, bottom, right, back)
        self.put(top, left, f"╭{rule}╮", shade(top))
        for row in range(top + 1, bottom):
            if row in dividers:
                self.put(row, left, f"├{rule}┤", shade(row))
            else:
                self.put(row, left, "│", shade(row))
                self.put(row, right, "│", shade(row))
        self.put(bottom, left, f"╰{rule}╯", shade(bottom))
        if title:
            title = shorten(title, right - left - 7)
            col = self.put(top, left + 2, "┤ ", shade(top))
            col = self.put(top, col, title, title_ink or shade(top), True)
            self.put(top, col, " ├", shade(top))

    def pixels(self, row, col, pixels):
        """Place a pixel layer with its top left corner at this cell."""
        source = pixels.rows
        for offset in range(0, len(source) - 1, 2):
            y = row - 1 + offset // 2
            if not 0 <= y < HEIGHT:
                continue
            top, low = source[offset], source[offset + 1]
            if col == 1 and len(top) == WIDTH and None not in top and None not in low:
                # A full row replaces everything, so nothing below it matters.
                self.rows[y] = [(" ", None, upper, False) if upper == lower else ("▀", upper, lower, False) for upper, lower in zip(top, low)]
                continue
            cells = self.rows[y]
            x = col - 1
            for upper, lower in zip(top, low):
                if (upper is not None or lower is not None) and 0 <= x < WIDTH:
                    # Covering half of a wide glyph removes the other half too.
                    if not cells[x][0] and x:
                        cells[x - 1] = (" ", None, cells[x - 1][2], False)
                    if x + 1 < WIDTH and not cells[x + 1][0]:
                        cells[x + 1] = (" ", None, cells[x + 1][2], False)
                    if upper == lower:
                        cells[x] = (" ", None, upper, False)
                    elif lower is None:
                        cells[x] = ("▀", upper, cells[x][2], False)
                    elif upper is None:
                        cells[x] = ("▄", lower, cells[x][2], False)
                    else:
                        cells[x] = ("▀", upper, lower, False)
                x += 1

    def fade(self, amount, paper=(0, 0, 0)):
        """Blend every color toward paper. 1 leaves the frame unchanged."""
        if amount >= 1:
            return self
        cache = {}
        for cells in self.rows:
            for index, cell in enumerate(cells):
                if cell is BLANK:
                    continue
                faded = cache.get(cell)
                if faded is None:
                    glyph, ink, back, bold = cell
                    faded = BLANK if amount <= .02 else (
                        glyph, mix(paper, ink or INK, amount), back and mix(paper, back, amount), bold)
                    cache[cell] = faded
                cells[index] = faded
        return self

    def paint(self, previous=None):
        """Return terminal text for the frame, or for its changes from previous."""
        out = [] if previous else ["".join(f"\x1b[{row};1H\x1b#5" for row in range(1, HEIGHT + 1)) + "\x1b[0m"]
        for number, cells in enumerate(self.rows, start=1):
            before = previous.rows[number - 1] if previous else None
            if cells == before:
                continue
            cursor, style = 0, None
            for index, cell in enumerate(cells):
                glyph = cell[0]
                if not glyph or before and cell == before[index] and (
                        index + 1 >= WIDTH or cells[index + 1][0] or before[index + 1][0] == ""):
                    continue
                if cursor != index + 1:
                    out.append(f"\x1b[{number};{index + 1}H")
                if cell[1:] != style:
                    out.append(_restyle(style, cell[1:]) if style else _style(*cell[1:]))
                    style = cell[1:]
                wide = index + 1 < WIDTH and cells[index + 1][0] == ""
                if wide and VARIATION in glyph:
                    # Some terminals give it one cell, so the other could keep an old emoji.
                    out.append(f"  \x1b[{number};{index + 1}H")
                out.append(glyph)
                # Terminals disagree about emoji advance, so pin the next cell.
                cursor = 0 if wide or VARIATION in glyph else index + 2
        if out:
            out.append("\x1b[0m")
        return "".join(out)


_TOKEN = re.compile(r"\x1b\[([0-9;?]*)([A-Za-z])|\x1b#[3-6]|([^\x1b]+)")


def read_text(text):
    """Turn positioned true-color terminal text into a canvas."""
    canvas, row, col = Canvas(), 1, 1
    ink = back = None
    bold = False
    for match in _TOKEN.finditer(text):
        codes, kind, words = match.groups()
        if words:
            for index, line in enumerate(words.split("\n")):
                if index:
                    row, col = row + 1, 1
                col = canvas.put(row, col, line, ink, bold, back)
                if back is None and 1 <= row <= HEIGHT:
                    # put() keeps an older background, but a terminal replaces it.
                    width = text_width(line)
                    cells = canvas.rows[row - 1]
                    for x in range(max(0, col - width - 1), min(WIDTH, col - 1)):
                        cells[x] = (cells[x][0], cells[x][1], None, cells[x][3])
        elif kind == "H":
            row, col = (int(value or 1) for value in (codes + ";1").split(";")[:2])
        elif kind == "m":
            values = [int(value or 0) for value in codes.split(";")]
            while values:
                code = values.pop(0)
                if code == 0:
                    ink = back = None
                    bold = False
                elif code in (1, 22):
                    bold = code == 1
                elif code in (39, 49):
                    ink, back = (None, back) if code == 39 else (ink, None)
                elif code in (38, 48) and values[:1] == [2]:
                    color, values = tuple(values[1:4]), values[4:]
                    ink, back = (color, back) if code == 38 else (ink, color)
    return canvas


# Within this many seconds every row is sent with its exact colors once.
EXACT = 1.6
# Seconds between frames while only the scenery moves. busy_frame is for everything else.
CALM_FRAME = 1 / 12
# A color this close to the one on screen is not worth sending.
CLOSE = 5


def _close(old, new):
    if old == new:
        return True
    return old is not None and new is not None and abs(old[0] - new[0]) <= CLOSE and abs(old[1] - new[1]) <= CLOSE and abs(old[2] - new[2]) <= CLOSE


def settled(canvas, shown, exact=()):
    """The next frame, keeping every cell that would look the same as it does now.

    Cells are compared with what the terminal shows, so slow changes still
    arrive as soon as they add up to something visible. Rows in exact are not
    held back, so no trace of an earlier picture stays behind.
    """
    result = Canvas.__new__(Canvas)
    result.rows = []
    for number, (cells, before) in enumerate(zip(canvas.rows, shown.rows)):
        if cells != before and number not in exact:
            cells = [old if new is not old and new != old and new[0] == old[0] and new[3] == old[3] and _close(old[1], new[1]) and _close(old[2], new[2]) else new
                     for new, old in zip(cells, before)]
        result.rows.append(cells)
    return result


class Stage:
    """Owns what the terminal currently shows for one animated screen."""
    def __init__(self, *, popups=True):
        self.popups = popups
        self.shown = None
        # None means standard output.
        self.stream = None
        # The row whose exact colors are due next, and when the last frame went out.
        self.exact, self.drawn = 0.0, 0.0
        # When the last frame was due, and the seconds that follow it.
        self.slot, self.frame = 0.0, CALM_FRAME
        self.hurried = True

    def reset(self):
        self.shown = None
        self.hurried = True

    def hurry(self):
        """Show the next frame at once, because something was chosen."""
        self.hurried = True

    def due(self, busy=False):
        """Whether a new picture is worth drawing yet.

        Moving the mouse wakes a screen many times a second. Only a key, a
        click or a change of selection needs an answer before the next frame.
        """
        from Scripts import console_input

        return self.hurried or not console_input.hovering() or time.monotonic() - self.drawn >= (busy_frame() if busy else CALM_FRAME) - .002

    def cover(self, top, left, bottom, right):
        """Take over one part of a screen that is already drawn.

        Canvas cells outside this part stay blank and are never sent.
        """
        self.shown = Canvas()
        for row in range(top, bottom + 1):
            self.shown.rows[row - 1][left - 1:right] = [UNKNOWN] * (right - left + 1)

    def pace(self, busy=False):
        """How long to wait for input. Calm scenery needs fewer frames than motion."""
        from Scripts.Screens import award_popup

        frame = busy_frame() if busy or award_popup.active() else CALM_FRAME
        self.frame = frame
        # The time it takes to draw is part of the frame, so slow scenes keep the rate too.
        return max(.001, min(frame, self.slot + frame - time.monotonic()))

    def show(self, canvas):
        from Scripts.Screens import award_popup

        now = time.monotonic()
        if self.popups:
            canvas = award_popup.over(canvas)
        if high_contrast():
            from Scripts.Screens.legibility import legible

            canvas = legible(canvas)
        if self.shown is not None:
            # A few rows at a time, so there is never one large update.
            goal = self.exact + min(1.0, (now - self.drawn) / EXACT) * HEIGHT
            canvas = settled(canvas, self.shown, {row % HEIGHT for row in range(int(self.exact), int(goal))})
            self.exact = goal % HEIGHT
        due = self.slot + self.frame
        self.slot = due if 0 <= now - due < self.frame else now
        self.drawn, self.hurried = now, False
        text = canvas.paint(self.shown)
        self.shown = canvas
        if not text:
            return
        text = "\x1b[?2026h" + text + "\x1b[1;1H\x1b[?2026l"
        stream = self.stream or sys.stdout
        getattr(stream, "paint", stream.write)(text)
        stream.flush()


@lru_cache(maxsize=512)
def _round(radius):
    """A disc as (row offset, closeness to the middle of every pixel in the row)."""
    lines, reach = [], int(radius) + 1
    for dy in range(-reach, reach + 1):
        line = [1 - (dx * dx + dy * dy) ** .5 / max(.1, radius) for dx in range(-reach, reach + 1) if (dx * dx + dy * dy) ** .5 <= radius]
        if line:
            lines.append((dy, tuple(line)))
    return tuple(lines)


class Pixels:
    """A color grid where None is transparent."""
    __slots__ = ("width", "height", "rows")

    def __init__(self, width, height, fill=None, source=None):
        self.width, self.height = width, height
        self.rows = [row[:] for row in source.rows] if source else [[fill] * width for _ in range(height)]

    def copy(self):
        return Pixels(self.width, self.height, source=self)

    def dot(self, x, y, color, alpha=1.0):
        x, y = round(x), round(y)
        if 0 <= x < self.width and 0 <= y < self.height and alpha > .03:
            row = self.rows[y]
            row[x] = color if alpha >= 1 else mix(row[x] or (12, 13, 18), color, alpha)

    def rect(self, x, y, width, height, color, alpha=1.0):
        left, top, width, height = round(x), round(y), round(width), round(height)
        first, last = max(0, left), min(self.width, left + width)
        if first >= last or alpha <= .03:
            return
        for row in self.rows[max(0, top):max(0, top + height)]:
            if alpha >= 1:
                row[first:last] = [color] * (last - first)
            else:
                # Neighbours often share a color, so each run is mixed once.
                seen = shown = None
                for col in range(first, last):
                    under = row[col] or (12, 13, 18)
                    if under is not seen:
                        seen, shown = under, mix(under, color, alpha)
                    row[col] = shown

    def line(self, x1, y1, x2, y2, color, alpha=1.0, thick=1):
        steps = max(1, round(max(abs(x2 - x1), abs(y2 - y1))))
        for step in range(steps + 1):
            x, y = x1 + (x2 - x1) * step / steps, y1 + (y2 - y1) * step / steps
            self.dot(x, y, color, alpha)
            if thick > 1:
                self.dot(x + 1, y, color, alpha)

    def disc(self, x, y, radius, color, alpha=1.0, soft=False):
        x, y = int(x + .5), int(y + .5)
        rows, width, height = self.rows, self.width, self.height
        red, green, blue = color
        for dy, line in _round(round(radius, 2)):
            if not 0 <= y + dy < height:
                continue
            row = rows[y + dy]
            if not soft and alpha >= 1:
                reach = len(line) // 2
                first, last = max(0, x - reach), min(width, x + reach + 1)
                if first < last:
                    row[first:last] = [color] * (last - first)
                continue
            # mix() written out: glows touch thousands of pixels in every picture.
            left = x - len(line) // 2
            for col in range(max(0, left), min(width, left + len(line))):
                strength = alpha * line[col - left] if soft else alpha
                if strength > .03:
                    if strength >= 1:
                        row[col] = color
                    else:
                        a, b, c = row[col] or (12, 13, 18)
                        row[col] = (int(a + (red - a) * strength + .5), int(b + (green - b) * strength + .5), int(c + (blue - c) * strength + .5))

    def sprite(self, sprite, x, y, *, flash=0.0, flash_color=(255, 255, 255), alpha=1.0, light=1.0):
        x, y = round(x), round(y)
        rows, width, height = self.rows, self.width, self.height
        if flash > .25 and _light(flash_color) > .25:
            flash = flare(flash, .25)
        plain = flash <= 0 and alpha >= 1 and light == 1
        for dx, dy, color in sprite:
            px, py = x + dx, y + dy
            if 0 <= px < width and 0 <= py < height:
                if not plain:
                    if light != 1:
                        color = dim(color, light)
                    if flash > 0:
                        color = mix(color, flash_color, flash)
                    if alpha < 1:
                        color = mix(rows[py][px] or (12, 13, 18), color, alpha)
                rows[py][px] = color

    def shifted(self, dx, dy):
        """Move the picture for a screen shake, repeating its edge pixels."""
        if not dx and not dy or not flashes():
            return self
        moved = Pixels(0, 0)
        moved.width, moved.height = self.width, self.height
        moved.rows = []
        for y in range(self.height):
            row = self.rows[int(clamp(y - dy, 0, self.height - 1))]
            if dx > 0:
                row = row[:1] * dx + row[:-dx]
            elif dx < 0:
                row = row[-dx:] + row[-1:] * -dx
            moved.rows.append(row[:])
        return moved


@lru_cache(maxsize=512)
def bake(art, palette):
    """Turn art rows and ((letter, color), ...) into drawable pixels."""
    colors = dict(palette)
    return tuple((x, y, colors[char]) for y, line in enumerate(art)
                 for x, char in enumerate(line) if char in colors)


# The game's title lettering: five pixels for small letters, two more for tall ones.
TITLE_WHITE = (212, 214, 220)
LETTERS = {
    "a": ("", "", ".####", "#...#", "#...#", "#..##", ".##.#"),
    "b": ("#", "#", "####", "#...#", "#...#", "#...#", "####"),
    "c": ("", "", ".####", "#", "#", "#", ".####"),
    "d": ("....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"),
    "e": ("", "", ".###", "#...#", "#####", "#", ".####"),
    "f": (".##", "#", "###", "#", "#", "#", "#"),
    "g": ("", "", ".####", "#...#", "#...#", ".####", "....#", ".###"),
    "h": ("#", "#", "####", "#...#", "#...#", "#...#", "#...#"),
    "i": ("#", "", "#", "#", "#", "#", "#"),
    "j": ("..#", "", "..#", "..#", "..#", "..#", "..#", "##"),
    "k": ("#", "#", "#..#", "#.#", "##", "#.#", "#..#"),
    "l": ("#", "#", "#", "#", "#", "#", "#"),
    "m": ("", "", "######", "#..#..#", "#..#..#", "#..#..#", "#..#..#"),
    "n": ("", "", "####", "#...#", "#...#", "#...#", "#...#"),
    "o": ("", "", ".###", "#...#", "#...#", "#...#", ".###"),
    "p": ("", "", "####", "#...#", "#...#", "####", "#", "#"),
    "q": ("", "", ".####", "#...#", "#...#", ".####", "....#", "....#"),
    "r": ("", "", "#.##", "##", "#", "#", "#"),
    "s": ("", "", ".####", "#", ".###", "....#", "####"),
    "t": (".#", ".#", "###", ".#", ".#", ".#", ".##"),
    "u": ("", "", "#...#", "#...#", "#...#", "#...#", ".####"),
    "v": ("", "", "#...#", "#...#", "#...#", ".#.#", "..#"),
    "w": ("", "", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#"),
    "x": ("", "", "#...#", ".#.#", "..#", ".#.#", "#...#"),
    "y": ("", "", "#...#", "#...#", "#...#", ".####", "....#", ".###"),
    "z": ("", "", "#####", "...#", "..#", ".#", "#####"),
    "A": (".####", "#....#", "#....#", "######", "#....#", "#....#", "#....#"),
    "B": ("#####", "#....#", "#....#", "#####", "#....#", "#....#", "#####"),
    "C": (".#####", "#", "#", "#", "#", "#", ".#####"),
    "D": ("#####", "#....#", "#....#", "#....#", "#....#", "#....#", "#####"),
    "E": ("######", "#", "#", "#####", "#", "#", "######"),
    "F": ("######", "#", "#", "#####", "#", "#", "#"),
    "G": (".#####", "#", "#", "#..###", "#....#", "#....#", ".#####"),
    "H": ("#....#", "#....#", "#....#", "######", "#....#", "#....#", "#....#"),
    "I": ("###", ".#", ".#", ".#", ".#", ".#", "###"),
    "J": ("....#", "....#", "....#", "....#", "....#", "#...#", ".###"),
    "K": ("#...#", "#..#", "#.#", "##", "#.#", "#..#", "#...#"),
    "L": ("#", "#", "#", "#", "#", "#", "#####"),
    "M": ("#.....#", "##...##", "#.#.#.#", "#..#..#", "#.....#", "#.....#", "#.....#"),
    "N": ("#....#", "##...#", "#.#..#", "#..#.#", "#...##", "#....#", "#....#"),
    "O": (".####", "#....#", "#....#", "#....#", "#....#", "#....#", ".####"),
    "P": ("#####", "#....#", "#....#", "#####", "#", "#", "#"),
    "Q": (".####", "#....#", "#....#", "#....#", "#..#.#", "#...#", ".###.#"),
    "R": ("#####", "#....#", "#....#", "#####", "#..#", "#...#", "#....#"),
    "S": (".#####", "#", "#", ".####", ".....#", ".....#", "#####"),
    "T": ("#######", "...#", "...#", "...#", "...#", "...#", "...#"),
    "U": ("#....#", "#....#", "#....#", "#....#", "#....#", "#....#", ".####"),
    "V": ("#.....#", "#.....#", ".#...#", ".#...#", "..#.#", "..#.#", "...#"),
    "W": ("#...#", "#...#", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#"),
    "X": ("#...#", "#...#", ".#.#", "..#", ".#.#", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#", "..#", "..#", "..#", "..#"),
    "Z": ("#####", "....#", "...#", "..#", ".#", "#", "#####"),
    "!": ("#", "#", "#", "#", "#", "", "#"),
    "?": (".###", "#...#", "....#", "...#", "..#", "", "..#"),
    "'": ("#", "#"),
    ",": ("", "", "", "", "", ".#", ".#", "#"),
    ".": ("", "", "", "", "", "", "#"),
    "0": (".###", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###"),
    "1": ("..#", ".##", "..#", "..#", "..#", "..#", ".###"),
    "2": (".###", "#...#", "....#", "...#", "..#", ".#", "#####"),
    "3": ("####", "....#", "....#", ".###", "....#", "....#", "####"),
    "4": ("...#", "..##", ".#.#", "#..#", "#####", "...#", "...#"),
    "5": ("#####", "#", "####", "....#", "....#", "#...#", ".###"),
    "6": (".###", "#", "#", "####", "#...#", "#...#", ".###"),
    "7": ("#####", "....#", "...#", "...#", "..#", "..#", "..#"),
    "8": (".###", "#...#", "#...#", ".###", "#...#", "#...#", ".###"),
    "9": (".###", "#...#", "#...#", ".####", "....#", "....#", ".###"),
    "+": ("", "..#", "..#", "#####", "..#", "..#"),
    "-": ("", "", "", "#####"),
    "%": ("##..#", "##..#", "...#", "..#", ".#", "#..##", "#..##"),
    " ": ("...",),
}


@lru_cache(maxsize=256)
def lettering(text):
    """Return the lit pixels of a title and its width."""
    points, left = [], 0
    for char in text:
        art = LETTERS.get(char, LETTERS[" "])
        points.extend((left + x, y) for y, line in enumerate(art) for x, mark in enumerate(line) if mark == "#")
        left += max(map(len, art)) + 1
    return tuple(points), max(0, left - 1)


def draw_letters(pixels, x, y, text, colors, alpha=1.0, shadow=(38, 40, 48)):
    """Draw lettering with a vertical gradient and the game's drop shadow."""
    points, _ = lettering(text)
    x, y = round(x), round(y)
    lit = set(points)
    if high_contrast():
        _outline(pixels, x, y, lit, alpha)
        colors = [readable(color, (0, 0, 0)) for color in colors]
    elif shadow is not None:
        for px, py in points:
            if (px, py + 1) not in lit:
                pixels.dot(x + px, y + py + 1, shadow, alpha * .85)
    top, bottom = colors
    for px, py in points:
        pixels.dot(x + px, y + py, mix(top, bottom, clamp(py / 6)), alpha)


def _outline(pixels, x, y, lit, alpha):
    """A black edge all around the letters, for high contrast."""
    for px, py in {(px + dx, py + dy) for px, py in lit for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - lit:
        pixels.dot(x + px, y + py, (0, 0, 0), alpha)


def title_shade(color, y):
    """The house title shading: flat color, a pale band, then a white base."""
    return color if y < 4 else mix(color, TITLE_WHITE, .5) if y < 6 else TITLE_WHITE


def draw_shaded(pixels, x, y, text, color, *, alpha=1.0, shadow=(38, 40, 48)):
    """Draw lettering with the same white shading as the game's title art."""
    points, _ = lettering(text)
    x, y = round(x), round(y)
    lit = set(points)
    if high_contrast():
        _outline(pixels, x, y, lit, alpha)
        color = readable(color, (0, 0, 0))
    for px, py in points:
        if (px, py + 1) not in lit:
            pixels.dot(x + px, y + py + 1, shadow, alpha * .85)
    for px, py in points:
        pixels.dot(x + px, y + py, title_shade(color, py), alpha)


def draw_title(canvas, row, col, text, color, *, clock=None, alpha=1.0, right=None, shadow=(38, 40, 48)):
    """Draw a five-row title, centered between col and right when right is given."""
    points, width = lettering(text)
    if right is not None:
        col += max(0, (right - col + 1 - width) // 2)
    pixels = Pixels(width + 2, 10)
    draw_shaded(pixels, 0, 0, text, color, alpha=alpha, shadow=shadow)
    if alpha < 1:
        canvas.pixels(row, col, pixels)
        return width
    tones = {}
    if clock is not None:
        # A soft highlight crosses the colored part every few seconds.
        head = clock % 3.6 / 1.1 * (width + 24) - 12
        for x, y in points:
            glow = 1 - abs(x + y - head) / 9
            if glow > 0 and y < 6:
                tones[x, y] = mix(color, (255, 255, 255), glow * .75)
                pixels.dot(x, y, mix(tones[x, y], TITLE_WHITE, .5) if y >= 4 else tones[x, y])
    canvas.pixels(row, col, pixels)
    lit = set(points)
    for x, y in points:
        # Title art shades its middle band with a dither over the title color.
        if y == 4 and (x, 5) in lit:
            canvas.put(row + 2, col + x, "▒", TITLE_WHITE, back=tones.get((x, y), color))
    return width


def fade_title(pixels, row, col, text, color, alpha, right=None, shadow=(38, 40, 48)):
    """The same title, blended into a full picture that is not on a canvas yet."""
    if right is not None:
        col += max(0, (right - col + 1 - lettering(text)[1]) // 2)
    draw_shaded(pixels, col - 1, (row - 1) * 2, text, color, alpha=alpha, shadow=shadow)


def gradient_bar(canvas, row, col, width, fraction, color, *, ghost=None, ghost_color=INK, empty=(38, 41, 50)):
    """A solid bar with eighth-cell precision and an optional trailing amount."""
    fraction, strong = clamp(fraction), high_contrast()
    if strong:
        color, empty = readable(color, (0, 0, 0)), (8, 9, 14)
    filled = fraction * width
    behind = clamp(fraction if ghost is None else max(fraction, ghost)) * width
    for index in range(width):
        tone = color if strong else mix(dim(color, .68), color, index / max(1, width - 1))
        rest = ghost_color if index + .5 < behind else empty
        part = clamp(filled - index)
        if part >= 1:
            canvas.put(row, col + index, " ", back=tone)
        elif part <= 0:
            canvas.put(row, col + index, " ", back=rest)
        else:
            step = max(1, round(part * 8))
            canvas.put(row, col + index, "▏▎▍▌▋▊▉█"[step - 1], tone, back=rest)


def hint(canvas, row, left, right, entries, ink=MINT):
    """Center a keyboard hint line made from (key, action) pairs."""
    parts = []
    for key_name, action in entries:
        if parts:
            parts.append((" · ", EDGE))
        parts.extend(((key_name, ink, True), (" " + action, MUTED)))
    canvas.center_spans(row, left, right, parts)


def _light(color):
    return (color[0] * 54 + color[1] * 183 + color[2] * 19) / 65280


@lru_cache(maxsize=8192)
def readable(ink, back):
    """Move ink toward white or black until it stands out from back."""
    if back is None:
        return ink
    ground = _light(back)
    goal = (14, 18, 30) if ground > .47 else (255, 255, 255)
    for step in range(9):
        shown = mix(ink, goal, step / 8)
        high, low = max(_light(shown), ground), min(_light(shown), ground)
        if (high * high + .05) / (low * low + .05) >= 4.2:
            break
    return shown


def lay(canvas, row, col, parts):
    """Write (text, ink[, bold]) parts straight onto a scene, without a plate.

    A cell has room for one background color. It keeps the one that fits its
    surroundings best, so a star or a window edge never glares behind a letter.
    """
    if not 1 <= row <= HEIGHT:
        return col
    cells = canvas.rows[row - 1]
    size = sum(text_width(part[0]) for part in parts)
    # Only the cells below the words and next to them matter. Their colors stand in one
    # list, and starts tells where each cell begins in it.
    first, last = max(0, col - 6), min(WIDTH, col + size + 5)
    colors, starts = [], [0] * (first + 1)
    for glyph, ink, back, _ in cells[first:last]:
        if ink and glyph and glyph in "▀▄":
            colors.append(ink)
        if back:
            colors.append(back)
        starts.append(len(colors))
    starts += [len(colors)] * (WIDTH + 1 - len(starts))
    brightness = {tone: _light(tone) for tone in colors}
    level = brightness.__getitem__
    # One look at the whole line keeps every letter of a word in one color.
    ground = sorted(colors[starts[min(WIDTH, max(0, col - 1))]:starts[min(WIDTH, max(0, col - 1 + size))]], key=level)
    ground = ground[len(ground) // 2] if ground else None
    shade = brightness[ground] if ground else 0
    for part in parts:
        shown, bold = readable(part[1], ground), len(part) > 2 and part[2]
        for glyph, size in glyphs(part[0]):
            if glyph != " " and 1 <= col <= WIDTH:
                near = colors[starts[max(0, col - 5)]:starts[min(WIDTH, col + 4)]]
                near.sort(key=level)
                middle = near[len(near) // 2] if near else None
                own = colors[starts[col - 1]:starts[col]]
                back = own[0] if own else middle
                if back != middle or len(own) > 1:
                    a, b, c = middle
                    far = abs(back[0] - a) + abs(back[1] - b) + abs(back[2] - c)
                    if len(own) > 1:
                        r, g, h = own[1]
                        other = abs(r - a) + abs(g - b) + abs(h - c)
                        if other < far:
                            back, far = own[1], other
                    if far > 90:
                        back = middle
                if back and ground and abs(brightness[back] - shade) > .2:
                    back = mix(back, ground, .6)
                canvas.put(row, col, glyph, shown, bold, back)
            col += size
    return col


def caption(canvas, row, parts, left=1, right=WIDTH):
    """Centered words that rest directly on the scene."""
    size = sum(text_width(part[0]) for part in parts)
    lay(canvas, row, left + (right - left + 1 - size) // 2, parts)


def play_frames(duration, draw, *, skip=None):
    """Call draw(progress) until duration has passed. skip() may end it early."""
    started = due = time.monotonic()
    frame = busy_frame()
    while True:
        now = time.monotonic()
        progress = 1.0 if duration <= 0 else min(1.0, (now - started) / duration)
        draw(progress)
        if progress >= 1:
            return False
        # Counting from the last due time keeps small delays from adding up. A slow frame is not made up for.
        due = max(due + frame, now)
        wait = max(.001, min(due, started + duration) - time.monotonic())
        if skip is None:
            time.sleep(wait)
        elif skip(wait):
            return True
