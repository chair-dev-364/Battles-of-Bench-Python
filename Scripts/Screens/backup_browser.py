"""Browse save snapshots and recover a character into a free profile slot."""
import json
from datetime import datetime
import random
from types import SimpleNamespace
import zipfile

from Scripts.console_input import key
from Scripts.Settings.editor import back_button_contains, category_index_at, colored_slider_track
from Scripts.Settings.save_data import BACKUP_COUNT
from Scripts.Settings.tabs import draw_tab_bar, settings_category_accent, tab_at
from Scripts.save_backups import create_backup
from Scripts.Screens.terminal_frame import fit_text, terminal_frame


TABS = ("Create backup", "Restore backup", "Delete backup", "Deleted profiles")
PANE_COL = 22
TAB_COL = 23
FIRST_ROW = 12
PAGE_SIZE = 5
ACTION_ROW = 28
CREATE_ROWS = (12, 15, 18, 21, 24)
# The setting behind each of these buttons. The first two are handled here.
CREATE_ACTIONS = (None, None, "export_save", "import_save", "reset_settings")
SLOT_WIDTH = 12
LIST_WIDTH = 54
SCROLL_COL = 126
SCROLL_HEIGHT = PAGE_SIZE * 3
FILTER_COL = 96
FILTER_WIDTH = 27
SLIDER_COL = 46
TAB_ICONS = ("+", "↶", "×", "♙")


def archive_label(path, is_backup):
    kind = "Deleted profile"
    label = "Unknown player"
    try:
        timestamp = datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    except OSError:
        timestamp = datetime.fromtimestamp(0).astimezone()
    if is_backup:
        kind = "Manual" if path.name.startswith("manual-") else "Automatic"
        try:
            with zipfile.ZipFile(path) as archive:
                info = json.loads(archive.read("backup.json"))
            label = str(info.get("name") or kind)
            timestamp = datetime.fromisoformat(info["created_at"]).astimezone()
        except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile):
            pass
    else:
        try:
            with zipfile.ZipFile(path) as archive:
                label = archive.read("General/playername.txt").decode().strip() or label
            timestamp = datetime.fromtimestamp(int(path.stem.rsplit("-", 1)[1]) / 1_000_000_000).astimezone()
        except (OSError, ValueError, KeyError, IndexError, OverflowError, zipfile.BadZipFile):
            pass
    return kind, "".join(char for char in label if char.isprintable()), timestamp


def list_archives(root, profiles, deleted, backup_kind=None):
    folder = profiles.directory / "Deleted" if deleted else root / "Settings" / "Backups"
    patterns = ("slot-*.zip",) if deleted else ("manual-*.zip", "save-*.zip")
    if not deleted and backup_kind is not None:
        patterns = ("save-*.zip",) if backup_kind == "Automatic" else ("manual-*.zip",)
    entries = [(path, *archive_label(path, not deleted))
               for pattern in patterns for path in folder.glob(pattern) if path.is_file()]
    return sorted(entries, key=lambda entry: (entry[-1], entry[0].name), reverse=True)


