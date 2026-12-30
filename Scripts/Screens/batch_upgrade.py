"""Upgrade every eligible item of one gear category in a single purchase."""
from dataclasses import dataclass, replace
import math
import random
import time

from Scripts import functions as game
from Scripts.console_input import key
from Scripts.save_backups import backup_transaction
from Scripts.sort import ITEM_FILE_PATTERN
from Scripts.Screens import forge_scene as forge
from Scripts.Screens.canvas import Stage, play_frames, span
from Scripts.Screens.level_slider import Slide, type_number
from Scripts.Settings.key_labels import settings_key_label
from Scripts.player_colors import color_stops


@dataclass(frozen=True)
class Upgrade:
    category: str
    number: int
    name: str
    before: int
    gain: int
    cost: int
    icon: str
    rarity: str = "08"
    maximum: int = 1
    stat_name: str = ""
    stat_before: str = ""
    stat_after: str = ""
    substats: int = 0
    power: float = 0
    # The substats an upgrade added, as (color, value, name). Filled in once it is saved.
    rolled: tuple = ()

    @property
    def path(self):
        return game.PROJECT_ROOT / "Items" / self.category / f"item{self.number}.txt"


def category_numbers(category):
    folder = game.PROJECT_ROOT / "Items" / category
    return sorted(int(m[1]) for path in folder.glob("item*.txt") if (m := ITEM_FILE_PATTERN.fullmatch(path.name)))


def eligible_items(category):
    """Yield the items of one category that can still gain levels."""
    cap = game.max_item_level_for_player(category, game.player.level)
    for number in category_numbers(category):
        try:
            item = game.read_inventory_item(number, category)
        except (OSError, ValueError, TypeError, IndexError, OverflowError):
            # The inventory browser also excludes unreadable gear from actions.
            continue
        if item.level < cap:
            yield category, number, item, cap - item.level


def _stats(item, category, level, hero_level):
    value = game.item_stat_preview(item, category, level, hero_level=hero_level)
    if category == "Fragments":
        stat = game.normalize_fragment_stat(item.main_stat)
        # The card names the stat once, so the values carry only their unit.
        name = stat.removesuffix(" %").replace("Crit Damage", "Crit DMG")
        text = game.format_fragment_stat(stat, value)
        return name, text.split()[0]
    return "ATK" if category == "Weapons" else "DEF", game.format_number(value)


