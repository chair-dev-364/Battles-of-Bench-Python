"""Slot pickers, loadouts, and stat inspection in the Character screen."""

import sys
from textwrap import wrap

from Scripts import character_equipment as gear
from Scripts import functions as api
from Scripts.console_input import key
from Scripts.player_colors import color_rows, color_stops
from Scripts.Screens.character_screen import (
    PORTRAIT, SET_BONUS_ROW, SET_BONUS_STRIDE, SET_COLORS, character_back_ink, character_pointer,
    character_tab_input, character_text, draw_character_button as menu_button, draw_character_card,
    draw_character_navigation, draw_character_panel, draw_character_sidebar, draw_character_title,
    draw_equipment_panels, equipment_excerpt, navigate_character_tab, pointer_in, read_character_key,
)
from Scripts.Screens.character_room import character_room
from Scripts.Screens.living import backed
from Scripts.Screens.inventory_screen import INVENTORY_RARITY_STYLES, inv_type_icon
from Scripts.Screens.terminal_frame import fit_text, terminal_frame
from Scripts.Settings.tabs import draw_tab_bar, tab_at


SLOTS = tuple(gear.SLOT_CATEGORIES)
SET_ORDER = tuple(api.FRAGMENT_SETS)
EQUIPMENT_COLUMNS = (
    (("Bracelet", 11), ("Necklace", 15), ("Ring", 19), ("Loadouts", 23)),
    (("Weapon", 16), ("Helmet", 31)),
    (("Fragment sets", 16), ("Armor", 31)),
)
PICKER_PAGE_SIZE = 5
PICKER_LIST_COL = 85
PICKER_SEARCH_ROW = 12
PICKER_LIST_ROW = 15
PICKER_SCROLL_COL = 125
PICKER_LIST_WIDTH = 39
TAB_ROW = 9
TAB_WIDTH = 26
PICKER_TAB_ROW = 8
PICKER_TABS = ("◇ Equipment", "≡ Filters")
LOADOUT_TABS = ("↶ Apply", "+ Save current", "✎ Rename", "× Delete")
LOADOUT_TAB_WIDTH = 19
LOADOUT_FIRST_ROW = 13
SLOT_ICONS = {"Weapon": "⚔", "Helmet": "⛑️", "Armor": "◇", "Bracelet": "◉", "Necklace": "♢", "Ring": "◌"}
STAT_ICONS = {"total_dmg": "⚔", "total_def": "◇", "total_hp": "♥",
              "crit_rate": "✦", "crit_damage": "✷", "speed": "➟"}
STAT_COLORS = ((255, 219, 187), (173, 216, 225), (255, 203, 204),
               (255, 222, 159), (217, 173, 240), (186, 243, 219))
SORT_OPTIONS = (("Name", None), *((label, field) for label, field, _ in gear.STAT_FIELDS))
FILTER_SORT_ICONS = {**STAT_ICONS, None: "≡", "rarity": "☆", "level": "⌬"}
FILTER_DEFAULTS = dict(eligible=False, locked=False, matching=False, sort_stat=None, descending=None)
FILTER_TOGGLES = {"eligible": "✓ Can equip", "locked": "◆ Locked items", "matching": "◇ Matches equipped set"}
FILTER_ACTIONS = (("apply", "Apply filters"), ("clear", "Clear filters"), ("back", "← Back"))
MANAGEMENT_ACCENT = (186, 243, 219)
STAT_TITLES = {
    "total_dmg": "Attack", "total_def": "Defence", "total_hp": "Health",
    "crit_rate": "Crit rate", "crit_damage": "Crit damage", "speed": "Speed",
}


def accent():
    return api.rgb(*MANAGEMENT_ACCENT)


def item_name(item):
    return item.name if item is not None else "Empty slot"


def controls(entries, ink=None):
    ink = ink or accent()
    highlighted = []
    for key_name, action in entries:
        is_back = action in ("Back", "Cancel")
        key_ink = api.xf if is_back else ink
        action_ink = api.xf
        highlighted.append(f"{key_ink}{api.bold}{key_name}{api.reset} {action_ink}{api.italic}{action}{api.reset}")
    return f"{api.x7} · ".join(highlighted)


def confirm_label():
    confirm = api.bind.confirm.upper()
    return "Enter" if confirm == "ENTER" else f"Enter/{confirm}"


def management_tab_left(count, width):
    total_width = count * width if isinstance(width, int) else sum(width)
    return 42 + (85 - (total_width + count - 1)) // 2


def draw_management_tabs(labels, selected, colors=None, *, width=TAB_WIDTH, row=TAB_ROW, pointer=(0, 0)):
    left = management_tab_left(len(labels), width)
    x, y = pointer
    hovered = tab_at(x - 1, y - 1, len(labels), row=row, left=left, width=width)
    inactive_edge = api.x7 if colors is None else None
    colors = colors or (MANAGEMENT_ACCENT,) * len(labels)
    draw_tab_bar(labels, selected, colors, row=row, left=left, width=width, hovered=hovered,
                 inactive_edge=inactive_edge)


def selected_tab(event, pressed, current, count, *, width=TAB_WIDTH, row=TAB_ROW):
    if pressed in ("tab", "shift/tab"):
        return (current + (1 if pressed == "tab" else -1)) % count
    if is_click(event):
        x, y = coordinates(event)
        return tab_at(x - 1, y - 1, count, row=row, left=management_tab_left(count, width), width=width)
    return None


def controls_pill(entries, ink, *, row=34):
    draw_character_card(row, 44, 80, ink, fit_text(controls(entries, ink), 76))


def draw_management_panel(tab, *, center_portrait=False, pointer=(0, 0)):
    draw_character_title()
    draw_character_sidebar(tab, color_rows(color_stops(api.player), len(PORTRAIT)),
                           center_portrait=center_portrait, pointer=pointer)
    for row in range(7, 37):
        character_text(row, 42, "", 85)


def read_event(tab, *, nested=True):
    event = read_character_key(tab, reader=key)
    pressed = character_tab_input(event, tab)
    if pressed in ("esc", api.bind.back.lower()) and nested:
        api.sound("map_left")
        return event, "back"
    if navigate_character_tab(pressed, tab):
        return event, "leave"
    return event, pressed


def navigation_sound(forward):
    api.sound("map_switch2" if forward else "map_switch3")


def coordinates(event):
    if isinstance(event, dict):
        return character_pointer(event)
    return 0, 0


def is_click(event):
    return (isinstance(event, dict) and event.get("event") in ("down", "double")
            and event.get("button") == "left")


def is_confirm(pressed):
    return pressed in ("enter", api.bind.confirm.lower())


def text_changed(text, event, limit):
    if event == "backspace":
        return text[:-1]
    if event == "ctrl/a":
        return ""
    if event == "space":
        event = " "
    if isinstance(event, str) and len(event) == 1 and event.isprintable() and len(text) < limit:
        return text + event
    return text


def stat_text(value, unit=""):
    return api.format_number(api.compact_number(round(value, 2))) + unit