def preview_lines(files):
    if not files:
        return []
    from Scripts.functions import CHARACTER_MAX_LEVEL, bold, format_number, reset, rgb, x7, x8, xf, xlyellow
    from Scripts.player_colors import DEFAULT_CUSTOM_COLOR, color_values
    from Scripts.Screens.inventory_screen import ITEM_ICONS, INVENTORY_RARITY_STYLES

    try:
        stats = json.loads(files["Player/data.txt"])
    except (KeyError, ValueError):
        return []
    if not isinstance(stats, dict):
        return []

    def number(field, default=0):
        value = stats.get(field, default)
        return value if type(value) is int else default

    player = SimpleNamespace(
        level=max(1, number("level", 1)),
        color_choice=number("color_choice"),
        custom_color=number("custom_color", DEFAULT_CUSTOM_COLOR),
        custom_gradient=stats.get("custom_gradient"),
    )
    level_color = rgb(*color_values(player))
    dust_color = rgb(192, 226, 248)
    name = files.get("General/playername.txt", b"Player").decode(errors="replace").strip()
    name = "".join(char for char in name if char.isprintable())
    lines = [
        f"{reset}{xf}{name}{reset}",
        "",
        f"{level_color}✧ Level {x8}· {level_color}{bold}{player.level}/{CHARACTER_MAX_LEVEL}{reset}",
        f"{xlyellow}◈ Gold {x8}· {xf}{bold}{format_number(number('money'))}{reset}",
        f"{dust_color}✦ Magic dust {x8}· {xf}{bold}{format_number(number('dust'))}{reset}",
        "",
    ]
    for category, slot, label, fallback in (
        ("Weapons", "weapon", "Weapon", "⚔️"),
        ("Bodywear", "body", "Armor", "👗"),
        ("Helmets", "head", "Helmet", "⛑️"),
    ):
        item_id = files.get(f"Items/active_{slot}.txt", b"none").decode(errors="replace").strip()
        fields = files.get(f"Items/{category}/item{item_id}.txt", b"").decode(errors="replace").split(";;")
        if len(fields) < 4:
            lines.append(f"{x7}{fallback} {label}{x8} · {x7}—{reset}")
            continue
        icon = ITEM_ICONS.get(fields[0].lower(), fallback)
        ink, _ = INVENTORY_RARITY_STYLES.get(fields[1].lower(), (xf, None))
        name = "".join(char for char in fields[2] if char.isprintable())
        level = fields[3] if fields[3].isdecimal() else "—"
        lines.append(f"{fit_text(f'{ink}{icon} {name}', 32)}{level_color}Lv {level}{reset}")
    return lines


def scrollbar_geometry(count, start):
    maximum = max(0, count - PAGE_SIZE)
    height = max(2, round(SCROLL_HEIGHT * PAGE_SIZE / max(PAGE_SIZE, count)))
    travel = SCROLL_HEIGHT - height
    return height, travel, round(start * travel / max(1, maximum))


def hold_to_delete_backup():
    from Scripts.functions import d, reset, rgback, setting, sound, xf
    from Scripts.Screens.inventory_screen import hold_for_confirmation

    def paint(filled, _action):
        color = rgback(167, 68, 76)
        with terminal_frame():
            text = ("× Confirm deletion" if getattr(setting, "confirmation_method", "Hold") != "Hold" else "× Hold to delete backup").ljust(43)
            label = color + xf + text[:filled] + reset + xf + text[filled:]
            print(f"\033[{ACTION_ROW + 1};{TAB_COL + 2}H{label}{reset}", end="")

    def hit(x, y):
        if ACTION_ROW - 1 <= y <= ACTION_ROW + 1:
            if TAB_COL - 1 <= x < TAB_COL + 46:
                return "confirm"
            if 110 <= x < 123:
                return "cancel"
        return None

    previous_mode = getattr(d, "inventory_action_mode", "inventory")
    d.inventory_action_mode = "delete"
    try:
        sound("salvage_on_1")
        confirmed = hold_for_confirmation("delete", read_input=key, draw_progress=paint, mouse_hit=hit)
        if not confirmed:
            sound("salvage_undo")
        return confirmed
    finally:
        d.inventory_action_mode = previous_mode


