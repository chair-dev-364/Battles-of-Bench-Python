"""Put a moving pixel scene behind a screen that prints its own text.

The screen keeps printing as before. Its output lands on a transparent layer,
and every time it waits for input the layer is drawn over the next picture of
the scene. Cells without a background of their own show the scene.
"""
from contextlib import contextmanager
from functools import lru_cache, wraps
import re
import sys
import time

from Scripts import console_input
from Scripts.Screens import award_popup
from Scripts.Screens.canvas import CALM_FRAME, HEIGHT, INK, WIDTH, Canvas, Stage, busy_frame, glyphs, mix

_TOKENS = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[([0-?]*)[ -/]*([@-~])|\x1b(#[3456]|.)|([^\x00-\x1f\x7f]+)|(.)", re.S)
_BASE = ((12, 12, 12), (205, 60, 60), (80, 190, 90), (200, 180, 70), (80, 110, 220), (190, 80, 190), (70, 190, 190), (193, 193, 193))
_BRIGHT = ((94, 94, 94), (255, 102, 105), (120, 226, 140), (240, 232, 158), (122, 150, 240), (214, 138, 230), (122, 215, 230), (242, 242, 242))
CLEAR = None
# New text appears within this time, however often the screen prints.
TEXT_FRAME = 1 / 24


def _indexed(number):
    if number < 8:
        return _BASE[number]
    if number < 16:
        return _BRIGHT[number - 8]
    if number < 232:
        number -= 16
        return tuple(0 if part == 0 else 55 + part * 40 for part in (number // 36, number // 6 % 6, number % 6))
    return (8 + (number - 232) * 10,) * 3


class Layer:
    """The text of a screen. A cell is None where the scene shows through."""

    def __init__(self):
        self.row = self.col = 1
        self.ink = self.back = None
        self.bold = False
        self.wipe()

    def wipe(self):
        self.rows = [[CLEAR] * WIDTH for _ in range(HEIGHT)]
        # A wiped layer is about to be written again, so it is not shown yet.
        self.dirty, self.blank, self._marks = True, True, None

    def marks(self):
        """(row, column, cell) for everything written, kept until it changes."""
        if self._marks is None:
            self._marks = [(row, index, cell) for row, cells in enumerate(self.rows) for index, cell in enumerate(cells) if cell is not CLEAR]
        return self._marks

    def _touch(self):
        self.dirty, self.blank, self._marks = True, False, None

    def feed(self, text):
        """Take printed text in. Returns what is meant for the terminal itself."""
        passed = []
        for match in _TOKENS.finditer(text):
            codes, kind, other, words, control = match.groups()
            if words:
                self._words(words)
            elif kind == "m":
                self._style(codes)
            elif kind:
                if codes[:1] in ("?", ">", "<", "=") or kind in "nuqcth":
                    # Pictures are already sent as one, so frame marks are dropped.
                    if codes != "?2026":
                        passed.append(match.group())
                else:
                    self._move(codes, kind)
            elif control:
                if control == "\n":
                    self.row, self.col = self.row + 1, 1
                elif control == "\r":
                    self.col = 1
                elif control == "\b":
                    self.col = max(1, self.col - 1)
                elif control == "\t":
                    self.col += 8 - (self.col - 1) % 8
            elif other == "c":
                self.wipe()
                self.row = self.col = 1
                self.ink = self.back = None
                self.bold = False
            elif other is None:
                passed.append(match.group())
        return "".join(passed)

    def _words(self, words):
        if not 1 <= self.row <= HEIGHT:
            return
        cells = self.rows[self.row - 1]
        for glyph, size in glyphs(words):
            index = self.col - 1
            if 0 <= index and index + size <= WIDTH:
                if cells[index] is not CLEAR and cells[index][0] == "" and index:
                    cells[index - 1] = CLEAR
                if index + size < WIDTH and cells[index + size] is not CLEAR and cells[index + size][0] == "":
                    cells[index + size] = CLEAR
                blank = glyph == " " and self.back is None
                cells[index] = CLEAR if blank else (glyph, self.ink or INK, self.back, self.bold)
                if size == 2:
                    cells[index + 1] = ("", self.ink or INK, self.back, self.bold)
            self.col += size
        self._touch()

    def _style(self, codes):
        values = [int(part or 0) for part in codes.split(";")]
        index = 0
        while index < len(values):
            code = values[index]
            if code == 0:
                self.ink, self.back, self.bold = None, None, False
            elif code == 1:
                self.bold = True
            elif code == 22:
                self.bold = False
            elif code in (38, 48) and index + 1 < len(values):
                if values[index + 1] == 2:
                    color, index = tuple(values[index + 2:index + 5]), index + 4
                else:
                    color, index = _indexed(values[index + 2]), index + 2
                if code == 38:
                    self.ink = color
                else:
                    self.back = color
            elif code == 39:
                self.ink = None
            elif code == 49:
                self.back = None
            elif 30 <= code <= 37:
                self.ink = _BASE[code - 30]
            elif 40 <= code <= 47:
                self.back = _BASE[code - 40]
            elif 90 <= code <= 97:
                self.ink = _BRIGHT[code - 90]
            elif 100 <= code <= 107:
                self.back = _BRIGHT[code - 100]
            index += 1

    def _move(self, codes, kind):
        values = [int(part or 0) for part in codes.split(";")] if codes.replace(";", "").isdigit() or not codes else [0]
        first = values[0]
        if kind in "Hf":
            self.row, self.col = max(1, first), max(1, values[1]) if len(values) > 1 else 1
        elif kind == "G":
            self.col = max(1, first)
        elif kind == "d":
            self.row = max(1, first)
        elif kind == "A":
            self.row = max(1, self.row - max(1, first))
        elif kind == "B":
            self.row += max(1, first)
        elif kind == "C":
            self.col += max(1, first)
        elif kind == "D":
            self.col = max(1, self.col - max(1, first))
        elif kind == "J" and first != 3:
            if first == 2:
                self.wipe()
            else:
                self._erase(self.col, WIDTH)
                for row in range(self.row, HEIGHT):
                    self.rows[row] = [CLEAR] * WIDTH
                self._touch()
        elif kind == "K":
            self._erase(*((self.col, WIDTH), (1, self.col), (1, WIDTH))[min(2, first)])
        elif kind == "X":
            self._erase(self.col, self.col + max(1, first) - 1)

    def _erase(self, first, last):
        if 1 <= self.row <= HEIGHT:
            cell = CLEAR if self.back is None else (" ", None, self.back, False)
            for index in range(max(1, first) - 1, min(WIDTH, last)):
                self.rows[self.row - 1][index] = cell
            self._touch()


def _dark(color):
    return color[0] * 3 + color[1] * 6 + color[2]


FRAME = " ─│╭╮╰╯├┤┬┴┼▀▄█▌▐"


@lru_cache(maxsize=8192)
def lifted(ink, back):
    """Brighten an ink until it stands clear of what is behind it."""
    if back is None:
        return ink
    for part in (0, .15, .3, .45, .6):
        shown = mix(ink, (255, 255, 255), part) if part else ink
        if abs(_dark(shown) - _dark(back)) > 760:
            return shown
    return shown


def lay_over(canvas, marks):
    """Put a layer's text on a picture. Grays are lifted to stay readable."""
    rows = canvas.rows
    for row, index, (glyph, ink, back, bold) in marks:
        if back is None:
            glyph_under, first, second = rows[row][index][:3]
            if glyph_under in "▀▄" and glyph_under:
                back = first if second is None or _dark(first) < _dark(second) else second
            else:
                back = second
            if glyph and glyph not in FRAME:
                ink = lifted(ink, back)
        rows[row][index] = glyph, ink, back, bold
    return canvas


class Living:
    """Stands in for standard output while a screen with a scene is open."""
    records_terminal_bytes = True

    def __init__(self, stream, scene, animated=True):
        self.stream, self.scene, self.animated = stream, scene, animated
        self.layer, self.stage = Layer(), Stage()
        self.stage.stream = stream
        self.opened, self.drawn = time.monotonic(), 0.0
        # The last picture of the scene is reused while only text changes.
        self.picture, self.pictured, self.urgent = None, 0.0, False
        # What the screen tells its scene, such as the colors being tried on.
        self.notes = {}
        self.typing, self.placed = False, None

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def write(self, text):
        passed = self.layer.feed(text)
        if "\x1b[?25" in passed:
            # The text cursor belongs to the layer, so it is placed after each picture.
            self.typing = passed.rfind("\x1b[?25h") > passed.rfind("\x1b[?25l")
        if passed:
            self.stream.write(passed)
        return len(text)

    def flush(self):
        # A screen that animates by itself flushes between its own steps.
        if self.layer.dirty and not self.layer.blank and time.monotonic() - self.drawn >= TEXT_FRAME:
            self.show()
        self._place()

    def _place(self):
        spot = (self.layer.row, self.layer.col) if self.typing else None
        if spot and spot != self.placed or spot and not self.layer.dirty:
            self.stream.write(f"\x1b[{min(HEIGHT, spot[0])};{min(WIDTH, spot[1])}H")
            self.stream.flush()
        self.placed = spot

    @property
    def pace(self):
        """Seconds between pictures of the scene. A screen may ask for a slower one."""
        return busy_frame() if award_popup.active() or self.notes.get("busy") else CALM_FRAME

    def answer(self):
        """A key was pressed, so what it changes is shown as soon as it is printed."""
        self.urgent = True

    def show(self):
        now = time.monotonic()
        if self.picture is None or not self.animated or now - self.pictured >= self.pace - .002:
            self.notes["layer"] = self.layer
            self.picture, self.pictured = self.scene(now - self.opened if self.animated else 0.0, self.notes), now
        self.stage.show(lay_over(Canvas(self.picture), self.layer.marks()))
        self.layer.dirty, self.drawn, self.urgent = False, now, False
        self._place()

    def wait(self):
        """Draw what is due and return how long the next picture may wait."""
        now, dirty = time.monotonic(), self.layer.dirty
        if dirty and (self.urgent or not self.animated or now - self.drawn >= TEXT_FRAME - .002) or self.animated and now - self.pictured >= self.pace - .002:
            self.show()
        self.urgent = False
        if not self.animated:
            return None
        due = self.pictured + self.pace
        if self.layer.dirty:
            due = min(due, self.drawn + TEXT_FRAME)
        return max(.001, due - time.monotonic())


# The screen that is open now. Frames are composed on another stream, so
# sys.stdout cannot tell.
_open = None


def notes():
    """The open scene's notes, or None when the screen stands alone."""
    return None if _open is None else _open.notes


@contextmanager
def living(scene, **told):
    """Run a printing screen in front of scene(clock, notes), which returns a Canvas.

    Output that is captured, as in tests, stays plain text. A screen opened from
    another one shares its layer and only changes the scene.
    """
    global _open
    from Scripts.functions import animations_enabled

    if _open is not None:
        before = _open.scene, _open.notes
        _open.scene, _open.notes, _open.picture = scene, dict(told), None
        try:
            yield _open
        finally:
            _open.scene, _open.notes = before
            _open.picture = None
            _open.layer.dirty = True
        return
    stream = sys.stdout
    if getattr(stream, "paint", None) is None:
        yield None
        return
    output = _open = Living(stream, scene, animations_enabled())
    output.notes.update(told)
    painter, console_input.idle_painter = console_input.idle_painter, output.wait
    console_input.answer = output.answer
    sys.stdout = output
    try:
        yield output
    finally:
        sys.stdout, console_input.idle_painter, console_input.answer, _open = stream, painter, None, None
        stream.write("\x1b[0m")


@contextmanager
def aside():
    """Let a screen that draws whole pictures by itself take over for a while."""
    global _open
    if _open is None:
        yield
        return
    kept, painter, _open = _open, console_input.idle_painter, None
    sys.stdout, console_input.idle_painter, console_input.answer = kept.stream, None, None
    try:
        yield
    finally:
        sys.stdout, console_input.idle_painter, console_input.answer, _open = kept, painter, kept.answer, kept
        kept.stage.reset()
        kept.layer.dirty = True


def pictured(scene, told, text):
    """One still picture of printed text in front of a scene."""
    layer = Layer()
    layer.feed(text)
    return lay_over(scene(0.0, dict(told)), layer.marks())


def backed(scene, **told):
    """Decorate a screen so it runs in front of a scene."""
    def decorate(screen):
        @wraps(screen)
        def run(*args, **options):
            with living(scene, **told):
                return screen(*args, **options)
        return run
    return decorate