def delta_text(value, unit):
    value = round(value, 2)
    if not value:
        return f"{api.x7}—"
    ink, sign = (api.xa, "+") if value > 0 else (api.xlred, "−")
    return f"{ink}{sign}{stat_text(abs(value), ' pp' if unit == '%' else unit)}"


def draw_stat_comparison(before, after, *, top=20, col=84, width=39, ink=None):
    character_text(top, col, f"{ink or accent()}{api.bold}↗ Build changes", width)
    for offset, ((label, field, unit), values) in enumerate(zip(gear.STAT_FIELDS, STAT_COLORS), start=1):
        base = stat_text(before[field], unit)
        target = stat_text(after[field], unit)
        delta = delta_text(after[field] - before[field], unit)
        metric = f"{STAT_ICONS[field]} {label}"
        comparison = f"{base} → {target}  {delta}"
        available = width - api.visible_len(metric) - 1
        if api.visible_len(comparison) > available:
            comparison = f"{base}→{target} {delta}"
        if api.visible_len(comparison) > available:
            comparison = f"{target} {delta}"
        label_room = max(api.visible_len(metric), width - api.visible_len(comparison) - 1)
        title = fit_text(api.rgb(*values) + metric, label_room)
        character_text(top + offset, col, f"{title} {api.xf}{comparison}", width)


def set_changes(before, after):
    old, new = before["active_sets"], after["active_sets"]
    gained = [f"+ {label} · {after['set_effects'][label]}" for label in new if label not in old]
    lost = [f"− {label} · {before['set_effects'][label]}" for label in old if label not in new]
    return gained + lost


def draw_equipment_overview(focus, notice, pointer=(0, 0)):
    mark = f"{accent()}› {api.xf}"
    with terminal_frame():
        hovered = overview_target(pointer)
        draw_character_sidebar(2, color_rows(color_stops(api.player), len(PORTRAIT)), pointer=pointer)
        draw_equipment_panels(focus, hovered)
        for row in range(8, 37):
            character_text(row, 83, " ", 1)
        for index, slot in enumerate(api.FRAGMENT_SLOTS):
            item = api.FRAGMENT_EQUIPPED_OBJECTS[slot]
            row = 10 + index * 4
            edge = api.xf if hovered == slot else accent() if focus == slot else api.x7
            character_text(row, 21, (mark if focus == slot else api.x7) + slot, 18)
            label = item_name(item if getattr(item, "name", None) else None)
            draw_character_card(row + 1, 21, 18, edge,
                                f"{api.xf}{fit_text(equipment_excerpt(label, 14), 14)}")
        prefix = "› " if focus == "Loadouts" else ""
        menu_button(22, 21, 18, f"{prefix}[L] Loadouts",
                    accent() if focus == "Loadouts" else api.x7, pointer=pointer, bold_label=False)
        character_text(7, 44, "", 39)
        character_text(7, 84, f"{accent()}{notice}" if notice else "", 42)


def overview_target(pointer):
    x, y = pointer
    if 42 <= x <= 82 and 8 <= y <= 25:
        return "Weapon"
    if 84 <= x <= 126 and 8 <= y <= 25:
        return "Fragment sets"
    if 42 <= x <= 82 and 26 <= y <= 36:
        return "Helmet"
    if 84 <= x <= 126 and 26 <= y <= 36:
        return "Armor"
    if 21 <= x <= 38:
        for index, slot in enumerate(api.FRAGMENT_SLOTS):
            if 10 + index * 4 <= y <= 13 + index * 4:
                return slot
        if 22 <= y <= 24:
            return "Loadouts"
    return None


def move_equipment_focus(choice, direction):
    for column, choices in enumerate(EQUIPMENT_COLUMNS):
        for index, (key_name, row) in enumerate(choices):
            if key_name != choice:
                continue
            if direction in ("up", "down"):
                next_index = index + (-1 if direction == "up" else 1)
                return choices[next_index][0] if 0 <= next_index < len(choices) else choice
            if direction in ("left", "right"):
                neighbor = column + (-1 if direction == "left" else 1)
                if 0 <= neighbor < len(EQUIPMENT_COLUMNS):
                    return min(EQUIPMENT_COLUMNS[neighbor], key=lambda item: abs(item[1] - row))[0]
            return choice
    return choice


def equipment_management():
    choice = "Weapon"
    notice = ""
    pointer = (0, 0)
    while True:
        draw_equipment_overview(choice, notice, pointer)
        event, pressed = read_event(2, nested=False)
        if isinstance(event, dict):
            pointer = coordinates(event)
        if pressed == "leave":
            return
        bonus = None
        if is_click(event):
            target = overview_target(pointer)
            if target is None:
                continue
            choice, pressed = target, "enter"
            if choice == "Fragment sets":
                bonus = clicked_fragment_bonus(event)
        elif not is_confirm(pressed):
            shortcut = {"l": "Loadouts", "g": "Fragment sets"}.get(pressed)
            if shortcut:
                choice, pressed = shortcut, "enter"
        if is_confirm(pressed):
            api.sound("map_switch2" if is_click(event) else "map_right")
            if choice == "Loadouts":
                leave, notice = loadout_screen()
            elif bonus:
                slot, set_name = bonus
                leave, notice = gear_picker(slot, set_name)
            elif choice == "Fragment sets":
                leave, notice = fragment_sets_screen()
            else:
                leave, notice = gear_picker(choice)
            if leave:
                return
        else:
            move = api.menu_navigation_key(pressed)
            target = move_equipment_focus(choice, move)
            if target != choice:
                navigation_sound(move in ("down", "right"))
                choice, notice = target, ""


def picker_options(catalog, slot, equipped, level, filters, set_name):
    options = gear.filter_gear(catalog, slot, equipped, level, set_name=set_name, **filters)
    if equipped[slot] is not None and set_name is None and not any(
        filters[name] for name in ("query", "eligible", "locked", "matching")
    ):
        options.append(None)
    return options


def gear_ink(item, fallback):
    if item is None:
        return fallback
    _, rgb = INVENTORY_RARITY_STYLES.get(getattr(item, "rarity", None), ("", None))
    return api.rgb(*rgb) if rgb else fallback


def gear_icon(slot, item):
    return (inv_type_icon(item) or SLOT_ICONS[slot]) if item is not None else SLOT_ICONS[slot]


def picker_sort_options(slot):
    if slot == "Consumables":
        return ()
    extra = ("Level", "level") if slot in api.FRAGMENT_SLOTS else ("Rarity", "rarity")
    return (*SORT_OPTIONS, extra)


def picker_filter_positions(slot, set_name):
    positions = {"eligible": (14, 44, 39), "locked": (17, 44, 39)}
    if slot in api.FRAGMENT_SLOTS and set_name is None:
        positions["matching"] = (20, 44, 39)
    for index in range(len(picker_sort_options(slot))):
        row, col = divmod(index, 2)
        positions[index] = (14 + row * 3, 85 + col * 20, 19)
    positions["order"] = (26, 85, 39)
    for index, (action, _) in enumerate(FILTER_ACTIONS):
        positions[action] = (30, 44 + index * 27, 26)
    if slot == "Consumables":
        positions = {"stock": positions["eligible"], **{a: positions[a] for a, _ in FILTER_ACTIONS}}
    return positions