def draw_backup_pane(tab, entries, selected, preview, focus, count, pending, message, sidebar_focused, start, backup_kind, editing_count):
    from Scripts.functions import bind, bold, clock_uses_12_hours, d, reset, rgb, setting, x7, x8, xf
    from Scripts.Settings.schema import CATEGORY_ICONS, CATEGORY_NAMES, SETTINGS_BY_ATTR
    from Scripts.Settings.key_labels import settings_key_text
    from Scripts.Settings.screen import (way_back, draw_category_entry_hint, draw_selected_category, draw_settings_back,
                                        draw_settings_controls, draw_settings_description, draw_settings_title,
                                        setting_description)

    accent_rgb = settings_category_accent(d.settings_category)
    accent = rgb(*accent_rgb)

    def line(row, text="", col=23, width=100):
        print(f"\033[{row};{col}H{fit_text(text, width)}{reset}", end="")

    def button(row, label, *, col=TAB_COL, width=102, active=False, centered=False, value=""):
        ink = accent if active else x7
        marker = "›" if active else "│"
        content_width = width - 4
        if centered:
            content = label.center(content_width)
        else:
            label_width = content_width - len(value) - (2 if value else 0)
            content = fit_text(label, label_width) + ("  " + value if value else "")
        for offset, text in enumerate(("╭" + "─" * (width - 2) + "╮",
                                       f"{marker} {accent if active else xf}{bold if active else ''}{content}{reset}{ink} │",
                                       "╰" + "─" * (width - 2) + "╯")):
            line(row + offset, ink + text, col, width)

    with terminal_frame():
        draw_settings_title(accent_rgb)
        category = d.settings_category - 1
        sidebar_row = 8 + 4 * (category - d.settings_category_scroll)
        if 8 <= sidebar_row < 32:
            label = f"{CATEGORY_ICONS[category]} {CATEGORY_NAMES[category]}"
            draw_selected_category(sidebar_row, label, accent_rgb)
        category_thumb_height = round(23 * 6 / len(CATEGORY_NAMES))
        category_thumb_offset = round((23 - category_thumb_height) * d.settings_category_scroll / (len(CATEGORY_NAMES) - 6))
        for offset in range(23):
            thumb = category_thumb_offset <= offset < category_thumb_offset + category_thumb_height
            line(8 + offset, col=PANE_COL, width=104)
            line(8 + offset, accent + "┃" if thumb else x8 + "│", 21, 1)
            line(8 + offset, x7 + "│", SCROLL_COL, 1)
        draw_tab_bar(tuple(f"{icon} {name}" for icon, name in zip(TAB_ICONS, TABS)), tab,
                     (accent_rgb,) * len(TABS), inactive_edge=x7)
        back_hint = f"{bind.back.upper()}/Esc" if sidebar_focused else ""
        if setting.mouse_controls:
            back_hint = f"Click or {back_hint}" if back_hint else "Click"
        draw_settings_back(way_back()[1], back_hint, accent)

        if tab == 0:
            actions = (
                ("+ Create a manual backup", "Create"),
                ("Auto backups to keep", ""),
                ("↑ Export save", "Export"),
                ("↓ Import save", "Import"),
                ("↺ Reset all settings", "Reset"),
            )
            descriptions = (
                "Save your character and gear. The archive also includes a copy of your preferences.",
                setting_description(BACKUP_COUNT),
                *(setting_description(SETTINGS_BY_ATTR[attr]) for attr in CREATE_ACTIONS[2:]),
            )
            for index, (label, value) in enumerate(actions):
                button(CREATE_ROWS[index], label, width=LIST_WIDTH, value=value, active=focus == index and not sidebar_focused)
            track = colored_slider_track(BACKUP_COUNT, count, accent, x8, show_span=getattr(setting, "slider_defaults", True))
            track = f"{track} {accent}{count:>2}"
            line(CREATE_ROWS[1] + 1, track, SLIDER_COL, 29)
            title = ("Create a manual backup", "Automatic backups to keep", "Export save", "Import save", "Reset all settings")[focus]
            description = descriptions[focus]
        else:
            timestamp_format = "%y-%m-%d %I:%M %p" if clock_uses_12_hours() else "%y-%m-%d %H:%M"
            for offset, (_, kind, name, timestamp) in enumerate(entries[start:start + PAGE_SIZE]):
                label = name if tab == 3 or name == kind else f"{kind} · {name}"
                button(FIRST_ROW + 3 * offset, label, width=LIST_WIDTH, value=timestamp.strftime(timestamp_format),
                       active=start + offset == selected and not sidebar_focused)
            if len(entries) > PAGE_SIZE:
                height, _, thumb = scrollbar_geometry(len(entries), start)
                for index in range(SCROLL_HEIGHT):
                    active = thumb <= index < thumb + height
                    line(FIRST_ROW + index, (accent + "┃" if active else x7 + "│"), SCROLL_COL, 1)
            title = TABS[tab]
            if entries:
                description = f"{start + 1}–{min(start + PAGE_SIZE, len(entries))} of {len(entries)} archives."
            elif tab == 1:
                description = f"No {backup_kind.lower()} backups found."
            else:
                description = "No backups found." if tab == 2 else "No deleted profiles found."
            if isinstance(pending, list):
                description = message or "Choose an empty slot. Your active save and settings stay as they are."
                for index, slot in enumerate(pending):
                    button(ACTION_ROW, f"Slot {slot}", col=TAB_COL + index * SLOT_WIDTH, width=11, centered=True)
                button(ACTION_ROW, "Cancel", col=111, width=13, centered=True)
            elif pending == "delete":
                method = getattr(setting, "confirmation_method", "Hold")
                gesture = {
                    "Single-tap": "Press Enter once or click once.",
                    "Double-tap": "Press Enter twice or click twice.",
                    "Hold": "Hold Enter or hold the button.",
                }[method]
                description = f"Permanently delete this backup? {gesture}"
                button(ACTION_ROW, "× Hold to delete backup" if method == "Hold" else "× Confirm deletion",
                       width=48, active=True)
                button(ACTION_ROW, "Cancel", col=111, width=13, centered=True)
            elif entries:
                action = ("× Delete selected backup" if tab == 2 else
                          "♙ Recover to a profile slot" if tab == 3 else "↶ Restore to a profile slot")
                button(ACTION_ROW, action, width=72 if tab == 1 else 102, active=not sidebar_focused)
            if tab == 1 and pending is None:
                button(ACTION_ROW, f"≡ Filter: {backup_kind}", col=FILTER_COL, width=FILTER_WIDTH, centered=True)

        if tab == 0 or entries:
            col, width = 79, 45
            line(FIRST_ROW, accent + "╭" + "─" * (width - 2) + "╮", col, width)
            for offset in range(13):
                text = preview[offset - 1] if 1 <= offset <= len(preview) else ""
                line(FIRST_ROW + offset + 1,
                     accent + "│ " + xf + fit_text(text, width - 4) + accent + " │",
                     col, width)
            line(26, accent + "╰" + "─" * (width - 2) + "╯", col, width)

        for row in range(32, 36):
            line(row, col=22, width=74)
        line(32, accent + bold + ("Currently selected: Save & data" if sidebar_focused else f"Currently selected: {title}"), width=72)
        if sidebar_focused:
            description = "Create, restore, or delete backups, recover deleted profiles, and export or import your saves."
        draw_settings_description(settings_key_text(description), accent)
        if sidebar_focused:
            draw_category_entry_hint(accent)
        else:
            line(35, accent + message, width=72)
        if sidebar_focused:
            controls = [("↑/↓", "switch category"), ("→/⏎", "enter category"), ("Esc", "exit settings"), ("Ctrl+F", "search")]
        elif isinstance(pending, list):
            controls = [("1–5", "choose slot"), ("Esc", "cancel")]
        elif pending == "delete":
            controls = [("⏎", "confirm deletion"), ("Esc", "cancel")]
        elif editing_count is not None:
            controls = [("←/→", "adjust count"), ("⏎", "save"), ("Esc", "cancel")]
        else:
            controls = [("←/→/Tab", "Switch tab"), ("↑/↓", "Select")]
            if tab == 0 or entries:
                controls.append(("⏎", ("Open", "Choose restore slot", "Delete backup", "Choose recovery slot")[tab]))
            controls.append(("F", "Switch filter") if tab == 1 else ("Esc", "Categories"))
        draw_settings_controls(controls, accent)