def quote(items, levels, *, hero_level=None):
    from Scripts.Screens.inventory_screen import inv_type_icon

    rows = []
    for category, number, item, remaining in items:
        gain = min(levels, remaining)
        target = item.level + gain
        stat_name, before = _stats(item, category, item.level, hero_level)
        substats = 0
        if category == "Fragments":
            substats = max(0, min(3, target // 5) - len(game.get_fragment_substats(item)))
        cost = game.item_upgrade_cost(item, category, gain, hero_level=hero_level)
        rows.append(Upgrade(category, number, item.name, item.level, gain, cost,
                            inv_type_icon(item) or "◆", getattr(item, "rarity", None) or ("03" if category == "Fragments" else "08"),
                            game.get_item_max_level(category), stat_name, before, _stats(item, category, target, hero_level)[1], substats,
                            0 if category == "Fragments" else game.item_stat_preview(item, category, target) - game.item_stat_preview(item, category, item.level)))
    return rows


def totals(rows):
    """Return the shared cost and the levels it buys."""
    return sum(row.cost for row in rows), sum(row.gain for row in rows)


def wallet(category):
    return game.player.dust if category == "Fragments" else game.player.money


def purchase(rows, levels, category):
    player = game.player
    cost, added = totals(rows)
    if not rows or cost > wallet(category):
        return False
    if quote(eligible_items(category), levels) != rows:
        return False

    # load_item reuses a single object per category. Save each before loading
    # the next, retaining originals because backup_transaction only groups backups.
    originals = {row.path: row.path.read_text(encoding="utf-8") for row in rows}
    previous = player.money, player.dust, player.gear_levels_added
    written = []
    with backup_transaction(game.PROJECT_ROOT):
        try:
            for row in rows:
                item = game.load_item(row.number, row.category)
                ok, cost = game.apply_item_upgrade(item, row.category, row.gain)
                if not ok or cost != row.cost or item.level != row.before + row.gain:
                    raise ValueError("Upgrade changed during purchase")
                written.append(row.path)
                game.save_item(row.number, row.category)
            game.record_lifetime(player, gear_levels_added=added)
            player.save()
        except Exception:
            player.money, player.dust, player.gear_levels_added = previous
            for path in written:
                game.write_file(path, originals[path])
            raise
        finally:
            game.refresh_player_core_stats()
    return True


def with_new_substats(rows):
    """Add the substats that upgraded fragments have just received."""
    return [replace(row, rolled=tuple(game.fragment_substat_labels(game.read_inventory_item(row.number, row.category), game.player.level)[-row.substats:]))
            if row.substats else row for row in rows]


def _resting_message(category):
    """Explain why nothing in this category can be upgraded."""
    names, single = forge.WORDS[category]
    if not category_numbers(category):
        return f"You have no {names} yet. Win battles to find some."
    cap, best = game.max_item_level_for_player(category, game.player.level), game.get_item_max_level(category)
    if cap >= best:
        return f"Every {single} has reached the maximum level, {best}."
    needed = game.required_player_level_for_item(cap + 1, category)
    return f"Every {single} is at your current limit, level {cap}.\nReach player level {needed} to go further."


def _most_affordable(items, limit, category):
    """Highest level step whose total cost fits the wallet, or 0."""
    best = 0
    for levels in range(1, limit + 1):
        if totals(quote(items, levels))[0] > wallet(category):
            break
        best = levels
    return best


def _clock():
    return time.monotonic() % 3600 if game.animations_enabled() else 0.0


def _cue(name, pitch=1.0, channel="sfx"):
    game.sound(name if pitch == 1 else f"{name} {pitch:.3f}", channel=channel)


def _clicked(event):
    return event.get("event") == "down" and event.get("button") == "left"


def _skip(wait):
    event = key(timeout=wait, mouse=getattr(game.setting, "mouse_controls", False))
    return _clicked(event) if isinstance(event, dict) else event != "TIMEOUT"


# Landing chimes climb a major pentatonic scale, so any count sounds in tune.
CHIMES = (1, 9 / 8, 5 / 4, 3 / 2, 5 / 3, 2)


def play_forging(stage, rows, category, page, recap, look):
    """Gather, three blows and a bloom that settles into the recap.

    Returns True when skipped before the finishing chord.
    """
    rate = max(.1, game.animation_rate())
    added = totals(rows)[1]
    backdrop = stage.shown

    def beat(seconds, paint):
        return play_frames(seconds / rate, lambda t: stage.show(paint(t)), skip=_skip)

    _cue("forge_gather")
    if beat(1.75, lambda t: forge.gather_canvas(backdrop, rows, category, page, t, _clock())):
        return True
    for strike in range(3):
        if beat(.3 if strike else .22, lambda t: forge.strike_canvas(rows, added, strike, "raise", t, _clock())):
            return True
        _cue(f"forge_strike_{strike + 1}", random.uniform(.985, 1.015))
        if beat(.34 if strike < 2 else .5, lambda t: forge.strike_canvas(rows, added, strike, "hit", t, _clock())):
            return True
    count, landed = min(len(rows), forge.RECAP_PAGE), 0
    _cue("forge_bloom")

    def bloom(t):
        nonlocal landed
        while landed < count and t >= forge.landing(landed, count):
            _cue("forge_chime", CHIMES[landed % len(CHIMES)])
            landed += 1
        return forge.bloom_canvas(rows, category, recap, t, _clock(), **look)
    beat(2.6, bloom)
    return False


def show_recap(stage, rows, category, recap, look):
    pages, page, hovered = math.ceil(len(rows) / forge.RECAP_PAGE), 0, False
    animated = game.animations_enabled()
    while True:
        stage.show(forge.recap_canvas(rows, category, recap, page, clock=_clock(), hovered=hovered, **look))
        pressed = key(timeout=.05 if animated else None, mouse=getattr(game.setting, "mouse_controls", False), hover=True)
        if isinstance(pressed, dict):
            hovered = forge.recap_target(pressed)
            if hovered and _clicked(pressed):
                return
            if pressed.get("event") == "wheel" and pressed.get("delta"):
                page = max(0, min(pages - 1, page + (-1 if pressed["delta"] > 0 else 1)))
            continue
        pressed = str(pressed).lower()
        if pressed in ("enter", "esc", game.bind.confirm.lower(), game.bind.back.lower()):
            _cue("map_left", channel="sound")
            return
        if pressed in ("left", "right") and pages > 1:
            page = (page + (1 if pressed == "right" else -1)) % pages
            _cue("map_switch2" if pressed == "right" else "map_switch3", channel="sound")


def run_batch_upgrade(category):
    items = list(eligible_items(category))
    limit = max((remaining for *_, remaining in items), default=1)
    levels, page, message, hovered = 1, 0, "", None
    animated = game.animations_enabled()
    mouse = getattr(game.setting, "mouse_controls", False)
    confirm = game.bind.confirm.lower()
    confirm_label = "Enter" if confirm == "enter" else f"Enter/{settings_key_label(confirm)}"
    empty = "" if items else _resting_message(category)
    stage, opened = Stage(), time.monotonic()
    rows = quote(items, levels)
    slide, typed, still = Slide(forge.TRACK), "", False
    if animated:
        _cue("forge_open")

    def draw():
        stage.show(forge.preview_canvas(
            rows, category, levels, limit, page, wallet(category), clock=_clock(), typed=typed,
            appear=span(time.monotonic(), opened, opened + .6) if animated else 1.0, message=message, hovered=hovered, empty=empty,
            confirm=confirm_label, back=settings_key_label(game.bind.back), number=game.format_number))

    while True:
        cost = totals(rows)[0]
        if not still:
            draw()
        still = False
        pressed = key(timeout=stage.pace(True) if animated else None, mouse=mouse, hover=True)
        wanted = levels
        if isinstance(pressed, dict):
            target = forge.preview_target(pressed)
            hovered = target if isinstance(target, str) else None
            part = slide.part(pressed, bool(rows) and _clicked(pressed) and isinstance(target, tuple))
            if part is not None:
                wanted = 1 + round(part * (limit - 1))
                if wanted == levels and not typed:
                    # The pointer moved within the same step, so nothing needs drawing.
                    still = True
                    continue
                typed, pressed = "", ""
            elif pressed.get("event") == "wheel" and pressed.get("delta"):
                up = pressed["delta"] > 0
                if target == "list":
                    pressed = "left" if up else "right"
                else:
                    pressed = "+" if up else "-"
            elif not _clicked(pressed):
                continue
            else:
                pressed = {"less": "-", "more": "+", "confirm": "enter", "most": "m", "back": "esc"}.get(target if isinstance(target, str) else None, "")
        elif not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        pressed = pressed.lower()
        if rows:
            typed, number, used = type_number(typed, pressed, confirm, game.bind.back.lower())
            if number is not None:
                best = _most_affordable(items, min(number, limit), category)
                if number > limit or best < number:
                    message = f"+{number} is more than any item can gain." if number > limit else f"You cannot afford +{number} yet."
                    message += f" Set to +{best}, your best for now." if best else ""
                    _cue("payment_failed", channel="sound")
                    number = max(1, best)
                else:
                    message = ""
                    _cue("map_switch2" if number >= levels else "map_switch3", channel="sound")
                if number != levels:
                    levels = number
                    rows = quote(items, levels)
            elif used:
                message = ""
            if used:
                continue
        if pressed in ("esc", game.bind.back.lower()):
            _cue("map_left", channel="sound")
            return False
        if not rows:
            if pressed in ("enter", confirm):
                return False
            continue
        if pressed in ("+", "=", "up"):
            wanted = levels + 1
        elif pressed in ("-", "down"):
            wanted = levels - 1
        elif pressed in ("left", "right"):
            pages = math.ceil(len(rows) / forge.PAGE)
            if pages > 1:
                page = (page + (1 if pressed == "right" else -1)) % pages
                _cue("map_switch2" if pressed == "right" else "map_switch3", channel="sound")
        elif pressed in ("enter", confirm):
            if cost > wallet(category):
                _cue("payment_failed", channel="sound")
                message = f"You need {game.format_number(cost - wallet(category))} more {'magic dust' if category == 'Fragments' else 'gold'}."
                continue
            try:
                completed = purchase(rows, levels, category)
            except (OSError, ValueError):
                _cue("error2", channel="sound")
                message = "Could not save the upgrades. Check your inventory first."
                continue
            if completed:
                break
            items = list(eligible_items(category))
            limit = max((remaining for *_, remaining in items), default=1)
            rows, page, levels = quote(items, 1), 0, 1
            empty = "" if items else _resting_message(category)
            message = "Your inventory changed. Review the new costs."
            continue
        elif pressed == "m":
            wanted = _most_affordable(items, limit, category)
            if not wanted:
                _cue("payment_failed", channel="sound")
                message = "You cannot afford one level for every item yet."
                continue
        if wanted != levels:
            kept = max(1, min(limit, wanted))
            if kept == levels:
                _cue("map_switch2_end", channel="sound")
            else:
                slide.tick(levels, kept, limit)
            if kept != levels:
                levels, message = kept, ""
                rows = quote(items, levels)

    rows = with_new_substats(rows)
    cost, added = totals(rows)
    label = forge.count_label(len(rows), category)
    game.d.inventory_result = f"{label} upgraded   ·   +{added} levels"
    recap = {"levels": added, "cost": cost, "left": wallet(category), "power": sum(row.power for row in rows),
             "substats": sum(row.substats for row in rows), "number": game.format_number}
    look = {"stops": color_stops(game.player), "back": settings_key_label(game.bind.back)}
    if not animated or play_forging(stage, rows, category, page, recap, look):
        # Skipped and reduced-motion upgrades still get their finishing chord.
        _cue("forge_bloom")
    show_recap(stage, rows, category, recap, look)
    return True
