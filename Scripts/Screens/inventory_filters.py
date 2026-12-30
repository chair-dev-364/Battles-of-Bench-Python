"""Character equipment filters over the inventory's live armoury."""
from contextlib import redirect_stdout
from io import StringIO
import time

from Scripts import character_equipment as gear, functions as api
from Scripts.console_input import key
from Scripts.Screens import character_gear_screen as picker
from Scripts.Screens.armoury import armoury
from Scripts.Screens.canvas import Stage, MINT, INK, MUTED, ROSE, hint, shorten
from Scripts.Screens.living import Layer, lay_over


def category_slot(category):
    if category == "Consumables":
        return category
    return next(slot for slot, group in gear.SLOT_CATEGORIES.items() if group == category)


def filtered_items(items, category, filters, equipped=None):
    """Keep the original file IDs even when the displayed order is different."""
    if not filters:
        return items
    if category == "Consumables":
        query = filters["query"].strip().casefold()
        return {n: item for n, item in items.items() if query in item.name.casefold()
                and (not filters["stock"] or item.quantity)}
    if equipped is None:
        equipped = gear.gear_snapshot(gear.gear_catalog(), gear.equipped_ids())
    slot = None if category == "Fragments" else category_slot(category)
    readable = {n: item for n, item in items.items() if not getattr(item, "load_error", None)}
    order = gear.filter_items(readable, slot, equipped, api.player.level, **filters)
    return {n: items[n] for n in order}


def edit_filters(items, category, current, *, search=False, marked=None):
    """Return a new view on Apply. Escape discards the entire draft."""
    from Scripts.Screens.inventory_screen import browser_order, browser_equipped_ids

    slot = category_slot(category)
    potions = category == "Consumables"
    defaults = {"query": "", **({"stock": False} if potions else picker.FILTER_DEFAULTS)}
    draft = dict(current or defaults)
    equipped = None if potions else gear.gear_snapshot(gear.gear_catalog(), gear.equipped_ids())
    worn = browser_equipped_ids(category)
    positions = picker.picker_filter_positions(slot, None)
    positions["search"] = (9, 85, 39)
    options = picker.picker_sort_options(slot)
    focus = "search" if search else next(iter(positions))
    before = draft["query"] if search else None
    pointer = (0, 0)
    stage = Stage()
    ink = picker.accent()
    told = dict(category=category)
    cached = None
    cleared = False
    api.sound("map_switch2")
    while True:
        state = (tuple(draft.items()), cleared)
        if cached != state:
            visible = filtered_items(items, category, {} if cleared else draft, equipped)
            order = browser_order(visible, category, worn)
            item = visible[order[0]] if order else None
            told.update(item=item, key=(order[0], item.name) if order else None)
            cached = state
        searching = before is not None
        output = StringIO()
        with redirect_stdout(output):
            value = draft["query"] + "▏" if searching else draft["query"] or "Search by name"
            edge = api.xf if focus == "search" else ink
            content = picker.fit_text(f"{ink}[/]  {api.xf}{value}", 35)
            picker.draw_character_card(*positions["search"], edge, content)
            picker.draw_picker_filters(slot, draft, None, ink, focus, pointer, positions)
        layer = Layer()
        layer.feed(output.getvalue())
        while True:
            animated = api.animations_enabled()
            canvas = armoury(time.monotonic() if animated else 0, told)
            canvas.center(6, 74, 124, "≡  Inventory filters", MINT, True)
            if marked is not None:
                excluded = len(marked.keys() - visible.keys())
                if excluded:
                    canvas.center(25, 44, 82, f"Applying unmarks {excluded} hidden", ROSE, True)
                elif not visible:
                    canvas.center(25, 44, 82, "Choose a filter with matches", ROSE)
                else:
                    canvas.center(25, 44, 82, f"Mass salvage · {len(marked)} marked", MUTED)
            canvas.center(26, 2, 40, f"{len(order)} of {len(items)} shown" if order else "No matches",
                          MINT if order else ROSE, True)
            if item:
                canvas.center(28, 2, 40, shorten(item.name, 37), INK)
            elif not order:
                canvas.center(28, 2, 40, "Try clearing a filter", MUTED)
            entries = (("Enter", "finish"), ("Esc", "undo search")) if searching else (
                ("↑ ↓ ← →", "move"), ("Enter", "select"), ("F", "apply"), ("Esc", "cancel"))
            hint(canvas, 34, 43, 124, entries, MINT)
            stage.show(lay_over(canvas, layer.marks()))
            event = key(timeout=.08 if animated else None, mouse=api.setting.mouse_controls, hover=True)
            if event not in (None, "TIMEOUT"):
                break
        if isinstance(event, dict):
            pointer = picker.coordinates(event)
            if not picker.is_click(event):
                continue
            hit = next((name for name, pos in positions.items() if picker.pointer_in(pointer, *pos)), None)
            if hit is None:
                continue
            focus, event, before = hit, "enter", None
        if before is not None:
            if event in ("esc", "enter"):
                if event == "esc":
                    draft["query"] = before
                before = None
            else:
                draft["query"] = picker.text_changed(draft["query"], event, 28)
                cleared = False
            continue
        pressed = event.lower()
        if pressed in ("esc", api.bind.back.lower()):
            api.sound("map_left")
            return current
        if pressed == "/":
            focus, before = "search", draft["query"]
            continue
        if pressed == "f":
            focus, pressed = "apply", "enter"
        if picker.is_confirm(pressed):
            if focus == "back":
                api.sound("map_left")
                return current
            if focus == "apply":
                if marked is not None and not visible:
                    api.sound("error2")
                    continue
                api.sound("confirm")
                return {} if cleared else draft
            if focus == "clear":
                draft, cleared = defaults.copy(), True
                api.sound("confirm")
            elif focus == "search":
                before = draft["query"]
            else:
                cleared = False
                picker.change_filter(draft, focus, options)
        else:
            move = api.menu_navigation_key(pressed)
            if move in ("left", "right", "up", "down"):
                target = picker.move_filter_focus(positions, focus, move)
                if target != focus:
                    focus = target
                    picker.navigation_sound(move in ("right", "down"))