def browse_backups():
    from Scripts.functions import (
        PROJECT_ROOT, bind, d, game, read_terminal_input, menu_navigation_key, profiles, setting, settings_editor, sound,
    )

    from Scripts.Settings.schema import CATEGORY_SOUNDS
    from Scripts.Settings.screen import open_settings_search, run_settings_action, settings_screen, way_back

    category_scroll = d.settings_category_scroll
    sidebar_focused = d.settings_selection == "category"
    tab = selected = start = 0
    backup_kind = "Manual"
    editing_count = None
    slider_dragging = False
    scrollbar_grab = None
    # Search counts the page's settings, with the number of backups after them.
    focus = 0 if sidebar_focused else {2: 2, 3: 3, 4: 4, 5: 1}.get(d.settings_cursor, 0)
    pending = None
    entries = []
    files = {}
    resume = getattr(d, "settings_backup_search_return", None)
    d.settings_backup_search_return = None
    if resume is not None:
        tab, selected_path, start, backup_kind, focus = resume
        if tab:
            entries = list_archives(PROJECT_ROOT, profiles, tab == 3, backup_kind if tab == 1 else None)
            selected = next((index for index, entry in enumerate(entries) if entry[0] == selected_path), 0)
            start = max(0, selected - PAGE_SIZE + 1, min(start, selected, len(entries) - PAGE_SIZE))
    try:
        working_files = profiles._working_files()
    except OSError:
        working_files = {}
    message = ""
    loaded = None
    preferences_archive = None
    replacing_slot = False
    while True:
        if tab and entries:
            path = entries[selected][0]
            if path != loaded:
                loaded = path
                try:
                    files = profiles.read_archive(path, backup=tab != 3)
                except (OSError, KeyError, ValueError, RuntimeError, zipfile.BadZipFile):
                    files = {}
                    message = "This archive could not be read."
        count = setting.backup_count if editing_count is None else editing_count
        draw_backup_pane(tab, entries, selected, preview_lines(working_files if tab == 0 else files), focus, count, pending,
                         message, sidebar_focused, start, backup_kind, editing_count)
        if pending == "delete":
            if hold_to_delete_backup():
                try:
                    entries[selected][0].unlink()
                    message = "Backup deleted."
                    sound(f"salvage{random.randint(1, 3)}")
                except OSError:
                    message = "Could not delete the selected backup."
                    sound("error2")
                entries = list_archives(PROJECT_ROOT, profiles, False)
                selected = min(selected, max(0, len(entries) - 1))
                start = min(start, max(0, len(entries) - PAGE_SIZE))
                loaded, files = None, {}
            else:
                message = "Deletion cancelled."
            pending = None
            continue
        event = key(mouse=getattr(setting, "mouse_controls", False), shortcuts=True)
        next_tab = tab
        if isinstance(event, dict):
            x, y = event.get("x", -1), event.get("y", -1)
            mouse_event = event.get("event")
            left_button = event.get("button") == "left"
            clicked = mouse_event == "down" and left_button
            slider_pressed = (
                tab == 0 and left_button and mouse_event in ("down", "double")
                and y == CREATE_ROWS[1] and SLIDER_COL - 1 <= x < SLIDER_COL + BACKUP_COUNT["max"]
            )
            if slider_pressed or slider_dragging:
                if not slider_pressed and not (left_button and mouse_event in ("drag", "up")):
                    continue
                sidebar_focused = False
                focus = 1
                value = max(BACKUP_COUNT["min"], min(BACKUP_COUNT["max"], x - SLIDER_COL + 1))
                if value != count:
                    sound("map_switch2" if value > count else "map_switch3")
                editing_count = value
                slider_dragging = mouse_event != "up"
                if slider_dragging:
                    continue
                event = "enter"
            elif mouse_event == "up" and left_button:
                scrollbar_grab = None
                continue
            elif tab and not pending and len(entries) > PAGE_SIZE and (
                (clicked and x == SCROLL_COL - 1 and FIRST_ROW - 1 <= y < FIRST_ROW - 1 + SCROLL_HEIGHT)
                or (mouse_event == "drag" and scrollbar_grab is not None)
            ):
                sidebar_focused = False
                height, travel, thumb = scrollbar_geometry(len(entries), start)
                position = y - FIRST_ROW + 1
                if clicked:
                    scrollbar_grab = position - thumb if thumb <= position < thumb + height else height // 2
                next_start = round(max(0, min(travel, position - scrollbar_grab)) * (len(entries) - PAGE_SIZE) / travel)
                if next_start != start:
                    sound("map_switch2" if next_start > start else "map_switch3")
                    start = next_start
                    selected = max(start, min(start + PAGE_SIZE - 1, selected))
                    message = ""
                continue
            if isinstance(event, str):
                pass
            elif clicked and back_button_contains(x, y):
                game.goto = way_back()[0]
                return
            elif clicked and (category := category_index_at(x, y, offset=category_scroll)) is not None:
                d.settings_category = category + 1
                d.settings_selection = "category"
                d.settings_cursor = 1
                d.settings_scroll = 0
                d.settings_category_manual_scroll = False
                sound(CATEGORY_SOUNDS[category])
                game.goto = settings_screen
                return
            elif clicked and (clicked_tab := tab_at(x, y, len(TABS))) is not None:
                next_tab = clicked_tab
                sidebar_focused = False
                event = None
            elif isinstance(pending, list) and clicked and ACTION_ROW - 1 <= y <= ACTION_ROW + 1 and TAB_COL - 1 <= x < TAB_COL - 1 + SLOT_WIDTH * len(pending):
                event = str(pending[(x - TAB_COL + 1) // SLOT_WIDTH])
            elif pending and clicked and ACTION_ROW - 1 <= y <= ACTION_ROW + 1 and 110 <= x < 123:
                event = "esc"
            elif pending:
                continue
            elif tab == 0 and clicked and CREATE_ROWS[0] - 1 <= y <= CREATE_ROWS[-1] + 1 and TAB_COL - 1 <= x < TAB_COL - 1 + LIST_WIDTH:
                sidebar_focused = False
                focus = (y - CREATE_ROWS[0] + 1) // 3
                event = "enter"
            elif tab == 1 and clicked and ACTION_ROW - 1 <= y <= ACTION_ROW + 1 and FILTER_COL - 1 <= x < FILTER_COL - 1 + FILTER_WIDTH:
                sidebar_focused = False
                event = "f"
            elif tab and clicked and ACTION_ROW - 1 <= y <= ACTION_ROW + 1 and TAB_COL - 1 <= x < 124:
                sidebar_focused = False
                event = "enter"
            elif tab and clicked and FIRST_ROW - 1 <= y < FIRST_ROW - 1 + PAGE_SIZE * 3 and TAB_COL - 1 <= x < TAB_COL - 1 + LIST_WIDTH:
                sidebar_focused = False
                index = start + (y - FIRST_ROW + 1) // 3
                if index < len(entries) and index != selected:
                    sound("map_switch2" if index > selected else "map_switch3")
                    selected, message = index, ""
                continue
            elif event.get("event") == "wheel" and event.get("delta") and 0 <= x < SCROLL_COL and (tab or x < PANE_COL - 1):
                sidebar_focused = x < PANE_COL - 1
                event = "up" if event["delta"] > 0 else "down"
            else:
                continue

        if isinstance(event, str):
            event = event.lower()
            if event in ("ctrl/f", "cmd/f", "command/f", "super/f", "meta/f") and not pending:
                d.settings_selection = "category" if sidebar_focused else "setting"
                selected_path = entries[selected][0] if entries else None
                d.settings_backup_search_return = (tab, selected_path, start, backup_kind, focus)
                open_settings_search()
                return
            if event == "p" and message.startswith("Recovered to slot ") and preferences_archive is not None:
                try:
                    with zipfile.ZipFile(preferences_archive) as archive:
                        preferences = json.loads(archive.read("Settings/settings.txt"))
                        if not isinstance(preferences, dict):
                            raise ValueError("Invalid preferences")
                        if "Settings/keybinds.txt" in archive.namelist():
                            legacy = json.loads(archive.read("Settings/keybinds.txt"))
                            if isinstance(legacy, dict):
                                preferences = {**legacy, **preferences}
                    from Scripts.functions import apply_display_preferences, write_file
                    write_file(setting._path, json.dumps(preferences, indent=4))
                    setting.load()
                    apply_display_preferences()
                    sound("REFRESH_AUDIO")
                    message = "Restored game preferences and key bindings."
                except (KeyError, OSError, ValueError, zipfile.BadZipFile):
                    message = "Could not restore preferences from this archive."
                preferences_archive = None
                continue
            if editing_count is not None:
                if event in ("esc", bind.deny.lower()):
                    editing_count = None
                    slider_dragging = False
                elif event in ("enter", bind.confirm.lower(), bind.back.lower(), "space"):
                    setting.backup_count = editing_count
                    setting.save()
                    message = f"Keeping {editing_count} automatic backups."
                    editing_count = None
                    slider_dragging = False
                    sound("map_switch2")
                else:
                    direction = menu_navigation_key(event)
                    if direction in ("left", "right"):
                        step = 1 if direction == "right" else -1
                        editing_count = max(BACKUP_COUNT["min"], min(BACKUP_COUNT["max"], editing_count + step))
                        sound("map_switch2" if step > 0 else "map_switch3")
                continue
            if event == "esc" or event in (bind.back.lower(), bind.deny.lower()):
                if pending:
                    pending, message = None, ""
                elif sidebar_focused:
                    game.goto = way_back()[0]
                    return
                else:
                    sidebar_focused = True
                    sound("map_left")
                continue
            if event not in ("enter", bind.confirm.lower(), "space") and not (tab == 1 and event == "f"):
                event = menu_navigation_key(event)
            if sidebar_focused and event in ("up", "down"):
                d.settings_category += -1 if event == "up" else 1
                d.settings_selection = "category"
                d.settings_category_manual_scroll = False
                d.settings_cursor = 1
                d.settings_scroll = 0
                sound("map_switch3" if event == "up" else "map_switch2")
                sound(CATEGORY_SOUNDS[d.settings_category - 1])
                game.goto = settings_screen
                return
            if sidebar_focused and event in ("enter", bind.confirm.lower(), "space", "right"):
                sidebar_focused = False
                sound("map_right")
                continue
            if event in ("tab", "shift/tab"):
                next_tab = (tab + (1 if event == "tab" else -1)) % len(TABS)
                sidebar_focused = False
            elif not sidebar_focused and event in ("left", "right") and not pending:
                next_tab = max(0, min(len(TABS) - 1, tab + (1 if event == "right" else -1)))

        if next_tab != tab:
            sound("map_switch2" if next_tab > tab else "map_switch3")
            tab, selected, start, pending, files, loaded, message = next_tab, 0, 0, None, {}, None, ""
            editing_count, slider_dragging, scrollbar_grab = None, False, None
            entries = list_archives(PROJECT_ROOT, profiles, tab == 3, backup_kind if tab == 1 else None) if tab else []
            continue

        activate = event in ("enter", bind.confirm.lower(), "space")
        if isinstance(pending, list):
            if event in tuple(map(str, pending)):
                try:
                    if replacing_slot:
                        profiles.restore_to_occupied_slot(int(event), files)
                    else:
                        profiles.restore_to_empty_slot(int(event), files)
                    message = f"Recovered to slot {event}."
                    if tab == 1:
                        preferences_archive = entries[selected][0]
                        message += " Press P to also restore global preferences and keys."
                    sound("map_switch2")
                except (OSError, ValueError, KeyError):
                    message = "Could not restore to that slot. Choose an empty slot and try again."
                    sound("error2")
                pending = None
        elif tab == 1 and event == "f":
            backup_kind = "Automatic" if backup_kind == "Manual" else "Manual"
            entries = list_archives(PROJECT_ROOT, profiles, False, backup_kind)
            selected, start, loaded, files, message = 0, 0, None, {}, ""
            sound("map_switch2" if backup_kind == "Automatic" else "map_switch3")
        elif tab == 0:
            if event in ("up", "down"):
                focus = max(0, min(len(CREATE_ROWS) - 1, focus + (-1 if event == "up" else 1)))
            elif activate and focus == 0:
                name = read_terminal_input(34, TAB_COL, "Backup name (optional): ", max_len=55,
                            allow_none=True, cancelable=True, empty_value="")
                if name is not None:
                    try:
                        create_backup(PROJECT_ROOT, name=name, manual=True)
                        message = "Backup created."
                        sound("craft1")
                    except OSError:
                        message = "Could not create the backup."
                        sound("error2")
            elif activate and focus == 1:
                editing_count = setting.backup_count
                sound("map_right")
            elif activate:
                run_settings_action({"attr": CREATE_ACTIONS[focus]})
                message = settings_editor.message
                try:
                    working_files = profiles._working_files()
                except OSError:
                    working_files = {}
        elif entries and event in ("up", "down", "pageup", "pagedown"):
            delta = {"up": -1, "down": 1, "pageup": -PAGE_SIZE, "pagedown": PAGE_SIZE}[event]
            next_selected = max(0, min(len(entries) - 1, selected + delta))
            if next_selected != selected:
                sound("map_switch2" if next_selected > selected else "map_switch3")
                selected, message = next_selected, ""
                start = max(selected - PAGE_SIZE + 1, min(start, selected))
            else:
                sound("map_switch2_end" if delta > 0 else "map_switch1_end")
        elif entries and activate:
            if tab == 2:
                pending = "delete"
            elif files:
                pending = [slot for slot in range(1, 6)
                           if slot != profiles.active and not (profiles.directory / f"slot-{slot}.zip").exists()]
                replacing_slot = not pending
                message = ""
                if replacing_slot:
                    pending = [slot for slot in range(1, 6) if slot != profiles.active]
                    message = "Choose a slot to replace. Its old save moves to Deleted profiles."
