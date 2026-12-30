"""The achievement popup: a pane of glass that slides into the top left corner."""
import time

from Scripts.achievements import popups
from Scripts.Screens.canvas import GOLD, INK, WIDTH, Canvas, ease_in, ease_out, lay, mix, span, text_width

HOLD, SLIDE, GAP = 3.6, .3, .35
TOP, LEFT = 2, 3
WHITE, DARK = (255, 255, 255), (24, 20, 32)
_shown, _later = None, 0.0


def wait(seconds):
    """Keep new popups back for a while, so they do not cover something special."""
    global _later

    _later = time.monotonic() + seconds


def active():
    """Whether a popup is on its way or on the screen."""
    return bool(popups or _shown)


def clear():
    global _shown

    popups.clear()
    _shown = None


def _words(batch):
    if len(batch) == 1:
        return batch[0].icon, batch[0].name, batch[0].text
    names = ", ".join(achievement.name for achievement in batch[:2])
    more = len(batch) - 2
    return "★", f"{len(batch)} achievements earned", names + (f" and {more} more" if more > 0 else "")


def over(canvas):
    """Return the canvas with the popup on it. The given canvas is never changed."""
    global _shown

    if not active():
        return canvas
    from Scripts import functions as game

    now = time.monotonic()
    if _shown is None and now < _later:
        return canvas
    if _shown is None:
        # Several at once share one popup, so nothing blocks the view for long.
        batch = [popups.popleft() for _ in range(len(popups))]
        _shown = batch, now + (GAP if game.animations_enabled() else 0), False
    batch, began, heard = _shown
    since = now - began
    if since < 0:
        return canvas
    if not heard:
        _shown = batch, began, True
        game.sound("scene_trophy", channel="sfx")
    if since > SLIDE + HOLD + SLIDE:
        _shown = None
        return canvas
    return popup_canvas(canvas, batch, since, game.animations_enabled())


def popup_canvas(canvas, batch, since, animated=True):
    """Draw a batch without consuming queued achievements or starting a sound."""
    place = 1.0 if not animated else ease_out(span(since, 0, SLIDE)) - ease_in(span(since, SLIDE + HOLD, SLIDE * 2 + HOLD))
    icon, name, text = _words(batch)
    size = max(text_width(name) + text_width(icon) + 1, text_width(text), 24) + 8
    left, top = round(LEFT - (size + LEFT) * (1 - place)), TOP
    result = Canvas(canvas)
    right = left + size - 1
    glint = left + (since * 60) % 220 if animated else -99
    for row in range(top, top + 5):
        cells = result.rows[row - 1]
        for col in range(max(1, left), min(WIDTH, right) + 1):
            # Pictures shine through. Letters below would only mix with these.
            glyph, ink, back, _ = cells[col - 1]
            if glyph in ("▀", "▄") and ink:
                back = mix(ink, back or DARK, .5)
            result.put(row, col, " ")
            cells[col - 1] = " ", None, back and mix(back, DARK, .38), False
    result.box(top, left, top + 4, right, lambda row: GOLD, clear=False)
    for row in (top, top + 4):
        for col in range(max(1, left), min(WIDTH, right) + 1):
            glyph, ink, back, bold = result.rows[row - 1][col - 1]
            near = max(0, 1 - abs(col - glint) / 5)
            if near:
                result.rows[row - 1][col - 1] = glyph, mix(ink, WHITE, near), back, bold
    result.center_spans(top, left, right, [("┤ ", GOLD), ("Achievement" + ("s" if len(batch) > 1 else ""), WHITE, True), (" ├", GOLD)])
    for row, parts in ((top + 1, [(icon + " ", GOLD, True), (name, WHITE, True)]), (top + 2, [(text, INK)]),
                       (top + 3, [("Reward waits in the village", mix(GOLD, WHITE, .2))])):
        lay(result, row, left + (size - sum(text_width(part[0]) for part in parts)) // 2, parts)
    return result