def move_filter_focus(positions, focused, direction):
    row, col, width = positions[focused]
    center = col * 2 + width - 1
    horizontal = direction in ("left", "right")
    sign = -1 if direction in ("left", "up") else 1
    candidates = []
    for target, (other_row, other_col, other_width) in positions.items():
        dx = other_col * 2 + other_width - 1 - center
        dy = other_row - row
        if horizontal:
            distance, offset = sign * dx, abs(dy)
            aligned = row == other_row
        else:
            distance, offset = sign * dy, abs(dx)
            aligned = max(col, other_col) < min(col + width, other_col + other_width)
        if distance > 0:
            candidates.append(((not aligned, distance, offset), target))
    return min(candidates, key=lambda entry: entry[0])[1] if candidates else focused


def picker_order(filters):
    order = filters["descending"]
    return filters["sort_stat"] is not None if order is None else order


def change_filter(draft, filter_focus, sort_options):
    if filter_focus == "order":
        draft["descending"] = not picker_order(draft)
        navigation_sound(draft["descending"])
    elif isinstance(filter_focus, int):
        previous = next(i for i, (_, field) in enumerate(sort_options)
                        if field == draft["sort_stat"])
        draft["sort_stat"] = sort_options[filter_focus][1]
        navigation_sound(filter_focus >= previous)
    else:
        draft[filter_focus] = not draft[filter_focus]
        navigation_sound(draft[filter_focus])


def draw_picker_filters(slot, filters, set_name, ink, focused, pointer, positions):
    character_text(13, 44, f"{ink}{api.bold}Show only", 39)
    toggles = {"stock": "In stock"} if slot == "Consumables" else FILTER_TOGGLES
    for field, label in toggles.items():
        if field not in positions:
            continue
        active = field == focused
        before, after, state = ("──", "", "On") if filters[field] else ("", "──", "Off")
        state_ink = accent() if filters[field] else api.x7
        content = fit_text(f"{ink}{'› ' if active else '  '}{api.xf}{label}", 27)
        switch = f"{api.x8}{before}{state_ink}●{api.x8}{after} {state_ink}{state:>3}"
        edge = api.xf if active else ink if pointer_in(pointer, *positions[field]) else api.x7
        draw_character_card(*positions[field], edge, f"{content} {switch}")
    if set_name:
        character_text(22, 46, f"{api.rgb(*SET_COLORS[set_name])}◇ {set_name} pieces only", 35)

    if "order" in positions:
        character_text(13, 85, f"{ink}{api.bold}Sort by", 39)
        for index, (label, field) in enumerate(picker_sort_options(slot)):
            active = index == focused
            selected = field == filters["sort_stat"]
            icon = FILTER_SORT_ICONS[field]
            mark = "✓ " if selected else "  "
            text = f"{ink}{mark}{icon} {api.xf}{api.bold if active else ''}{label}"
            edge = api.xf if active else ink if pointer_in(pointer, *positions[index]) else api.x7
            draw_character_card(*positions[index], edge, fit_text(text, 15))

        field = filters["sort_stat"]
        first, last = {"rarity": ("Common first", "Divine first"), None: ("A–Z", "Z–A")}.get(
            field, ("Lowest first", "Highest first"))
        order = last if picker_order(filters) else first
        active = focused == "order"
        mark = f"{ink}› " if active else "  "
        edge = api.xf if active else ink if pointer_in(pointer, *positions["order"]) else api.x7
        draw_character_card(*positions["order"], edge,
                            fit_text(f"{mark}{ink}{api.bold}Order:{api.reset} {api.xf}{order} ↕", 35))
    for action, label in FILTER_ACTIONS:
        mark = "› " if action == focused else "  "
        row, col, width = positions[action]
        menu_button(row, col, width, mark + label, ink if action == "apply" else api.xf, pointer=pointer)


def draw_picker_items(slot, items, ids, options, index, pointer, ink):
    page = index // PICKER_PAGE_SIZE
    start = page * PICKER_PAGE_SIZE
    for offset, item_id in enumerate(options[start:start + PICKER_PAGE_SIZE]):
        focused = start + offset == index
        row = PICKER_LIST_ROW + offset * 3
        hovered = pointer_in(pointer, row, PICKER_LIST_COL, PICKER_LIST_WIDTH)
        item = items.get(item_id)
        rarity = gear_ink(item, ink)
        edge = ink if focused else api.xf if hovered else api.x7
        required = gear.required_level(slot, item)
        marker = "✓" if item_id == ids[slot] else "›" if focused else " "
        badge = f"↑{item.level}" if item else ""
        if item and item.locked:
            badge = f"◆ {badge}"
        if required > api.player.level:
            badge = f"× {badge}"
        badge_width = api.visible_len(badge)
        style = api.bold if focused else ""
        name = f"{rarity}{gear_icon(slot, item)} {api.xf}{style}{item_name(item) if item else 'Unequip this slot'}"
        body = fit_text(f"{rarity}{marker} {name}", 34 - badge_width) + f" {rarity if focused else api.x7}{badge}"
        draw_character_card(row, PICKER_LIST_COL, PICKER_LIST_WIDTH, edge, body)
    if not options:
        character_text(16, 87, f"{api.xf}No matching equipment", 35)
        guide = "Clear the search or change filters." if items else "Find gear for this slot in battles."
        character_text(18, 87, f"{api.x7}{guide}", 35)


def draw_build_change_pill(current, after, ink):
    entries = []
    for ((label, field, unit), values) in zip(gear.STAT_FIELDS, STAT_COLORS):
        change = round(after[field] - current[field], 2)
        if change:
            metric = f"{STAT_ICONS[field]} {label}"
            entries.append((api.rgb(*values), metric, stat_text(after[field], unit), delta_text(change, unit)))
    lines = []
    if entries:
        total_width = max(len(total) for _, _, total, _ in entries)
        delta_width = max(api.visible_len(delta) for _, _, _, delta in entries)
        for color, metric, total, delta in entries:
            dots = "·" * max(1, 31 - api.visible_len(metric) - total_width - delta_width)
            delta_align = " " * (delta_width - api.visible_len(delta))
            lines.append(f"{color}{metric} {api.x8}{dots} {api.xf}{total:>{total_width}}  {delta_align}{delta}")
    else:
        lines.append(f"{api.x7}Combat stats stay the same.")
    lines.extend((api.xa if change.startswith("+") else api.xlred) + change
                 for change in set_changes(current, after))
    draw_character_panel(44, 39, lambda _row: ink, title="↗ Build changes",
                         top=PICKER_SEARCH_ROW, bottom=PICKER_SEARCH_ROW + 1 + len(lines))
    for row, line in enumerate(lines, start=PICKER_SEARCH_ROW + 1):
        character_text(row, 46, line, 35)


def picker_scrollbar(count, index):
    height = PICKER_PAGE_SIZE * 3
    pages = max(1, (count + PICKER_PAGE_SIZE - 1) // PICKER_PAGE_SIZE)
    thumb = min(height, max(2, round(height * PICKER_PAGE_SIZE / max(PICKER_PAGE_SIZE, count))))
    travel = height - thumb
    start = round(travel * (index // PICKER_PAGE_SIZE) / max(1, pages - 1))
    return height, thumb, travel, start, pages


def picker_action(slot, ids, item_id, item, has_options):
    if not has_options:
        return "No matching equipment", False
    if item_id == ids[slot]:
        return "Equipped", False
    required = gear.required_level(slot, item)
    if required > api.player.level:
        return f"Requires level {required}", False
    return ("Unequip" if item is None else "Equip"), True


def draw_picker(slot, catalog, equipped, ids, options, index, filters, set_name, notice, searching,
                tab=0, pointer=(0, 0), filter_focus="eligible", filter_positions=None):
    ink = accent()
    with terminal_frame():
        selection_pointer = (0, 0) if searching else pointer
        draw_management_panel(2, center_portrait=True, pointer=selection_pointer)
        draw_management_tabs(PICKER_TABS, tab, row=PICKER_TAB_ROW, pointer=selection_pointer)
        if tab == 1:
            positions = filter_positions if filter_positions is not None else picker_filter_positions(slot, set_name)
            draw_picker_filters(slot, filters, set_name, ink, filter_focus, pointer, positions)
            controls_pill((("↑ ↓ ← →", "Move"), (confirm_label(), "Select"), ("Esc", "Back")), ink)
            return

        query = filters["query"]
        search_text = (query + "▏") if searching else (query or "Search by name")
        clear_search = bool(query) and not searching
        lens = "" if query else "⌕ "
        search = f"{ink}[/] {lens}{api.xf}{search_text}"
        search = (fit_text(search, PICKER_LIST_WIDTH - 7) + f" {ink}× " if clear_search
                  else fit_text(search, PICKER_LIST_WIDTH - 4))
        search_hover = pointer_in(pointer, PICKER_SEARCH_ROW, PICKER_LIST_COL, PICKER_LIST_WIDTH)
        draw_character_card(PICKER_SEARCH_ROW, PICKER_LIST_COL, PICKER_LIST_WIDTH,
                            ink if searching else api.xf if search_hover else api.x7, search)

        items = catalog[slot]
        option = items.get(options[index]) if options else None
        height, thumb, _, start, pages = picker_scrollbar(len(options), index)
        page = index // PICKER_PAGE_SIZE
        draw_picker_items(slot, items, ids, options, index, selection_pointer, ink)
        if pages > 1:
            for offset in range(height):
                on_thumb = start <= offset < start + thumb
                character_text(PICKER_LIST_ROW + offset, PICKER_SCROLL_COL,
                               (ink + "┃") if on_thumb else (api.x7 + "│"), 1)
        if options:
            current = gear.build_stats(api.player.level, equipped)
            after = gear.build_stats(api.player.level, {**equipped, slot: option})
            draw_build_change_pill(current, after, ink)

        selected_id = options[index] if options else None
        action, can_apply = picker_action(slot, ids, selected_id, option, bool(options))
        enter = "⏎" if sys.platform == "darwin" else "Enter"
        if searching:
            menu_button(31, 44, 32, f"{enter} Apply search", accent(), pointer=pointer)
            menu_button(31, 77, 22, "Esc Cancel", api.xf, pointer=pointer)
            hints = (("Type", "Search by name"), ("⌫", "Erase"), ("Esc", "Cancel"))
        else:
            menu_button(31, 44, 32, f"{enter} {action}" if can_apply else action, ink,
                        enabled=can_apply, pointer=pointer)
            menu_button(31, 77, 22, "← Back", api.xf, pointer=pointer)
            menu_button(31, 100, 12, "‹ Prev", api.xf, enabled=page > 0, pointer=pointer)
            menu_button(31, 113, 11, "Next ›", api.xf, enabled=page + 1 < pages, pointer=pointer)
            hints = (("↑ ↓", "Select"), ("← →", "Page"), ("Tab", "Switch view"))
            if can_apply:
                hints += ((confirm_label(), action),)
        if notice:
            character_text(30, 44, f"{api.xlred}{notice}", 80)
        controls_pill(hints, ink)


@backed(character_room, page=2, sub=True)
def gear_picker(slot, set_name=None):
    catalog = gear.gear_catalog()
    ids = gear.equipped_ids()
    equipped = gear.gear_snapshot(catalog, ids)
    filters = {"query": "", **FILTER_DEFAULTS}
    draft = filters.copy()
    filter_focus = "eligible"
    filter_positions = picker_filter_positions(slot, set_name)
    sort_options = picker_sort_options(slot)
    index, tab = 0, 0
    search_before = None
    pointer = (0, 0)
    scrollbar_grab = None
    notice = ""
    ranked_for = None
    while True:
        ranking_key = (api.player.level, tuple(filters.items()))
        if ranking_key != ranked_for:
            options = picker_options(catalog, slot, equipped, api.player.level, filters, set_name)
            ranked_for = ranking_key
        index = min(index, max(0, len(options) - 1))
        searching = search_before is not None
        draw_picker(slot, catalog, equipped, ids, options, index, draft if tab == 1 else filters,
                    set_name, notice, searching, tab, pointer, filter_focus, filter_positions)
        if searching:
            raw = read_character_key(2, reader=key)
            if isinstance(raw, dict):
                pointer = coordinates(raw)
                if raw.get("event") == "move":
                    continue
            if is_click(raw):
                x, y = coordinates(raw)
                if 31 <= y <= 33:
                    raw = "enter" if 44 <= x <= 75 else "esc" if 77 <= x <= 98 else raw
            if raw == "esc":
                filters["query"] = search_before
                search_before = None
                api.sound("map_left")
            elif raw == "enter":
                search_before = None
                api.sound("confirm")
            else:
                filters["query"] = text_changed(filters["query"], raw, 28)
            index, notice = 0, ""
            continue

        event, pressed = read_event(2)
        if isinstance(event, dict):
            pointer = coordinates(event)
        if pressed == "leave":
            return True, ""
        if pressed == "back":
            if tab == 1:
                tab = 0
                continue
            return False, ""
        next_tab = selected_tab(event, pressed, tab, len(PICKER_TABS), row=PICKER_TAB_ROW)
        if next_tab is not None:
            if tab != next_tab:
                navigation_sound(next_tab > tab)
                if next_tab == 1:
                    draft = filters.copy()
                    filter_focus = "eligible"
            tab, notice, scrollbar_grab = next_tab, "", None
            continue
        if tab == 1:
            if is_click(event):
                x, y = coordinates(event)
                hit = next((name for name, (row, col, width) in filter_positions.items()
                            if row <= y <= row + 2 and col <= x < col + width), None)
                if hit is not None:
                    filter_focus, pressed = hit, "enter"
            move = api.menu_navigation_key(pressed)
            if is_confirm(pressed):
                if filter_focus == "apply":
                    filters = draft
                    tab, index = 0, 0
                    api.sound("confirm")
                elif filter_focus == "clear":
                    draft.update(FILTER_DEFAULTS)
                    api.sound("confirm")
                elif filter_focus == "back":
                    tab = 0
                    api.sound("map_left")
                else:
                    change_filter(draft, filter_focus, sort_options)
            elif move in ("left", "right", "up", "down"):
                target = move_filter_focus(filter_positions, filter_focus, move)
                if target != filter_focus:
                    filter_focus = target
                    navigation_sound(move in ("right", "down"))
            continue
        if isinstance(event, dict):
            x, y = coordinates(event)
            in_list = (PICKER_LIST_COL <= x < PICKER_LIST_COL + PICKER_LIST_WIDTH
                       and PICKER_LIST_ROW <= y < PICKER_LIST_ROW + 3 * PICKER_PAGE_SIZE)
            mouse_event = event.get("event")
            if mouse_event == "up":
                scrollbar_grab = None
            height, thumb, travel, start, pages = picker_scrollbar(len(options), index)
            on_scrollbar = x == PICKER_SCROLL_COL and PICKER_LIST_ROW <= y < PICKER_LIST_ROW + height
            if pages > 1 and event.get("button") == "left" and (
                (mouse_event == "down" and on_scrollbar)
                or (mouse_event == "drag" and scrollbar_grab is not None)
            ):
                position = y - PICKER_LIST_ROW
                if mouse_event == "down":
                    scrollbar_grab = position - start if start <= position < start + thumb else thumb // 2
                if travel:
                    progress = max(0, min(travel, position - scrollbar_grab))
                    target = round(progress * (pages - 1) / travel) * PICKER_PAGE_SIZE
                    if target != index:
                        navigation_sound(target > index)
                    index = target
                    notice = ""
                continue
            if mouse_event == "move":
                continue
            if event.get("event") == "wheel" and in_list:
                pressed = "up" if event.get("delta", 0) > 0 else "down"
        if is_click(event):
            x, y = coordinates(event)
            if (PICKER_SEARCH_ROW <= y < PICKER_SEARCH_ROW + 3
                    and PICKER_LIST_COL <= x < PICKER_LIST_COL + PICKER_LIST_WIDTH):
                on_clear = y == PICKER_SEARCH_ROW + 1 and x >= PICKER_LIST_COL + PICKER_LIST_WIDTH - 5
                pressed = "clear search" if on_clear and filters["query"] else "/"
            elif 31 <= y <= 33:
                if 77 <= x <= 98:
                    api.sound("map_left")
                    return False, ""
                if 44 <= x <= 75:
                    item_id = options[index] if options else None
                    option = catalog[slot].get(item_id)
                    _, can_apply = picker_action(slot, ids, item_id, option, bool(options))
                    if not can_apply:
                        continue
                    pressed = "enter"
                elif 100 <= x <= 111:
                    pressed = "left"
                elif 113 <= x <= 123:
                    pressed = "right"
            elif in_list:
                target = index // PICKER_PAGE_SIZE * PICKER_PAGE_SIZE + (y - PICKER_LIST_ROW) // 3
                if target < len(options):
                    if event["event"] != "double":
                        navigation_sound(target >= index)
                    index, notice = target, ""
                    if event["event"] == "double":
                        pressed = "enter"

        if is_confirm(pressed):
            if not options:
                continue
            item_id = options[index]
            if item_id == ids[slot]:
                notice = "Already equipped."
                api.sound("error2")
                continue
            try:
                gear.apply_equipment({slot: item_id}, api.player.level)
            except (OSError, ValueError) as error:
                notice = str(error) or "Couldn't save the equipment change."
                api.sound("error2")
                continue
            api.sound("unequip" if item_id is None else "equip_1")
            return False, f"{slot} {'unequipped' if item_id is None else 'equipped'}."
        if pressed == "/":
            api.sound("map_switch2" if is_click(event) else "map_right")
            search_before = filters["query"]
        elif pressed == "clear search":
            navigation_sound(False)
            filters["query"] = ""
            index, notice = 0, ""
        else:
            move = api.menu_navigation_key(pressed)
            if move in ("left", "right"):
                page = index // PICKER_PAGE_SIZE
                next_page = page + (-1 if move == "left" else 1)
                if 0 <= next_page * PICKER_PAGE_SIZE < len(options):
                    navigation_sound(move == "right")
                    index, notice = next_page * PICKER_PAGE_SIZE, ""
            elif move in ("up", "down"):
                step = -1 if move == "up" else 1
                target = max(0, min(len(options) - 1, index + step))
                if target != index:
                    navigation_sound(move == "down")
                    index, notice = target, ""


def draw_loadout_preview(record, catalog, equipped, current_ids, ink):
    target = equipped
    problems = {}
    target_ids = current_ids
    if record:
        target_ids, problems = gear.resolve_loadout(record, catalog, api.player.level)
        target = gear.gear_snapshot(catalog, target_ids)
    draw_character_panel(84, 40, lambda _row: ink, title="◇ Build preview", top=13, bottom=29)
    character_text(14, 86, f"{ink}{api.bold}{record['name'] if record else 'Current equipment'}", 36)
    for offset, slot in enumerate(SLOTS, start=15):
        item = target[slot]
        changed = current_ids[slot] != target_ids.get(slot)
        mark = "→" if changed else " "
        label_ink = gear_ink(item, api.xf)
        label = item_name(item)
        if slot in problems:
            mark, label_ink = "×", api.xlred
            label = problems[slot] + " · " + record["gear"][slot]["name"]
        category = fit_text(f"{api.x7}{SLOT_ICONS[slot]} {slot}", 12)
        character_text(offset, 86, f"{ink}{mark} {category}{label_ink}{equipment_excerpt(label, 22)}", 36)
    before = gear.build_stats(api.player.level, equipped)
    if problems:
        character_text(23, 86, f"{api.xlred}Unavailable pieces", 36)
        character_text(25, 86, f"{api.x7}Save an updated build to use it.", 36)
    elif record:
        after = gear.build_stats(api.player.level, target)
        draw_stat_comparison(before, after, top=21, col=86, width=36, ink=ink)
        changes = set_changes(before, after)
        if changes:
            character_text(28, 86, (api.xa if changes[0].startswith("+") else api.xlred) + " · ".join(changes), 36)
    else:
        character_text(21, 86, f"{ink}{api.bold}◇ Combat stats", 36)
        for row, ((label, field, unit), values) in enumerate(zip(gear.STAT_FIELDS, STAT_COLORS), start=22):
            metric = fit_text(f"{api.rgb(*values)}{STAT_ICONS[field]} {label}", 17)
            character_text(row, 86, f"{metric}{api.xf}{stat_text(before[field], unit)}", 36)
    return problems


def draw_loadouts(selected, catalog, equipped, current_ids, notice, edit, tab=0, pointer=(0, 0)):
    loadouts = api.player.loadouts
    record = loadouts[selected]
    ink = accent()
    with terminal_frame():
        selection_pointer = pointer if edit is None else (0, 0)
        draw_management_panel(2, center_portrait=True, pointer=selection_pointer)
        draw_management_tabs(LOADOUT_TABS, tab, width=LOADOUT_TAB_WIDTH,
                             pointer=selection_pointer)
        for index, build in enumerate(loadouts):
            focused = index == selected
            title = build["name"] if build else "Empty slot"
            marker = "› " if focused else "  "
            label_ink = api.xf if build else api.x7
            line = f"{ink}{marker}Slot {index + 1}  {label_ink}{api.bold if focused else ''}{equipment_excerpt(title, 24)}"
            row = LOADOUT_FIRST_ROW + index * 3
            edge = api.xf if pointer_in(selection_pointer, row, 44, 38) else ink if focused else api.x7
            draw_character_card(row, 44, 38, edge, fit_text(line, 34))
        previewed_record = record if tab != 1 else None
        problems = draw_loadout_preview(previewed_record, catalog, equipped, current_ids, ink)
        if edit is not None:
            operation, name = edit
            if operation == "delete":
                character_text(31, 44, f"{ink}{api.bold}Delete {name}?", 38)
                character_text(33, 44, f"{api.x7}Frees slot {selected + 1} for another build.", 38)
                menu_button(31, 85, 19, "× Delete", character_back_ink(), pointer=pointer)
                gesture = {"Hold": "Hold", "Double-tap": "Double-tap", "Single-tap": "Press"}[api.setting.confirmation_method]
                hints = ((f"{gesture} {confirm_label()}", "Delete loadout"), ("Esc", "Cancel"))
            else:
                label = "New name" if operation == "rename" else "Replace with current gear" if record else "Name this loadout"
                character_text(31, 44, f"{ink}{api.bold}{label}", 38)
                displayed_name = f"{api.xf}{name}" if name else f"{api.x7}Loadout {selected + 1}"
                character_text(33, 44, f"{ink}✎  {displayed_name}▏", 38)
                menu_button(31, 85, 19, "⏎ Save", ink, pointer=pointer)
                hints = (("Type", "Edit name"), ("Enter", "Save"), ("Esc", "Cancel"))
            menu_button(31, 105, 19, "Esc Cancel", api.xf, pointer=pointer)
        else:
            action = (("↶ Apply loadout" if record else "+ Save current gear"),
                      "+ Save current gear", "✎ Rename loadout", "× Delete loadout")[tab]
            enabled = (tab != 0 or not problems) and (tab < 2 or bool(record))
            action_ink = character_back_ink() if tab == 3 else ink
            menu_button(31, 44, 38, action, action_ink, enabled=enabled, pointer=pointer)
            menu_button(31, 85, 39, "← Back to equipment", api.xf, pointer=pointer)
            hints = (("↑ ↓", "Select slot"), ("Tab", "Switch action"))
            if enabled:
                action_hint = ("Apply" if record else "Save", "Save", "Rename", "Delete")[tab]
                hints += ((confirm_label(), action_hint),)
        if notice:
            character_text(30, 44, f"{ink}{notice}", 79)
        controls_pill(hints, ink)


@backed(character_room, page=2, sub=True)
def loadout_screen():
    catalog = gear.gear_catalog()
    ids = gear.equipped_ids()
    equipped = gear.gear_snapshot(catalog, ids)
    index, tab, notice = 0, 0, ""
    edit = None
    pointer = (0, 0)
    while True:
        record = api.player.loadouts[index]
        draw_loadouts(index, catalog, equipped, ids, notice, edit, tab, pointer)
        if edit is not None:
            operation, name = edit
            if operation == "delete":
                from Scripts.Screens.inventory_screen import hold_for_confirmation
                def hit(x, y):
                    if 30 <= y <= 32:
                        if 84 <= x < 103:
                            return "confirm"
                        if 104 <= x < 123:
                            return "cancel"
                def progress(filled, action):
                    character_text(32, 86, "Delete " + "━" * round(10 * filled / 43), 17)
                previous = getattr(api.d, "inventory_action_mode", None)
                api.d.inventory_action_mode = "delete"
                try:
                    confirmed = hold_for_confirmation("delete", read_input=key, draw_progress=progress, mouse_hit=hit)
                finally:
                    api.d.inventory_action_mode = previous
                event = "enter" if confirmed else "esc"
            else:
                event = read_character_key(2, reader=key)
            if isinstance(event, dict):
                pointer = coordinates(event)
                if event.get("event") == "move":
                    continue
            if is_click(event):
                x, y = coordinates(event)
                if 31 <= y <= 33:
                    event = "enter" if 85 <= x <= 103 else "esc" if 105 <= x <= 123 else event
            if event == "esc" or (operation == "delete" and event == api.bind.back):
                edit, notice = None, ""
                api.sound("salvage_undo" if operation == "delete" else "map_left")
            elif event == "enter" or (operation == "delete" and event == api.bind.confirm):
                try:
                    if operation == "rename":
                        gear.rename_loadout(api.player, index, name.strip())
                    elif operation == "delete":
                        gear.delete_loadout(api.player, index)
                    else:
                        gear.save_loadout(api.player, index, name.strip() or f"Loadout {index + 1}")
                except (OSError, ValueError) as error:
                    notice = str(error)
                    api.sound("error2")
                    continue
                if operation == "save":
                    catalog = gear.gear_catalog()
                edit = None
                notice = {"rename": "Loadout renamed.", "delete": "Loadout deleted.", "save": "Current gear saved."}[operation]
                api.sound("salvage1" if operation == "delete" else "salvage_on_1")
            elif operation != "delete":
                edit = operation, text_changed(name, event, 24)
                notice = ""
            continue

        event, pressed = read_event(2)
        if isinstance(event, dict):
            pointer = coordinates(event)
        if pressed in ("back", "leave"):
            return pressed == "leave", ""
        next_tab = selected_tab(event, pressed, tab, len(LOADOUT_TABS), width=LOADOUT_TAB_WIDTH)
        if next_tab is not None:
            if tab != next_tab:
                navigation_sound(next_tab > tab)
            tab, notice = next_tab, ""
            continue
        if is_click(event):
            x, y = coordinates(event)
            if 44 <= x <= 81 and LOADOUT_FIRST_ROW <= y < LOADOUT_FIRST_ROW + len(api.player.loadouts) * 3:
                target = (y - LOADOUT_FIRST_ROW) // 3
                forward = target >= index
                index, notice = target, ""
                if event["event"] != "double":
                    navigation_sound(forward)
                    continue
                pressed = "enter"
                record = api.player.loadouts[index]
            elif 31 <= y <= 33:
                if 85 <= x <= 123:
                    api.sound("map_left")
                    return False, ""
                if 44 <= x <= 81:
                    pressed = "enter"

        confirmed = is_confirm(pressed)
        if (confirmed and (tab == 1 or (tab == 0 and record is None))) or (not confirmed and pressed == "v"):
            tab, edit, notice = 1, ("save", record["name"] if record else ""), ""
            api.sound("map_switch2" if is_click(event) else "map_right")
        elif (confirmed and tab == 2) or (not confirmed and pressed == "r"):
            if record:
                tab, edit, notice = 2, ("rename", record["name"]), ""
                api.sound("map_switch2" if is_click(event) else "map_right")
            else:
                notice = "Save a build in this slot first."
                api.sound("error2")
        elif (confirmed and tab == 3) or (not confirmed and pressed == "backspace"):
            if record:
                tab, edit, notice = 3, ("delete", record["name"]), ""
                api.sound("salvage_on_1")
            else:
                notice = "This loadout slot is empty."
                api.sound("error2")
        elif confirmed and record:
            targets, problems = gear.resolve_loadout(record, gear.gear_catalog(), api.player.level)
            if problems:
                slot, reason = next(iter(problems.items()))
                notice = f"Cannot apply · {slot} {reason.lower()}"
                api.sound("error2")
                continue
            try:
                gear.apply_equipment(targets, api.player.level)
            except (OSError, ValueError) as error:
                notice = str(error) or "Couldn't apply this loadout."
                api.sound("error2")
                continue
            api.sound("equip_1")
            return False, f"{record['name']} equipped."
        else:
            move = api.menu_navigation_key(pressed)
            if move in ("up", "down"):
                navigation_sound(move == "down")
                index = (index + (-1 if move == "up" else 1)) % len(api.player.loadouts)
                notice = ""
            elif move in ("left", "right"):
                navigation_sound(move == "right")
                tab = (tab + (-1 if move == "left" else 1)) % len(LOADOUT_TABS)
                notice = ""


def has_set(item, name):
    return item is not None and getattr(item, "set_name", None) == name


def clicked_fragment_bonus(event):
    _, y = coordinates(event)
    group = (y - SET_BONUS_ROW) // SET_BONUS_STRIDE
    equipped = api.FRAGMENT_EQUIPPED_OBJECTS
    sets = gear.fragment_set_counts(equipped)
    if 0 <= group < len(sets):
        name, _ = sets[group]
        catalog = gear.gear_catalog()
        return api.FRAGMENT_SLOTS[first_missing_slot(equipped, name, catalog)], name
    return None


def first_missing_slot(equipped, set_name, catalog):
    missing = [(index, slot) for index, slot in enumerate(api.FRAGMENT_SLOTS) if not has_set(equipped[slot], set_name)]
    for index, slot in missing:
        if any(has_set(item, set_name) and gear.required_level(slot, item) <= api.player.level
               for item in catalog[slot].values()):
            return index
    return missing[0][0] if missing else 0


def draw_fragment_sets(equipped, catalog, set_index, slot_index, notice, pointer=(0, 0)):
    set_name = SET_ORDER[set_index]
    selected_slot = api.FRAGMENT_SLOTS[slot_index]
    ink = accent()
    with terminal_frame():
        draw_management_panel(2, pointer=pointer)
        draw_management_tabs(tuple(f"◇ {name}" for name in SET_ORDER), set_index, width=19, pointer=pointer)
        draw_character_panel(44, 38, lambda _row: ink, title=f"✦ {set_name} bonuses", top=14, bottom=19)
        count = sum(has_set(equipped[slot], set_name) for slot in api.FRAGMENT_SLOTS)
        pieces = "●" * count + "○" * (3 - count)
        character_text(15, 46, f"{ink}{pieces} {api.xf}{count}/3 equipped", 34)
        for offset, (threshold, effects) in enumerate(api.FRAGMENT_SETS[set_name].items()):
            row = 17 + offset
            summary = ", ".join(api.format_fragment_set_effect(stat, api.scale_fragment_bonus(stat, value, api.player.level))
                                for stat, value in effects.items())
            unlocked = count >= threshold
            marker = "✓" if unlocked else "○"
            line = f"{ink}{marker} {threshold} pieces {api.x8}· {api.xf}{summary}"
            character_text(row, 46, line, 34)
        character_text(13, 85, f"{ink}{api.bold}◇ Matching fragments by slot", 39)
        for index, slot in enumerate(api.FRAGMENT_SLOTS):
            matches = [item for item in catalog[slot].values() if has_set(item, set_name)]
            usable = sum(gear.required_level(slot, item) <= api.player.level for item in matches)
            if has_set(equipped[slot], set_name):
                state, state_ink = "✓ Equipped", api.xa
            elif not matches:
                state, state_ink = "Not owned", api.x7
            elif not usable:
                state, state_ink = f"{len(matches)} in inventory ×", api.xlorange
            else:
                state, state_ink = f"{len(matches)} in inventory", ink
            focused = slot == selected_slot
            prefix = "› " if focused else "  "
            label = f"{ink}{prefix}{api.xf}{SLOT_ICONS[slot]} {slot:<10}{state_ink}{state}"
            row = 14 + index * 3
            edge = api.xf if pointer_in(pointer, row, 85, 39) else ink if focused else api.x7
            draw_character_card(row, 85, 39, edge, fit_text(label, 35))
        menu_button(31, 44, 38, f"⏎ Browse {selected_slot.lower()}s", ink, pointer=pointer)
        menu_button(31, 85, 39, "← Back to equipment", api.xf, pointer=pointer)
        if notice:
            character_text(28, 44, f"{ink}{notice}", 79)
        controls_pill((("← → / Tab", "Switch set"), ("↑ ↓", "Select slot"), ("Enter", "Browse matches")), ink)


@backed(character_room, page=2, sub=True)
def fragment_sets_screen():
    catalog = gear.gear_catalog()
    equipped = gear.gear_snapshot(catalog, gear.equipped_ids())
    initial = next((equipped[slot].set_name for slot in api.FRAGMENT_SLOTS if equipped[slot]), SET_ORDER[0])
    set_index = SET_ORDER.index(initial)
    slot_index = first_missing_slot(equipped, initial, catalog)
    notice = ""
    pointer = (0, 0)
    while True:
        draw_fragment_sets(equipped, catalog, set_index, slot_index, notice, pointer)
        event, pressed = read_event(2)
        if isinstance(event, dict):
            pointer = coordinates(event)
        if pressed in ("back", "leave"):
            return pressed == "leave", ""
        next_set = selected_tab(event, pressed, set_index, len(SET_ORDER), width=19)
        if next_set is not None:
            if next_set != set_index:
                navigation_sound(next_set > set_index)
            set_index = next_set
            slot_index = first_missing_slot(equipped, SET_ORDER[set_index], catalog)
            notice = ""
            continue
        forward = True
        if is_click(event):
            x, y = coordinates(event)
            if 85 <= x <= 123 and 14 <= y <= 22:
                target = (y - 14) // 3
                forward = target >= slot_index
                slot_index, pressed = target, "enter"
            elif 31 <= y <= 33:
                if 85 <= x <= 123:
                    api.sound("map_left")
                    return False, ""
                if 44 <= x <= 81:
                    pressed = "enter"

        if is_confirm(pressed):
            if is_click(event):
                navigation_sound(forward)
            else:
                api.sound("map_right")
            leave, notice = gear_picker(api.FRAGMENT_SLOTS[slot_index], SET_ORDER[set_index])
            if leave:
                return True, ""
            catalog = gear.gear_catalog()
            equipped = gear.gear_snapshot(catalog, gear.equipped_ids())
        else:
            move = api.menu_navigation_key(pressed)
            if move in ("left", "right"):
                navigation_sound(move == "right")
                set_index = (set_index + (-1 if move == "left" else 1)) % len(SET_ORDER)
                slot_index = first_missing_slot(equipped, SET_ORDER[set_index], catalog)
                notice = ""
            elif move in ("up", "down"):
                navigation_sound(move == "down")
                slot_index = (slot_index + (-1 if move == "up" else 1)) % len(api.FRAGMENT_SLOTS)
                notice = ""


STAT_TABS = ("⚔ Attack", "◇ Defence", "♥ Health", "✦ Crit %", "✷ Crit dmg", "➟ Speed")
STAT_TAB_ROW = 8
STAT_TAB_WIDTH = (12, 13, 12, 12, 14, 13)
STAT_ART = (
    ("       ██", "    ████", " █████", "  ███", "██  ██"),
    ("██████████", "██      ██", "██      ██", "  ██  ██", "    ██"),
    (" ██  ██", "████████", "████████", " ██████", "   ██"),
    ("    ██", "  ██████", "██████████", "  ██████", "    ██"),
    ("██      ██", "  ██  ██", "██████████", "  ██  ██", "██      ██"),
    ("   ██", "     ██", "██████████", "     ██", "   ██"),
)
STAT_DESCRIPTIONS = (
    "Damage before the target’s defence and any critical hit.",
    "Effective damage reduction after diminishing returns.",
    "Maximum health when you enter a battle.",
    "Chance for a hit to deal critical damage.",
    "Extra damage added when you land a critical hit.",
    "Higher speed brings your turn around sooner.",
)
SOURCE_ICONS = ("⌬", "⚔", "◇", "◈", "◆", "✦")
STAT_BUTTONS = ((44, "← Previous stat", "left"), (71, "→ / Tab Next stat", "right"),
                (98, "Esc Back to Attributes", "back"))
SEE_WHY = (19, 20, 19)
ATTRIBUTE_PANELS = ((8, 42, 41, 18, "Attack", 0), (8, 84, 43, 18, "Levelling", None),
                    (26, 42, 41, 11, "Defence", 1), (26, 84, 43, 11, "Health", 2))


def draw_stat_breakdown(index, equipped):
    _, field, unit = gear.STAT_FIELDS[index]
    rows, totals = gear.stat_breakdown(api.player.level, equipped, field)
    label = STAT_TITLES[field]
    ink = api.rgb(*STAT_COLORS[index])
    panel_ink = accent()
    with terminal_frame():
        # The pages react to clicks. Nothing lights up under the cursor.
        draw_management_panel(1, center_portrait=True)
        draw_management_tabs(STAT_TABS, index, STAT_COLORS, width=STAT_TAB_WIDTH, row=STAT_TAB_ROW)
        draw_character_panel(44, 38, lambda _row: panel_ink, title=f"{label} sources", top=12, bottom=27)
        for offset, ((source, amount), icon) in enumerate(zip(rows, SOURCE_ICONS)):
            if offset == 0:
                shown = stat_text(amount, unit)
            elif round(amount, 2):
                shown = ("+" if amount > 0 else "−") + stat_text(abs(amount), unit)
            else:
                shown = "—"
            value_ink = api.x7 if shown == "—" else ink
            dots = "·" * max(2, 23 - len(source))
            character_text(14 + offset * 2, 46,
                           f"{ink}{icon} {api.xf}{source} {api.x8}{dots} {value_ink}{api.bold}{shown}", 34)
        character_text(26, 46, f"{ink}{api.bold}{'Total':<25}{stat_text(totals[field], unit)}", 34)

        draw_character_panel(84, 40, lambda _row: panel_ink, title=f"{STAT_ICONS[field]} {label}", top=12, bottom=27)
        for row, art in enumerate(STAT_ART[index], start=14):
            character_text(row, 87, ink + art, 12)
        character_text(15, 101, f"{api.x7}Current total", 20)
        character_text(17, 101, f"{ink}{api.bold}{stat_text(totals[field], unit)}", 20)
        for row, line in enumerate(wrap(STAT_DESCRIPTIONS[index], 36), start=20):
            character_text(row, 86, api.xf + line, 36)
        if field == "total_def":
            character_text(22, 86, f"{ink}Raw DEF {stat_text(totals['raw_def'])}", 36)
        if totals["active_sets"]:
            character_text(23, 86, f"{ink}{api.bold}✦ Active fragment bonuses", 36)
            for offset, name in enumerate(totals["active_sets"], start=24):
                character_text(offset, 86, f"{api.x7}{name} · {api.xf}{totals['set_effects'][name]}", 36)
        for col, text, action in STAT_BUTTONS:
            button_ink = character_back_ink() if action == "back" else api.rgb(173, 216, 225)
            menu_button(34, col, 26, text, button_ink)


@backed(character_room, page=1, sub=True)
def stat_breakdown_screen(index):
    equipped = gear.gear_snapshot(gear.gear_catalog(), gear.equipped_ids())
    shown = None
    while True:
        if index != shown:
            draw_stat_breakdown(index, equipped)
            shown = index
        event, pressed = read_event(1)
        pointer = coordinates(event) if isinstance(event, dict) else (0, 0)
        if pressed in ("back", "leave"):
            return pressed == "leave"
        target = selected_tab(event, pressed, index, len(STAT_TABS), width=STAT_TAB_WIDTH, row=STAT_TAB_ROW)
        if target is not None:
            if target != index:
                navigation_sound(target > index)
            index = target
            continue
        if is_click(event):
            for col, _, action in STAT_BUTTONS:
                if pointer_in(pointer, 34, col, 26):
                    if action == "back":
                        api.sound("map_left")
                        return False
                    pressed = action
                    break
        move = api.menu_navigation_key(pressed)
        if move in ("left", "right", "up", "down"):
            navigation_sound(move in ("right", "down"))
            index = (index + (-1 if move in ("left", "up") else 1)) % len(STAT_TABS)


def draw_attribute_targets():
    with terminal_frame():
        draw_character_navigation(1)
        menu_button(*SEE_WHY, "⏎ Breakdown", accent(), centered=True, bold_label=False)
        for row, col, width, height, title, stat_index in ATTRIBUTE_PANELS:
            ink = accent() if stat_index is None else api.rgb(*STAT_COLORS[stat_index])
            draw_character_panel(col, width, lambda _row, edge=ink: edge, title=title, title_ink=ink,
                                 top=row, bottom=row + height - 1, bold_title=False, title_inset=0,
                                 outline_only=True)


def wait_for_attributes():
    from Scripts.Screens.character_screen import character

    draw_attribute_targets()
    while True:
        event, pressed = read_event(1, nested=False)
        if pressed == "leave":
            return
        index = 0
        if is_click(event):
            pointer = coordinates(event)
            _, y = pointer
            if pointer_in(pointer, 15, 20, 19, 3):
                index, pressed = y - 15, "enter"
            elif pointer_in(pointer, *SEE_WHY):
                pressed = "enter"
            else:
                for row, col, width, height, _, stat_index in ATTRIBUTE_PANELS:
                    if stat_index is not None and pointer_in(pointer, row, col, width, height):
                        index = {13: 3, 14: 4, 15: 5}.get(y, 0) if stat_index == 0 else stat_index
                        pressed = "enter"
                        break
        if is_confirm(pressed):
            api.sound("map_switch2" if is_click(event) else "map_right")
            if not stat_breakdown_screen(index):
                api.game.goto = character
            return
