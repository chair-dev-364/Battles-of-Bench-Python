"""Complete Settings navigation, rendering, editing actions and search interface."""
from Scripts import save_transfer
from Scripts.Settings.experimental import clear_setup_file, reset_daily, reset_item_levels
from Scripts.Settings.schema import CATEGORY_DESCRIPTIONS
from Scripts.Settings.schema import CATEGORY_ICONS
from Scripts.Settings.schema import CATEGORY_NAMES
from Scripts.Settings.schema import (
    SETTINGS_PAGES, BATTLE_CATEGORY, CONTROLS_CATEGORY, SOUND_CATEGORY, CATEGORY_SOUNDS,
)
from Scripts.Settings.text import SIMPLE_DESCRIPTIONS
from Scripts.Settings.dropdown import choice_description
from Scripts.Settings.sound import choose_house_music
from Scripts.Settings.inventory import inventory_sort_order_label
from Scripts.Settings.key_labels import settings_key_label, settings_key_text
from Scripts.Settings.tabs import (
    CATEGORY_TABS, draw_tab_bar, setting_tab, settings_category_accent, tab_at, tab_page,
)
from Scripts.Settings.keybind_grid import draw_keybind_tile, keybind_grid, neighboring_tile
from Scripts.Settings.editor import back_button_contains
from Scripts.Settings.editor import boolean_control_contains
from Scripts.Settings.editor import category_index_at
from Scripts.Settings.search import find_settings
from Scripts.Settings.editor import format_setting_value
from Scripts.console_input import key
from Scripts.Settings.editor import setting_index_at
from Scripts.Settings.editor import setting_is_off
from Scripts.Settings.editor import slider_label_width_for_page
from Scripts.Settings.editor import slider_step_count
from Scripts.Screens.living import living, notes
from Scripts.Screens.workshop import workshop
from Scripts.Screens.terminal_frame import cell_width, fit_text, render_ansi_title, terminal_frame
import sys
import time
import shutil
from Scripts.Settings.editor import colored_slider_track
from Scripts.Settings.editor import volume_value_at_mouse


SIDEBAR_WIDTH = 19


OPTIONS_INFO_TITLE_ART = (
    "\033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m        \033[0;31m█\033[0;37m  \033[0;90;41m▄\033[0;37m                                        \033[0;31m█\033[0;37m      \033[0;90;41m▄\033[0;37m       \033[0;31m▄\033[0;90;41m▄▄\033[0;37m      \033[0m",
    "\033[0;31m█\033[0;37m   \033[0;31m█\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m \033[0;90;41m▄\033[0;31m█\033[0;90;41m▄\033[0;37m \033[0;31m█\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;37m        \033[0;31m▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m█\033[0;37m      \033[0;31m█\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m█▄\033[0;37m  \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0m",
    "\033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0;37m  \033[0;37;41m▒\033[0;37m  \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;37m \033[0;90m▀\033[0;90;41m▄▄▄\033[0;37m▄      \033[0;37;41m▒\033[0;90m▀\033[0;37m \033[0;31m▄\033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0;37m      \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0m",
    "\033[0;90m▀\033[0;90;47m▄▄▄\033[0;90m▀\033[0;37m █\033[0;90;47m▄▄▄\033[0;90m▀\033[0;37m  \033[0;90m▀\033[0;90;47m▄\033[0;37m \033[0;90;47m▄\033[0;37m \033[0;90m▀\033[0;90;47m▄▄▄\033[0;90m▀\033[0;37m \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90;47m▄▄▄▄\033[0;90m▀\033[0;37m      \033[0;90m▀\033[0;90;47m▄▄\033[0;90m▀\033[0;90;47m▄\033[0;37m \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90m▀\033[0;90;47m▄▄▄▄\033[0;37m      \033[0;90;47m▄\033[0;37m \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90;47m▄\033[0;37m   \033[0;90m▀\033[0;90;47m▄▄▄\033[0;90m▀\033[0m",
    "\033[0;37m      \033[0;90;47m▄\033[0;37m                                                                          \033[0m",
)




def simple_text(text, short_text):
    from Scripts.functions import setting

    return short_text if setting.simplify_tutorials else text


def setting_description(item):
    from Scripts.functions import setting

    if setting.simplify_tutorials:
        return SIMPLE_DESCRIPTIONS.get(item["attr"], item["description"])
    return item["description"]


def way_back():
    """The screen that opened the settings, and how the button there is called."""
    from Scripts.Screens.house import house
    from Scripts.functions import d

    return getattr(d, "settings_home", None) or (house, "Back to house")


def settings(home=None, label="Back to house"):
    """Open the settings. home is the screen to return to, normally the house."""
    from Scripts.functions import d, game

    d.settings_home = (home, label) if home else None
    # The first picture of the workshop already needs a category.
    d.settings_category = 1
    with living(workshop) as room:
        _open_settings()
        # The pages hand over to each other. They stay in one room until the player leaves.
        while room is not None and game.goto in (settings_screen, settings_search):
            game.goto()


def _open_settings():
    from Scripts.functions import (
        cls, d, game, move, rgb, setting, settings_editor, x7, xlred,
    )


    d.settings_audio_test_until = 0
    d.settings_unavailable_until = 0
    d.settings_backup_search_return = None
    d.settings_selection = "category"
    d.settings_cursor = 1
    d.settings_category = 1
    d.settings_tabs = {}
    d.settings_category_scroll = 0
    d.settings_category_manual_scroll = False
    d.settings_category_scrollbar_dragging = False
    d.settings_edit_flash = False
    d.settings_slider_dragging = False
    d.settings_scrollbar_dragging = False
    d.settings_click_sound = False
    d.settings_hover_attr = None
    d.settings_scroll = 0
    d.settings_manual_scroll = False
    settings_editor.clear()
    cls()
    d.settings_title_frame = None
    accent_rgb = settings_category_accent(1)
    draw_settings_title(accent_rgb)
    frame = f"""{x7}╭───────────────────┬────────────────────────────────────────────────────────────────────────────────────────────────────────╮
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   │                                                                                                        │
│                   ├──────────────────────────────────────────────────────────────────────────┬─────────────────────────────┤
{xlred}│                   {x7}│                                                                          │                             │
{xlred}│                   {x7}│                                                                          │                             │
{xlred}│                   {x7}│                                                                          │                             │
{xlred}│                   {x7}│{x7}                                                                          │                             │
{xlred}╰───────────────────{x7}┴{x7}──────────────────────────────────────────────────────────────────────────┴─────────────────────────────╯
""".strip()
    # Address each full-width row directly, including the bottom border.
    output = [f"\033[{row};1H{line}" for row, line in enumerate(frame.splitlines(), start=7)]
    print("".join(output), end="", flush=True)
    back_hint = f"{setting.back.upper()}/Esc"
    if getattr(setting, "mouse_controls", False):
        back_hint = f"Click or {back_hint}"
    draw_settings_back(way_back()[1], back_hint, rgb(*accent_rgb))
    
    game.goto = settings_screen
    return


def run_settings_action(item):
    from Scripts.functions import (
        blank, d, draw_box_text, read_terminal_input, reset, setting, settings_editor, sound, xf,
    )


    settings_editor.clear()
    blank(32, 23, 35, 94)
    if getattr(d, "settings_home", None) and item["attr"] in ("reset_daily", "reset_item_levels", "import_save"):
        # These load or change the hero, who is in the middle of a fight.
        settings_editor.message = "Finish the fight first."
        return
    if item["attr"] == "reset_settings":
        draw_box_text(f"{xf}Wipe your settings and key binds? Type YES if you're sure.{reset}", 32, 23, 33, 94)
        answer = read_terminal_input(34, 23, prompt="Confirm: ", max_len=3, allow_none=True)
        if (answer or "").strip().lower() != "yes":
            settings_editor.message = "Reset cancelled."
            return
        setting.reset()
        setting.inventory_last_selections = {}
        settings_editor.message = "All settings reset to defaults."
        sound("REFRESH_AUDIO")
        sound("map_switch3")
        return
    try:
        if item["attr"] in ("clear_screen_setup", "clear_setup"):
            check = item["attr"] == "clear_screen_setup"
            clear_setup_file("screensetup" if check else "setup")
            if check:
                clear_setup_file("speedtest")
            settings_editor.message = f"The {'window check' if check else 'welcome'} shows again at the next start."
            sound("map_switch3")
        elif item["attr"] == "reset_daily":
            settings_editor.message = "Every daily charge is back." if reset_daily() else "Nothing was used today, so every charge is still there."
            sound("map_switch3")
        elif item["attr"] == "reset_item_levels":
            draw_box_text(f"{xf}Put every item back to level 1? Type YES if you're sure.{reset}", 32, 23, 33, 94)
            answer = read_terminal_input(34, 23, prompt="Confirm: ", max_len=3, allow_none=True)
            if (answer or "").strip().lower() != "yes":
                settings_editor.message = "Reset cancelled."
                return
            changed, unreadable = reset_item_levels()
            settings_editor.message = f"{changed} item{'' if changed == 1 else 's'} reset." + (f" {unreadable} could not be read." if unreadable else "")
            sound("map_switch3")
        elif item["attr"] == "export_save":
            settings_editor.message = save_transfer.export_save()
            sound("map_switch3")
        elif item["attr"] == "import_save" and save_transfer.browser is not None:
            save_transfer.browser.choose()
            settings_editor.message = "Choose your .bench file on the page."
        elif item["attr"] == "import_save":
            newest = save_transfer.newest()
            hint = f"Enter takes {newest.name}, or drop another file here." if newest else "Drop your .bench file here, or type where it is."
            draw_box_text(f"{xf}{hint}{reset}", 32, 23, 33, 94)
            answer = read_terminal_input(34, 23, prompt="File: ", allow_none=True, cancelable=True, empty_value="")
            path = save_transfer.typed_path(answer) if answer and answer.strip() else newest
            if answer is None or path is None:
                settings_editor.message = "Import cancelled."
                return
            blank(32, 23, 35, 94)
            draw_box_text(f"{xf}Replace ALL saves and settings here? Type YES if you're sure.{reset}", 32, 23, 33, 94)
            answer = read_terminal_input(34, 23, prompt="Confirm: ", max_len=3, allow_none=True)
            if (answer or "").strip().lower() != "yes":
                settings_editor.message = "Import cancelled."
                return
            settings_editor.message = save_transfer.import_save(path)
            sound("map_switch3")
    except (OSError, ValueError, KeyError) as error:
        settings_editor.message = f"That did not work: {error}"


def open_settings_search():
    from Scripts.functions import (
        animation_sleep, animations_enabled, d, game, move, reset, rgb, settings_editor,
        unbold, x7,
    )


    if settings_editor.active:
        settings_editor.commit()
    settings_editor.clear()
    if d.settings_selection == "setting" or getattr(d, "settings_backup_search_return", None) is not None:
        d.settings_search_return = (d.settings_category, d.settings_cursor, d.settings_scroll, d.settings_selection)
    else:
        d.settings_search_return = getattr(d, "settings_last_visited", (d.settings_category, d.settings_cursor, d.settings_scroll, "setting"))
    d.settings_search_return_manual_scroll = getattr(d, "settings_manual_scroll", False)
    d.settings_slider_dragging = False
    d.settings_scrollbar_dragging = False
    d.settings_category_scrollbar_dragging = False
    if not hasattr(d, "settings_search_query"):
        d.settings_search_query = ""
        d.settings_search_caret = 0
        d.settings_search_focus = 0
        d.settings_search_scroll = 0

    # fade the tabs, leave the sidebar where it was
    first = getattr(d, "settings_category_scroll", 0)
    steps = 5 if animations_enabled() else 1
    for step in range(steps):
        # finish at x7, keep the same gray as the other tabs
        shade = round(186 + (148 - 186) * (step + 1) / steps)
        color = x7 if step == steps - 1 else rgb(shade, shade, shade)
        for index in range(6):
            category = first + index
            if category >= len(CATEGORY_NAMES):
                break
            label = CATEGORY_ICONS[category] + " " + CATEGORY_NAMES[category]
            row = 8 + index * 4
            for offset, text in ((0, " " * 19), (1, f"{label:^19}"), (2, " " * 19)):
                move(row + offset, 1)
                print(f"{reset}{unbold}{color}│{text}│{reset}", end="")
            # same divider as normal settings; the footer shares this frame
            move(row + 3, 1)
            ending = "┼" if index == 5 else "┤"
            print(f"{x7}├{'─' * 19}{ending}{reset}", end="")
        sys.stdout.flush()
        if steps > 1:
            animation_sleep(0.025)
    game.goto = settings_search


def settings_search_visit(category, index):
    # open the tab, highlight the result without toggling it
    from Scripts.functions import cursor, d, game, settings_editor, sound


    cursor(False)
    settings_editor.clear()
    d.settings_backup_search_return = None
    d.settings_hover_attr = None
    d.settings_category = category + 1
    d.settings_category_manual_scroll = False
    d.settings_selection = "setting"
    if d.settings_category in CATEGORY_TABS:
        original_page = SETTINGS_PAGES[category]
        if index == len(original_page) and d.settings_category == SOUND_CATEGORY:
            tab = 1
            index = len(tab_page(d.settings_category, tab))
        else:
            item = original_page[index]
            tab = setting_tab(d.settings_category, item)
            index = tab_page(d.settings_category, tab).index(item)
        d.settings_tabs[d.settings_category] = tab
    d.settings_cursor = index + 1
    d.settings_scroll = max(0, index - 3)
    d.settings_manual_scroll = False
    sound("map_right")
    game.goto = settings_screen


def settings_search():
    from Scripts.functions import (
        blank, bold, cursor, d, draw_box_text, game, move, pad_visible, reset, setting,
        rgb, unbold, x7, xf,
    )


    # prepare the search page
    col = 23
    width = 100
    result_count = 6
    input_col = col + 10
    input_width = width - 12
    query = d.settings_search_query
    caret = min(len(query), d.settings_search_caret)
    focus = d.settings_search_focus
    scroll = d.settings_search_scroll
    search_accent = rgb(*settings_category_accent(d.settings_category))

    try:
        # handle search input
        while True:
            results = find_settings(query)
            focus = max(0, min(focus, len(results)))
            max_scroll = max(0, len(results) - result_count)
            scroll = max(0, min(scroll, max_scroll))
            if focus > 0:
                if focus - 1 < scroll:
                    scroll = focus - 1
                elif focus - 1 >= scroll + result_count:
                    scroll = focus - result_count
            visible = results[scroll:scroll + result_count]

            # keep this window for the next ctrl/cmd+f
            d.settings_search_query = query
            d.settings_search_caret = caret
            d.settings_search_focus = focus
            d.settings_search_scroll = scroll
            cursor(False)
            # stop before the outer border, draw it back if search cleared it
            blank(8, col, 30, col + width + 2)
            for row in range(8, 31):
                move(row, col + width + 3)
                print(f"{x7}│{reset}", end="")
            blank(32, col, 35, 94)
            back_hint = "Click" if setting.mouse_controls else "Esc" if not query else ""
            draw_settings_back("Back to settings", back_hint, search_accent)

            # query field, same size as a setting
            color = search_accent if focus == 0 else x7
            move(8, col)
            print(f"{color}╭{'─' * width}╮{reset}", end="")
            move(9, col)
            print(f"{color}│{reset} {xf}Search: {reset}", end="")
            # slide the text when the cursor reaches the edge
            text_start = max(0, caret - input_width + 1)
            text = query[text_start:text_start + input_width]
            move(9, input_col)
            print(f"{xf}{pad_visible(text, input_width)}{reset}", end="")
            move(9, col + width + 1)
            print(f"{color}│{reset}", end="")
            move(10, col)
            print(f"{color}╰{'─' * width}╯{reset}", end="")

            for index, result in enumerate(visible):
                _, category, _, item = result
                selected = focus == scroll + index + 1
                row = 11 + index * 3
                edge = rgb(*settings_category_accent(category + 1)) if selected else x7
                move(row, col)
                print(f"{edge}╭{'─' * width}╮{reset}", end="")
                move(row + 1, col)
                print(f"{edge}│{reset}", end="")
                move(row + 1, col + 2)
                prefix = "› " if selected else "  "
                name_color = edge if selected else xf
                print(f"{name_color}{bold if selected else unbold}{prefix}{item['name']}{reset}", end="")
                category_name = CATEGORY_ICONS[category] + " " + CATEGORY_NAMES[category]
                move(row + 1, col + width - len(category_name))
                print(f"{x7}{category_name}{reset}", end="")
                move(row + 1, col + width + 1)
                print(f"{edge}│{reset}", end="")
                move(row + 2, col)
                print(f"{edge}╰{'─' * width}╯{reset}", end="")

            if not results:
                message = "No matching settings" if query.strip() else "Search by setting name or what it changes"
                draw_box_text(f"{x7}{message}{reset}", 12, col + 2, 14, col + width - 2)
            if len(results) > result_count:
                move(30, col + 2)
                print(f"{x7}{scroll + 1}–{scroll + len(visible)} of {len(results)} results{reset}", end="")

            if focus > 0:
                _, category, _, item = results[focus - 1]
                hint_accent = rgb(*settings_category_accent(category + 1))
                title = item['name']
                description = setting_description(item)
            else:
                hint_accent = search_accent
                title = "Search settings"
                description = "Select a result to see its description." if results else ""
            move(32, col)
            print(f"{hint_accent}{bold}{title}{reset}", end="")
            draw_box_text(f"{xf}{unbold}{description}{reset}", 33, col, 34, 94)
            help_lines = [("←/→", "Move cursor"), ("↑/↓", "Select result"),
                          ("⏎", "Open result"), ("Esc", "Clear search" if query else "Back")]
            draw_settings_controls(help_lines, hint_accent)

            if focus == 0:
                move(9, input_col + caret - text_start)
                cursor(True)
            sys.stdout.flush()
            k = key(mouse=setting.mouse_controls, shortcuts=True)
            if isinstance(k, dict):
                if k.get("event") == "wheel" and results:
                    if k.get("delta", 0) > 0:
                        focus = max(0, focus - 1)
                    else:
                        focus = min(len(results), focus + 1)
                    continue
                if k.get("event") != "down" or k.get("button") != "left":
                    continue
                if back_button_contains(k["x"], k["y"]):
                    category, selected, position, selection = d.settings_search_return
                    d.settings_category = category
                    d.settings_cursor = selected
                    d.settings_scroll = position
                    d.settings_manual_scroll = getattr(d, "settings_search_return_manual_scroll", False)
                    d.settings_selection = selection
                    d.settings_category_manual_scroll = False
                    d.settings_hover_attr = None
                    game.goto = settings_screen
                    return
                if col - 1 <= k.get("x", -1) <= col + width and 7 <= k.get("y", -1) <= 9:
                    focus = 0
                    caret = max(0, min(len(query), text_start + k["x"] + 1 - input_col))
                    continue
                index = setting_index_at(k["x"], k["y"], len(visible), col, 11, width, 3)
                if index is None:
                    continue
                focus = scroll + index + 1
                d.settings_search_focus = focus
                k = "enter"

            if k in ("ctrl/f", "cmd/f", "command/f", "super/f", "meta/f"):
                focus = 0
            elif k == "esc":
                if query:
                    query = ""
                    caret = 0
                    focus = 0
                    scroll = 0
                else:
                    category, selected, position, selection = d.settings_search_return
                    d.settings_category = category
                    d.settings_cursor = selected
                    d.settings_scroll = position
                    d.settings_manual_scroll = getattr(d, "settings_search_return_manual_scroll", False)
                    d.settings_selection = selection
                    d.settings_category_manual_scroll = False
                    d.settings_hover_attr = None
                    game.goto = settings_screen
                    return
            elif k == "down":
                focus = min(len(results), focus + 1)
            elif k == "up":
                focus = max(0, focus - 1)
            elif k == "enter":
                if focus > 0:
                    settings_search_visit(results[focus - 1][1], results[focus - 1][2])
                    return
            elif focus == 0:
                changed = False
                if k == "left":
                    caret = max(0, caret - 1)
                elif k == "right":
                    caret = min(len(query), caret + 1)
                elif k == "home":
                    caret = 0
                elif k == "end":
                    caret = len(query)
                elif k == "backspace" and caret > 0:
                    query = query[:caret - 1] + query[caret:]
                    caret -= 1
                    changed = True
                elif k == "delete" and caret < len(query):
                    query = query[:caret] + query[caret + 1:]
                    changed = True
                else:
                    text = " " if k == "space" else k
                    if len(text) == 1 and text.isprintable() and len(query) < 256:
                        query = query[:caret] + text + query[caret:]
                        caret += 1
                        changed = True
                if changed:
                    scroll = 0
    finally:
        cursor(False)


def draw_settings_title(accent_rgb):
    if notes() is not None:
        return
    from Scripts.functions import d, move, reset

    columns = shutil.get_terminal_size(fallback=(126, 36)).columns
    frame = (columns, accent_rgb)
    if getattr(d, "settings_title_frame", None) == frame:
        return
    if getattr(d, "settings_title_frame", None) is not None:
        for row in range(2, 7):
            move(row, 1)
            print(reset + " " * columns, end="")
    print(render_ansi_title(OPTIONS_INFO_TITLE_ART, 2, columns, accent_rgb), end="", flush=True)
    d.settings_title_frame = frame


def draw_settings_description(description, accent, *, left=23):
    from Scripts.functions import draw_box_text, reset, unbold, xf

    draw_box_text(f"{reset}{accent}→ {xf}{unbold}{description}{reset}", 33, left, 34, 94)


def draw_category_entry_hint(accent):
    from Scripts.functions import bold, draw_box_text, reset, unbold, xf

    hint = f"{reset}{accent}{bold}[→/⏎]{unbold} {xf}Enter category{reset}"
    draw_box_text(hint, 35, 23, 35, 94)


def centered_sidebar_text(text, style):
    padding = max(0, (SIDEBAR_WIDTH - sum(map(cell_width, text))) // 2)
    return fit_text(" " * padding + style + text, SIDEBAR_WIDTH)


def draw_selected_category(row, label, accent_rgb):
    from Scripts.functions import bold, move, reset, rgb

    accent = rgb(*accent_rgb)
    for offset in range(3):
        move(row + offset, 1)
        print(f"{reset}{accent}│{reset}", end="")
    move(row + 1, 2)
    print(centered_sidebar_text(label, accent + bold), end="")
    move(row + 1, 2)
    print(f"{accent}{bold}›{reset}", end="")


def draw_settings_back(label, hint, accent):
    from Scripts.functions import bold, move, reset, x7, xf

    move(33, 2)
    print(f"{reset}{centered_sidebar_text(label, xf + bold)}", end="")
    move(34, 2)
    key_hint = f"[{settings_key_text(hint)}]" if hint else ""
    print(centered_sidebar_text(key_hint, accent), end="")
    move(36, 1)
    print(f"{x7}╰{'─' * SIDEBAR_WIDTH}┴{reset}", end="")


def draw_settings_controls(help_lines, accent):
    from Scripts.functions import bold, move, reset, unbold, x7, xf

    for index in range(4):
        text = ""
        if index < len(help_lines):
            control, action = help_lines[index]
            text = f"{accent}{bold}[{settings_key_text(control)}]{unbold} {xf}{action[:1].upper() + action[1:]}"
        move(32 + index, 96)
        print(f"{reset}{x7}│ {reset}{fit_text(text, 27)}{reset}{x7} │{reset}", end="")


def settings_screen():

    from Scripts.functions import (
        animation_rate, animations_enabled, bind, blank, bold, d, draw_box_text,
        game, menu_navigation_key, move, rainbow, reset, rgb, setting, settings_editor, shine,
        sound, unbold, visible_len, x7, x8, xf, xlred, xlyellow,
    )


    # Previous screens can leave terminal rows in double-height mode.
    # Reset line geometry before placing the settings controls.
    print("".join(f"\033[{row};1H\033#5" for row in range(7, 37)), end="")

    category = d.settings_category
    tab_labels = CATEGORY_TABS.get(category)
    active_tab = d.settings_tabs.get(category, 0)
    selected_rgb = settings_category_accent(category)
    pane_accent = rgb(*selected_rgb)

    with terminal_frame():
        if CATEGORY_NAMES[category - 1] != "Save & data":
            draw_settings_title(selected_rgb)
        # prepare the settings page
        category_height = 4
        category_view_size = 6
        category_track_height = category_view_size * category_height - 1
        category_scrollbar_col = SIDEBAR_WIDTH + 2
        category_max_scroll = max(0, len(CATEGORY_NAMES) - category_view_size)
        category_labels = [f"{icon} {name}" for icon, name in zip(CATEGORY_ICONS, CATEGORY_NAMES)]
        d.settings_category_scroll = max(0, min(getattr(d, "settings_category_scroll", 0), category_max_scroll))
        if not getattr(d, "settings_category_manual_scroll", False):
            focused_index = d.settings_category - 1
            if focused_index < d.settings_category_scroll:
                d.settings_category_scroll = focused_index
            elif focused_index >= d.settings_category_scroll + category_view_size:
                d.settings_category_scroll = focused_index - category_view_size + 1
        visible_categories = category_labels[d.settings_category_scroll:d.settings_category_scroll + category_view_size]
        for local_index, label in enumerate(visible_categories):
            selected = d.settings_category == d.settings_category_scroll + local_index + 1
            top = 8 + local_index * category_height
            if selected:
                draw_selected_category(top, label, selected_rgb)
            else:
                blank_row = " " * SIDEBAR_WIDTH
                for row, text in ((top, blank_row), (top + 1, centered_sidebar_text(label, x7)), (top + 2, blank_row)):
                    move(row, 1)
                    print(f"{reset}{x7}{unbold}│{text}{x7}│{reset}", end="")
            move(top + 3, 1)
            print(f"{reset}{x7}├{'─' * SIDEBAR_WIDTH}{'┼' if local_index == category_view_size - 1 else '┤'}{reset}",
                  end="")
        category_thumb_height = max(2, round(category_track_height * category_view_size / len(CATEGORY_NAMES)))
        category_thumb_travel = category_track_height - category_thumb_height
        category_thumb_offset = round(category_thumb_travel * d.settings_category_scroll / max(1, category_max_scroll))
        for index in range(category_track_height):
            move(8 + index, category_scrollbar_col)
            thumb = category_thumb_offset <= index < category_thumb_offset + category_thumb_height
            print(f"{pane_accent}{bold}┃{reset}" if thumb else f"{x8}{unbold}│{reset}", end="")

    if CATEGORY_NAMES[d.settings_category - 1] == "Save & data":
        from Scripts.Screens.backup_browser import browse_backups

        browse_backups()
        return

    with terminal_frame():
        page = tab_page(category, active_tab)
        has_test_audio = category == SOUND_CATEGORY and active_tab == 1
        control_accent = pane_accent
        is_keybind_grid = category == CONTROLS_CATEGORY and active_tab == 0
        tiles, grid_headings = keybind_grid(page) if is_keybind_grid else ([], [])

        SETTINGS_COL = 23
        SETTINGS_ROW = 11 if tab_labels else 8
        BOX_WIDTH = 100
        BOX_HEIGHT = 3
        dropdown = (
            settings_editor.item if settings_editor.active and settings_editor.item["type"] == "choice"
            else None
        )
        dropdown_extra = len(dropdown["choices"]) + 1 if dropdown is not None else 0
        SETTINGS_VIEW_SIZE = len(page) if is_keybind_grid else 6 if tab_labels else 7
        if dropdown is not None:
            SETTINGS_VIEW_SIZE = (31 - SETTINGS_ROW - dropdown_extra) // BOX_HEIGHT
        SETTINGS_SCROLLBAR_COL = SETTINGS_COL + BOX_WIDTH + 3
        SLIDER_DISPLAYS = (
            "volume",
            "animation_speed",
            "duration",
            "difficulty",
            "victory_celebration",
            "number",
        )
        scroll_item_count = len(page) + int(has_test_audio)
        if not scroll_item_count:
            d.settings_selection = "category"
        d.settings_cursor = max(1, min(d.settings_cursor, scroll_item_count))
        max_scroll = max(0, scroll_item_count - SETTINGS_VIEW_SIZE)
        d.settings_scroll = max(0, min(getattr(d, "settings_scroll", 0), max_scroll))
        if d.settings_selection == "setting" and (dropdown is not None or not getattr(d, "settings_manual_scroll", False)):
            cursor_index = d.settings_cursor - 1
            if cursor_index < d.settings_scroll:
                d.settings_scroll = cursor_index
            elif cursor_index >= d.settings_scroll + SETTINGS_VIEW_SIZE:
                d.settings_scroll = cursor_index - SETTINGS_VIEW_SIZE + 1
        visible_page = page[
            d.settings_scroll:d.settings_scroll + SETTINGS_VIEW_SIZE
        ]
        focused_visible = d.settings_scroll <= d.settings_cursor - 1 < d.settings_scroll + SETTINGS_VIEW_SIZE
        test_audio_visible = (
            has_test_audio
            and d.settings_scroll == max_scroll
            and len(visible_page) < SETTINGS_VIEW_SIZE
        )
        if d.settings_selection == "setting":
            d.settings_last_visited = (d.settings_category, d.settings_cursor, d.settings_scroll, "setting")
        test_audio_row = SETTINGS_ROW + len(visible_page) * BOX_HEIGHT + dropdown_extra
        dropdown_row = SETTINGS_ROW + (d.settings_cursor - 1 - d.settings_scroll) * BOX_HEIGHT
        def setting_row(index):
            row = SETTINGS_ROW + index * BOX_HEIGHT
            return row + dropdown_extra if dropdown is not None and row > dropdown_row else row
        category_focused = d.settings_selection == "category"
        visually_editing = (
            settings_editor.active
            and not getattr(d, "settings_slider_dragging", False)
        )

        slider_label_width = slider_label_width_for_page(page)

        def draw_description_line(row, text, color=xf, strong=False):
            text = str(text).replace("\n", " ")
            if len(text) > 72:
                text = text[:69].rstrip() + "..."
            move(row, 23)
            print(f"{reset}{color}{bold if strong else unbold}{text:<72}{reset}", end="")

        def choice_options(item):
            options = []
            for choice in item.get("choices", []):
                if item["attr"] == "inventory_sort_order":
                    label = inventory_sort_order_label(setting, choice)
                else:
                    label = format_setting_value(item, choice)
                options.append((choice, label))
            return options

        def unavailable_active(item):
            return item["attr"] == getattr(d, "settings_unavailable_attr", None) and time.monotonic() < getattr(d, "settings_unavailable_until", 0)

        def show_unavailable(item):
            d.settings_unavailable_attr = item["attr"]
            d.settings_unavailable_until = time.monotonic() + 0.8
            if settings_editor.active:
                settings_editor.commit()
            settings_editor.clear()
            settings_editor.message = "Coming soon!"
            sound("map_locked")

        def setting_value_text(item, label, color, selected=False):
            # values update immediately, even while dragging or scrolling a slider.
            if label == "[press a key]":
                color = rgb(255, 255, 255)
            return f"{reset}{color}{bold if selected else ''}{label}{reset}", len(label)

        def audio_test_active():
            return test_audio_visible and time.monotonic() < getattr(d, "settings_audio_test_until", 0)

        def draw_value_description(item, value, description):
            """The description of a setting, or its warning while the value is above the safe range."""
            blank(33, 22, 34, 95)
            limit = item.get("warn_above")
            if limit is not None and value is not None and value > limit:
                draw_settings_description("⚠ " + item["warning"].format(limit=limit), xlyellow)
            else:
                draw_settings_description(description, xf)

        def draw_slider_setting_value(item, raw_value, row, selected, flash=False):
            with terminal_frame((row + 1, SETTINGS_COL + 2, row + 1, SETTINGS_COL + BOX_WIDTH - 1), synchronized=False):
                label_width = slider_label_width
                formatted_value = format_setting_value(item, raw_value)
                label = f"{formatted_value:>{label_width}}"
                slider_width = slider_step_count(item) + 1 + 1 + label_width
                move(row + 1, SETTINGS_COL + BOX_WIDTH - slider_width)
                state_color = xlred if flash else x7 if setting_is_off(item, raw_value) else control_accent
                label_color = state_color if selected else xf
                if item.get("display") == "difficulty" and raw_value == 3:
                    label_color = xlred
                track = colored_slider_track(item, raw_value, state_color, x8, show_span=getattr(setting, "slider_defaults", True))
                label, _ = setting_value_text(item, label, label_color, selected)
                print(
                    f"{track} {label}{reset}",
                    end="",
                    flush=True,
                )

        preview_attrs = {"text_shine", "rainbow_text", "animation_speed"}

        def name_preview_active(item):
            selected = d.settings_selection == "setting" and d.settings_cursor - 1 == page.index(item)
            return animations_enabled() and item["attr"] in preview_attrs and (selected or item["attr"] == getattr(d, "settings_hover_attr", None))

        def draw_setting_name(item, row, selected=False, editing=False, flash=False, locked=False):
            with terminal_frame((row + 1, SETTINGS_COL + 2, row + 1, SETTINGS_COL + BOX_WIDTH - 1), synchronized=False):
                move(row + 1, SETTINGS_COL + 2)
                blocked = unavailable_active(item)
                prefix = "× " if blocked else "› " if selected else "  "
                color = xlred if blocked or flash else x7 if locked else pane_accent if selected else xf
                name = f"{color}{bold if selected or editing else unbold}{item['name']}{reset}"
                if not blocked and not flash and not locked and name_preview_active(item):
                    # preview the effect on its name, leave on/off and numbers alone
                    offset = time.monotonic()
                    if item["attr"] == "rainbow_text":
                        name = rainbow(item["name"], offset=offset * 0.3, bold=True, preview=True)
                    else:
                        rate = animation_rate()
                        if item["attr"] == "animation_speed" and settings_editor.active and settings_editor.item is item:
                            rate = settings_editor.value
                        name = shine(item["name"], offset=offset * 0.65, color=selected_rgb, bold=True, preview=True, speed=rate)
                lock_icon = "🔒 " if locked and selected else ""
                print(f"{color}{prefix}{lock_icon}{name}{reset}" + "  ", end="", flush=True)


        def play_boolean_toggle_sound(value):
            sound("map_switch2" if value else "map_switch3")

        def setting_value_contains(x, item, value):
            if item.get("display") in SLIDER_DISPLAYS:
                label_width = slider_label_width
                width = slider_step_count(item) + 2 + label_width
                return x >= SETTINGS_COL + BOX_WIDTH - width - 1
            elif item["type"] == "bool":
                return boolean_control_contains(x, SETTINGS_COL, BOX_WIDTH, slider_label_width)
            elif item["type"] == "choice":
                return False
            else:
                display_value = format_setting_value(item, value)
                if item["attr"] == "inventory_sort_order":
                    display_value = inventory_sort_order_label(setting, value)
                width = max(3, len(str(display_value)))
            return x >= SETTINGS_COL + BOX_WIDTH - width - 1

        def draw_setting_value(item, raw_value, value, row, is_selected, is_editing, is_edit_flash, is_locked):
            with terminal_frame((row + 1, SETTINGS_COL + 2, row + 1, SETTINGS_COL + BOX_WIDTH - 1), synchronized=False):
                if is_locked:
                    value = f"Locked · {value}"
                    move(row + 1, SETTINGS_COL + BOX_WIDTH - len(value) - 1)
                    print(f"{x7}{bold if is_selected else ''}{value}{reset}", end="")
                elif item.get("disabled"):
                    active = unavailable_active(item)
                    value = "Coming soon!" if active else "Coming soon"
                    move(row + 1, SETTINGS_COL + BOX_WIDTH - 12)
                    print(f"{xlred if active else x7}{bold if active else ''}{value:>12}{reset}", end="", flush=True)
                elif item.get("display") in SLIDER_DISPLAYS:
                    draw_slider_setting_value(
                        item,
                        raw_value,
                        row,
                        selected=is_selected,
                        flash=is_edit_flash,
                    )
                elif item["type"] == "bool":
                    before_dot, dot, after_dot, label = ("──", "●", "", "On") if raw_value else ("", "●", "──", "Off")
                    label = f"{label:>{slider_label_width}}"
                    slider_width = 3 + 1 + slider_label_width
                    move(row + 1, SETTINGS_COL + BOX_WIDTH - slider_width)
                    state_color = xlred if is_edit_flash else control_accent if raw_value else x7
                    label_color = state_color if is_selected else xf
                    label, _ = setting_value_text(item, label, label_color, is_selected)
                    print(
                        f"{x8}{before_dot}{state_color}{dot}{x8}{after_dot} "
                        f"{label}{reset}",
                        end="",
                        flush=True,
                    )
                elif item["type"] == "choice":
                    label = dict(choice_options(item)).get(raw_value, value)
                    marker = "▲" if dropdown is item else "▼"
                    width = visible_len(label) + 2
                    move(row + 1, SETTINGS_COL + BOX_WIDTH - width)
                    print(f"{reset}{xf}{label} {pane_accent}{marker}{reset}", end="")
                else:
                    value_color = xlred if is_edit_flash else pane_accent if is_selected else xf
                    rendered, width = setting_value_text(item, value, value_color, is_selected and not is_editing)
                    move(row + 1, SETTINGS_COL + BOX_WIDTH - width)
                    print(rendered, end="", flush=True)


        # blanks from top left to bottom right (row, col style)
        blank(8, SETTINGS_COL, 30, SETTINGS_SCROLLBAR_COL - 1)
        for border_row in range(8, 31):
            move(border_row, SETTINGS_SCROLLBAR_COL)
            print(f"{reset}{x7}│{reset}", end="")
        if tab_labels:
            draw_tab_bar(tab_labels, active_tab, (selected_rgb,) * len(tab_labels), inactive_edge=x7)
    
        if not scroll_item_count:
            move(10, SETTINGS_COL + 2)
            print(f"{xf}No experimental settings are available.{reset}", end="")
            blank(32, 22, 35, 95)
            draw_description_line(32, f"Currently selected: {CATEGORY_NAMES[category - 1]}", pane_accent, True)
            draw_settings_description(CATEGORY_DESCRIPTIONS[category - 1], pane_accent)

        for heading_row, heading in grid_headings:
            move(heading_row, SETTINGS_COL + 2)
            print(f"{reset}{pane_accent}{bold}{heading.center(98)}{reset}", end="")

        for visible_index, item in enumerate(visible_page):
            item_index = d.settings_scroll + visible_index

            try:
                obj = setting

                value = getattr(obj, item["attr"], item.get("default"))
            except Exception as e:
                move(10, 40)
                print(f"ERROR: {e}", end="")
                return

            if (
                settings_editor.active
                and item_index == d.settings_cursor - 1
                and settings_editor.item is item
            ):
                value = settings_editor.value
            is_locked = setting.setting_is_locked(item["attr"])
            if is_locked:
                value = setting.effective_setting(item["attr"])
            raw_value = value
            value = settings_key_label(value) if item["type"] == "keybind" else format_setting_value(item, value)
            if (
                is_locked
                and item["attr"] in {"inventory_sorting", "inventory_sort_order"}
            ):
                value = "Sorting off"
            if item["attr"] == "inventory_sort_order":
                value = inventory_sort_order_label(setting, raw_value)

            row = setting_row(visible_index)
            is_selected = (
                item_index == d.settings_cursor - 1
                and d.settings_selection == "setting"
            )
            is_editing = is_selected and visually_editing and dropdown is None
            blocked = unavailable_active(item)
            border_color = xlred if blocked else pane_accent if is_selected else x7
            is_edit_flash = is_editing and getattr(d, "settings_edit_flash", False)
            edit_border_color = xlred if is_edit_flash else pane_accent

            if is_keybind_grid:
                draw_keybind_tile(tiles[visible_index], item["name"], value, is_selected,
                                  is_editing, is_edit_flash, pane_accent)
            elif dropdown is item:
                width = BOX_WIDTH
                move(row, SETTINGS_COL)
                print(f"{reset}{pane_accent}╭{'─' * width}╮{reset}", end="")
                move(row + 1, SETTINGS_COL)
                print(f"{pane_accent}│ {bold}{item['name']}{reset}", end="")
                move(row + 1, SETTINGS_COL + width + 1)
                print(f"{pane_accent}│{reset}", end="")
                draw_setting_value(item, raw_value, value, row, True, False, False, False)
                move(row + 2, SETTINGS_COL)
                print(f"{pane_accent}├{'─' * width}┤{reset}", end="")
                for option_index, (choice, label) in enumerate(choice_options(item)):
                    move(row + 3 + option_index, SETTINGS_COL)
                    active = choice == settings_editor.value
                    current_mark = "✓" if choice == settings_editor.original_value else " "
                    right = f"{current_mark} {label}"
                    right_width = visible_len(right)
                    description = choice_description(item, choice)
                    ink = pane_accent + bold if active else xf
                    left = fit_text(("› " if active else "  ") + description, width - right_width - 3)
                    print(f"{pane_accent}│ {ink}{left}{ink} {right}{reset} {pane_accent}│{reset}", end="")
                move(row + 2 + dropdown_extra, SETTINGS_COL)
                print(f"{pane_accent}╰{'─' * width}╯{reset}", end="")
            else:
                # top
                print(reset, end="")
                move(row, SETTINGS_COL)
                if is_editing:
                    print(f"{edit_border_color}{bold}╔" + "═" * BOX_WIDTH + f"╗{reset}", end="")
                else:
                    print(f"{border_color}╭" + "─" * BOX_WIDTH + "╮", end="")

                # middle
                move(row + 1, SETTINGS_COL)
                if is_editing:
                    print(f"{edit_border_color}{bold}║{reset}", end="")
                else:
                    print(f"{border_color}│", end="")

                move(row + 1, SETTINGS_COL + 2)

                draw_setting_name(item, row, selected=is_selected, editing=is_editing, flash=is_edit_flash, locked=is_locked)

                if is_editing and item["type"] == "keybind":
                    value = "[press a key]"
                value = str(value)
                move(row + 1, SETTINGS_COL + BOX_WIDTH + 1)
                if is_editing:
                    print(f"{edit_border_color}{bold}║{reset}", end="")
                else:
                    print(f"{border_color}│", end="")
                draw_setting_value(item, raw_value, value, row, is_selected, is_editing, is_edit_flash, is_locked)

                # bottom
                if visible_index != 7:
                    move(row + 2, SETTINGS_COL)
                    if is_editing:
                        print(f"{edit_border_color}{bold}╚" + "═" * BOX_WIDTH + f"╝{reset}", end="")
                    else:
                        print(f"{border_color}╰" + "─" * BOX_WIDTH + "╯", end="")
            if visible_index != len(visible_page) - 1:
                continue

            current_is_test_audio = (
                has_test_audio
                and d.settings_cursor == len(page) + 1
            )
            if current_is_test_audio:
                current = {
                    "name": "Test audio",
                    "attr": "test_audio",
                    "description": "Play the configured audio test sound.",
                    "accepted": ["Enter", "Click"],
                }
                current_is_locked = False
            else:
                current = page[d.settings_cursor - 1]
                current_is_locked = setting.setting_is_locked(current["attr"])
            # description
            blank(32,22, 35,95)
            if d.settings_selection == "setting":
                title = "Editing" if visually_editing and dropdown is None else "Currently selected"
                draw_description_line(32, f"{title}: {current['name']}", pane_accent, True)
                description = setting_description(current)
                if current_is_locked:
                    description = setting.setting_lock_message(current["attr"]) + " " + description
                elif settings_editor.message and not settings_editor.message.startswith("Press a key."):
                    message = settings_editor.message
                    if d.settings_category == CONTROLS_CATEGORY:
                        for key_item in page:
                            message = message.replace(f"assigned to {key_item['attr']}.", f"assigned to {key_item['name']}.")
                    description = message + " " + description
                live = settings_editor.value if settings_editor.active and settings_editor.item is current else getattr(setting, current["attr"], None)
                draw_value_description(current, live, description)
            else:
                settings_category = CATEGORY_NAMES
                settings_category_descriptions = CATEGORY_DESCRIPTIONS
                draw_description_line(32, f"Currently selected: {settings_category[d.settings_category - 1]}", pane_accent, True)
                draw_settings_description(settings_category_descriptions[d.settings_category - 1], pane_accent)
                draw_category_entry_hint(pane_accent)

        def draw_test_audio():
            selected = d.settings_selection == "setting" and d.settings_cursor == len(page) + 1
            active = audio_test_active()
            color = pane_accent if active or selected else x7
            move(test_audio_row, SETTINGS_COL)
            print(f"{color}{bold if active else ''}╭" + "─" * BOX_WIDTH + f"╮{reset}", end="")
            move(test_audio_row + 1, SETTINGS_COL)
            print(f"{color}│{reset}", end="")
            move(test_audio_row + 1, SETTINGS_COL + 2)
            name = "✓ Test audio" if active else "› Test audio" if selected else "  Test audio"
            print(f"{color}{bold if active or selected else ''}{name.ljust(13)}{reset}", end="")
            status = 'Muted' if active and setting.disable_audio_completely else 'Sound played' if active else 'Play'
            move(test_audio_row + 1, SETTINGS_COL + BOX_WIDTH - 13)
            print(f"{color}{status:>13}{reset}", end="")
            move(test_audio_row + 1, SETTINGS_COL + BOX_WIDTH + 1)
            print(f"{color}│{reset}", end="")
            move(test_audio_row + 2, SETTINGS_COL)
            print(f"{color}╰" + "─" * BOX_WIDTH + f"╯{reset}", end="", flush=True)

        if test_audio_visible:
            draw_test_audio()

        if scroll_item_count > SETTINGS_VIEW_SIZE:
            track_height = SETTINGS_VIEW_SIZE * BOX_HEIGHT + dropdown_extra
            thumb_height = max(
                2,
                round(track_height * SETTINGS_VIEW_SIZE / scroll_item_count),
            )
            thumb_offset = round(
                (track_height - thumb_height)
                * d.settings_scroll
                / max(1, max_scroll)
            )
            scrollbar_col = SETTINGS_SCROLLBAR_COL
            for track_index in range(track_height):
                move(SETTINGS_ROW + track_index, scrollbar_col)
                if thumb_offset <= track_index < thumb_offset + thumb_height:
                    print(f"{pane_accent}{bold}┃{reset}", end="")
                else:
                    print(f"{x7}│{reset}", end="")

        if dropdown is not None:
            help_lines = [("↑/↓", "Choose option"), (f"⏎/{bind.back.upper()}", "Save choice"), ("Esc", "Cancel")]
        elif visually_editing:
            if settings_editor.item["type"] == "keybind":
                help_lines = [("Key", "use this key"), ("Esc", "cancel"), ("↑/↓", "keep & move"), ("Ctrl+F", "search")]
            else:
                help_lines = [("↑/↓", "keep & move"), ("←/→", "change value"), (f"⏎/{bind.back.upper()}", "keep change"), ("Esc", "cancel")]
        elif d.settings_selection == "setting":
            help_lines = ([("Arrows", "move between keys"), ("Esc", "categories")] if is_keybind_grid
                          else [("↑/↓", "switch setting"), ("←/Esc", "categories")])
            action = "see help on left" if current_is_locked else "test audio" if current_is_test_audio else "coming soon" if current.get("disabled") else "open dropdown" if current["type"] == "choice" else "run action" if current["type"] == "action" else "toggle switch" if current["type"] == "bool" else "edit setting"
            help_lines.append(("Locked" if current_is_locked else "⏎", action))
            help_lines.append(("Tab", "switch tab") if tab_labels else ("Ctrl+F", "search"))
        else:
            help_lines = [("↑/↓", "switch category"), ("→/⏎", "enter category"), ("Esc", "exit settings"), ("Ctrl+F", "search")]
        draw_settings_controls(help_lines, pane_accent)
        back_hint = f"{bind.back.upper()}/Esc" if category_focused else ""
        if setting.mouse_controls and dropdown is None:
            back_hint = f"Click or {back_hint}" if back_hint else "Click"
        draw_settings_back(way_back()[1], back_hint, pane_accent)

        print("", end="", flush=True)
    if getattr(d, "settings_edit_flash", False):
        d.settings_edit_flash = False
        time.sleep(0.18)
        game.goto = settings_screen
        return

    def switch_tab(index):
        if settings_editor.active:
            result = settings_editor.commit()
            if result == "saved" and category == SOUND_CATEGORY:
                sound("REFRESH_AUDIO")
        settings_editor.clear()
        d.settings_tabs[category] = index
        d.settings_selection = "setting"
        d.settings_cursor = 1
        d.settings_scroll = 0
        d.settings_manual_scroll = False
        d.settings_hover_attr = None
        d.settings_audio_test_until = 0
        sound("map_switch2" if index >= active_tab else "map_switch3")
        game.goto = settings_screen

    # handle settings input
    while True:
            k = key(
                timeout=(
                    0.04
                    if any(name_preview_active(item) for item in visible_page)
                    or (test_audio_visible and getattr(d, "settings_audio_test_until", 0))
                    or getattr(d, "settings_unavailable_until", 0)
                    else None
                ),
                mouse=setting.mouse_controls,
                hover=True,
                shortcuts=True,
            )

            if k == "TIMEOUT":
                for index, item in enumerate(visible_page):
                    if dropdown is None and name_preview_active(item):
                        selected = d.settings_selection == "setting" and d.settings_cursor - 1 == d.settings_scroll + index
                        editing = visually_editing and selected
                        draw_setting_name(item, SETTINGS_ROW + index * BOX_HEIGHT, selected=selected, editing=editing, locked=setting.setting_is_locked(item["attr"]))
                if getattr(d, "settings_unavailable_until", 0):
                    if time.monotonic() >= d.settings_unavailable_until:
                        d.settings_unavailable_until = 0
                    game.goto = settings_screen
                    return
                if test_audio_visible and getattr(d, "settings_audio_test_until", 0):
                    draw_test_audio()
                    if not audio_test_active():
                        d.settings_audio_test_until = 0
                sys.stdout.flush()
                continue

            if dropdown is not None:
                event = k
                if isinstance(k, dict):
                    if k.get("event") == "wheel" and SETTINGS_COL - 1 <= k["x"] <= SETTINGS_SCROLLBAR_COL:
                        event = "up" if k.get("delta", 0) > 0 else "down"
                    elif k.get("event") == "down" and k.get("button") == "left":
                        option = k["y"] - dropdown_row - 2
                        if SETTINGS_COL - 1 <= k["x"] <= SETTINGS_COL + BOX_WIDTH and 0 <= option < len(dropdown["choices"]):
                            settings_editor.set_value(dropdown["choices"][option])
                            event = "enter"
                        else:
                            index = tab_at(k["x"], k["y"], len(tab_labels)) if tab_labels else None
                            settings_editor.cancel()
                            if index is not None and index != active_tab:
                                switch_tab(index)
                            else:
                                sound("map_left")
                                game.goto = settings_screen
                            return
                    else:
                        continue
                if not isinstance(event, str):
                    continue
                pressed = event.lower()
                if pressed in ("enter", bind.confirm.lower(), bind.back.lower()):
                    original = settings_editor.original_value
                    result = settings_editor.commit()
                    if result == "saved" and dropdown["attr"] == "music_selection" and setting.music_selection != original:
                        track = choose_house_music(setting.music_selection)
                        if track != getattr(game, "house_music", None):
                            game.house_music = track
                            sound(f"CROSSFADE {track} 0.8")
                    sound("map_switch2")
                elif pressed in ("esc", bind.deny.lower()):
                    settings_editor.cancel()
                    sound("map_left")
                else:
                    direction = menu_navigation_key(pressed)
                    if direction not in ("up", "down", "left", "right"):
                        continue
                    forward = direction in ("down", "right")
                    settings_editor.handle_key("right" if forward else "left")
                    sound("map_switch2" if forward else "map_switch3")
                game.goto = settings_screen
                return

            if isinstance(k, str) and k.lower() in ("ctrl/f", "cmd/f", "command/f", "super/f", "meta/f"):
                open_settings_search()
                return

            if tab_labels and isinstance(k, str) and k.lower() in ("tab", "shift/tab") and not settings_editor.active:
                direction = 1 if k.lower() == "tab" else -1
                switch_tab((active_tab + direction) % len(tab_labels))
                return

            if isinstance(k, dict):
                mouse_event = k.get("event")
                if getattr(d, "settings_slider_dragging", False):
                    if k.get("button") == "left" and mouse_event in ("drag", "up"):
                        item = settings_editor.item
                        value = volume_value_at_mouse(
                            k["x"], item, SETTINGS_COL, BOX_WIDTH, clamp=True, label_width=slider_label_width,
                        )
                        if value != settings_editor.value:
                            settings_editor.set_value(value)
                            if mouse_event == "drag":
                                row = SETTINGS_ROW + (d.settings_cursor - 1 - d.settings_scroll) * BOX_HEIGHT
                                draw_slider_setting_value(item, value, row, selected=True)
                                if "warn_above" in item:
                                    draw_value_description(item, value, setting_description(item))
                        if mouse_event == "up":
                            d.settings_slider_dragging = False
                            d.settings_click_sound = False
                            settings_editor.commit()
                            if d.settings_category == SOUND_CATEGORY:
                                sound("REFRESH_AUDIO")
                            game.goto = settings_screen
                            return
                    continue
                if tab_labels and mouse_event == "down" and k.get("button") == "left":
                    clicked_tab = tab_at(k["x"], k["y"], len(tab_labels))
                    if clicked_tab is not None:
                        if clicked_tab != active_tab or category_focused:
                            switch_tab(clicked_tab)
                            return
                        continue
                if is_keybind_grid and k["x"] >= SETTINGS_COL - 1:
                    if mouse_event == "down":
                        tile = next((tile for tile in tiles if tile.contains(k["x"], k["y"])), None)
                        if tile is not None and k.get("button") in ("left", "right"):
                            item = page[tile.index]
                            if settings_editor.active:
                                if settings_editor.item is item and k["button"] == "left":
                                    continue
                                settings_editor.commit()
                            settings_editor.clear()
                            d.settings_selection = "setting"
                            d.settings_cursor = tile.index + 1
                            if k["button"] == "left":
                                settings_editor.begin(item, setting)
                                sound("map_right")
                            game.goto = settings_screen
                            return
                    continue
                if mouse_event == "move":
                    index = setting_index_at(k["x"], k["y"], len(visible_page), SETTINGS_COL, SETTINGS_ROW, BOX_WIDTH, BOX_HEIGHT)
                    hovered = visible_page[index]["attr"] if index is not None else None
                    if hovered != getattr(d, "settings_hover_attr", None):
                        d.settings_hover_attr = hovered
                        game.goto = settings_screen
                        return
                    continue
                if mouse_event == "up" and k.get("button") == "left":
                    d.settings_category_scrollbar_dragging = False
                    d.settings_scrollbar_dragging = False
                over_category_sidebar = 0 <= k.get("x", -1) <= category_scrollbar_col - 1 and 7 <= k.get("y", -1) < 7 + category_track_height
                if mouse_event == "wheel" and over_category_sidebar:
                    direction = -1 if k.get("delta", 0) > 0 else 1
                    new_scroll = max(0, min(category_max_scroll, d.settings_category_scroll + direction))
                    if new_scroll != d.settings_category_scroll:
                        d.settings_category_scroll = new_scroll
                        d.settings_category_manual_scroll = True
                        sound("map_switch3" if direction < 0 else "map_switch2")
                        game.goto = settings_screen
                        return
                    continue
                dragging_categories = getattr(d, "settings_category_scrollbar_dragging", False)
                on_category_scrollbar = over_category_sidebar and k.get("x") == category_scrollbar_col - 1
                if k.get("button") == "left" and ((mouse_event == "down" and on_category_scrollbar) or (mouse_event == "drag" and dragging_categories)):
                    position = max(0, min(category_track_height - 1, k["y"] - 7))
                    if mouse_event == "down":
                        on_thumb = category_thumb_offset <= position < category_thumb_offset + category_thumb_height
                        d.settings_category_scrollbar_grab = position - category_thumb_offset if on_thumb else category_thumb_height // 2
                    grab = getattr(d, "settings_category_scrollbar_grab", category_thumb_height // 2)
                    d.settings_category_scroll = max(0, min(category_max_scroll, round((position - grab) * category_max_scroll / max(1, category_thumb_travel))))
                    d.settings_category_manual_scroll = True
                    d.settings_category_scrollbar_dragging = True
                    game.goto = settings_screen
                    return
                if mouse_event == "down":
                    d.settings_category_scrollbar_dragging = False
                if mouse_event in ("down", "drag") and k.get("button") == "left" and max_scroll and (
                    (mouse_event == "drag" and getattr(d, "settings_scrollbar_dragging", False))
                    or (mouse_event == "down" and k.get("x") == SETTINGS_SCROLLBAR_COL - 1 and SETTINGS_ROW - 1 <= k.get("y", -1) < SETTINGS_ROW - 1 + SETTINGS_VIEW_SIZE * BOX_HEIGHT)
                ):
                    d.settings_scrollbar_dragging = True
                    position = max(0, min(SETTINGS_VIEW_SIZE * BOX_HEIGHT - 1, k["y"] - SETTINGS_ROW + 1))
                    thumb_travel = track_height - thumb_height
                    if mouse_event == "down":
                        on_thumb = thumb_offset <= position < thumb_offset + thumb_height
                        d.settings_scrollbar_grab = position - thumb_offset if on_thumb else thumb_height // 2
                    grab = getattr(d, "settings_scrollbar_grab", thumb_height // 2)
                    d.settings_scroll = max(0, min(max_scroll, round((position - grab) * max_scroll / max(1, thumb_travel))))
                    d.settings_manual_scroll = True
                    game.goto = settings_screen
                    return
                if mouse_event == "down":
                    d.settings_scrollbar_dragging = False
                if mouse_event == "drag":
                    continue
                if mouse_event == "wheel" and getattr(d, "settings_scrollbar_dragging", False):
                    continue
                if (
                    mouse_event == "down"
                    and k.get("button") == "left"
                    and test_audio_visible
                    and SETTINGS_COL - 1 <= k.get("x", -1) <= SETTINGS_COL + BOX_WIDTH
                    and test_audio_row - 1 <= k.get("y", -1) <= test_audio_row + 1
                ):
                    if settings_editor.active:
                        settings_editor.commit()
                        sound("REFRESH_AUDIO")
                    settings_editor.clear()
                    d.settings_slider_dragging = False
                    d.settings_selection = "setting"
                    d.settings_cursor = len(page) + 1
                    d.settings_audio_test_until = time.monotonic() + 0.45
                    sound("sound_test")
                    game.goto = settings_screen
                    return
                if (
                    mouse_event == "down"
                    and k.get("button") == "left"
                    and back_button_contains(k["x"], k["y"])
                ):
                    settings_editor.clear()
                    d.settings_slider_dragging = False
                    sound("map_left")
                    game.goto = way_back()[0]
                    return

                if mouse_event == "wheel":
                    local_hovered_index = setting_index_at(
                        k["x"],
                        k["y"],
                        len(visible_page),
                        SETTINGS_COL,
                        SETTINGS_ROW,
                        BOX_WIDTH,
                        BOX_HEIGHT,
                    )
                    on_scrollbar = (
                        max_scroll > 0
                        and k.get("x", -1) == SETTINGS_SCROLLBAR_COL - 1
                        and SETTINGS_ROW - 1
                        <= k.get("y", -1)
                        < SETTINGS_ROW - 1 + SETTINGS_VIEW_SIZE * BOX_HEIGHT
                    )
                    wheel_up = k.get("delta", 0) > 0
                    hovered_index = None
                    hovered = None
                    current_value = None
                    over_value = False
                    if local_hovered_index is not None:
                        hovered_index = d.settings_scroll + local_hovered_index
                        hovered = page[hovered_index]
                        current_value = getattr(setting, hovered["attr"], hovered.get("default"))
                        if settings_editor.active and settings_editor.item is hovered:
                            current_value = settings_editor.value
                        over_value = (
                            d.settings_selection == "setting"
                            and d.settings_cursor - 1 == hovered_index
                            and k.get("y")
                            == SETTINGS_ROW
                            + local_hovered_index * BOX_HEIGHT
                            and setting_value_contains(
                                k.get("x", -1),
                                hovered,
                                current_value,
                            )
                        )

                    inside_settings_area = (
                        SETTINGS_COL - 1
                        <= k.get("x", -1)
                        <= SETTINGS_SCROLLBAR_COL
                        and SETTINGS_ROW - 1 <= k.get("y", -1) < 31
                    )

                    if on_scrollbar or (inside_settings_area and not over_value):
                        scroll_direction = -1 if wheel_up else 1
                        new_scroll = max(
                            0,
                            min(max_scroll, d.settings_scroll + scroll_direction),
                        )
                        if new_scroll != d.settings_scroll:
                            d.settings_scroll = new_scroll
                            d.settings_manual_scroll = True
                            sound("map_switch3" if wheel_up else "map_switch2")
                            game.goto = settings_screen
                            return
                        continue

                    if hovered is None:
                        continue

                    if (
                        hovered.get("disabled")
                        or setting.setting_is_locked(hovered["attr"])
                        or hovered["type"] in ("keybind", "action")
                    ):
                        sound("map_locked" if hovered.get("disabled") or setting.setting_is_locked(hovered["attr"]) else "error2")
                        continue

                    if settings_editor.active and settings_editor.item is not hovered:
                        settings_editor.commit()
                    direction = 1 if wheel_up else -1

                    if hovered["type"] == "bool":
                        new_value = not current_value
                    elif hovered["type"] == "slider":
                        step = hovered.get("step", 1)
                        new_value = max(
                            hovered.get("min", current_value),
                            min(
                                hovered.get("max", current_value),
                                current_value + direction * step,
                            ),
                        )
                        if isinstance(step, float):
                            decimals = max(
                                0,
                                len(str(step).partition(".")[2]),
                            )
                            new_value = round(new_value, decimals)
                    else:
                        continue

                    if new_value == current_value:
                        continue
                    if settings_editor.active and settings_editor.item is hovered:
                        settings_editor.set_value(new_value)
                        game.goto = settings_screen
                        return
                    setattr(setting, hovered["attr"], new_value)
                    setting.save()
                    settings_editor.clear()
                    d.settings_selection = "setting"
                    d.settings_cursor = hovered_index + 1
                    if d.settings_category == SOUND_CATEGORY:
                        sound("REFRESH_AUDIO")
                    if hovered["type"] == "bool":
                        play_boolean_toggle_sound(new_value)
                    else:
                        sound("map_switch2" if direction > 0 else "map_switch3")
                    game.goto = settings_screen
                    return

                if mouse_event == "up" and k.get("button") in ("left", "right"):
                    # the click sound already played on mouse down
                    d.settings_click_sound = False
                    continue

                if mouse_event == "down" and k.get("button") == "right":
                    if (
                        test_audio_visible
                        and SETTINGS_COL - 1 <= k.get("x", -1) <= SETTINGS_COL + BOX_WIDTH
                        and test_audio_row - 1 <= k.get("y", -1) <= test_audio_row + 1
                    ):
                        if settings_editor.active:
                            settings_editor.commit()
                            sound("REFRESH_AUDIO")
                        settings_editor.clear()
                        d.settings_slider_dragging = False
                        d.settings_selection = "setting"
                        d.settings_cursor = len(page) + 1
                        game.goto = settings_screen
                        return
                    right_clicked_index = setting_index_at(
                        k["x"], k["y"], len(visible_page),
                        SETTINGS_COL, SETTINGS_ROW, BOX_WIDTH, BOX_HEIGHT,
                    )
                    if right_clicked_index is not None:
                        if settings_editor.active:
                            settings_editor.commit()
                            if d.settings_category == SOUND_CATEGORY:
                                sound("REFRESH_AUDIO")
                        settings_editor.clear()
                        d.settings_slider_dragging = False
                        d.settings_selection = "setting"
                        d.settings_cursor = d.settings_scroll + right_clicked_index + 1
                        game.goto = settings_screen
                        return
                    continue

                if mouse_event in ("down", "double") and k.get("button") == "left":
                    # mouse starts at 0, drawing starts at 1
                    clicked_index = setting_index_at(
                        k["x"],
                        k["y"],
                        len(visible_page),
                        SETTINGS_COL,
                        SETTINGS_ROW,
                        BOX_WIDTH,
                        BOX_HEIGHT,
                    )

                    if clicked_index is not None:
                        local_clicked_index = clicked_index
                        clicked_index = d.settings_scroll + local_clicked_index
                        clicked = page[clicked_index]
                        owner = setting
                        if mouse_event == "double" and clicked["type"] != "slider":
                            continue
                        if clicked["type"] == "action":
                            if settings_editor.active:
                                settings_editor.commit()
                            d.settings_selection = "setting"
                            d.settings_cursor = clicked_index + 1
                            game.goto = run_settings_action(clicked) or settings_screen
                            return
                        same_active_setting = (
                            settings_editor.active
                            and clicked_index == d.settings_cursor - 1
                            and settings_editor.item is clicked
                        )
                        value_row = SETTINGS_ROW + local_clicked_index * BOX_HEIGHT
                        over_value_row = k["y"] == value_row

                        if mouse_event == "down" and clicked.get("disabled"):
                            d.settings_selection = "setting"
                            d.settings_cursor = clicked_index + 1
                            show_unavailable(clicked)
                            game.goto = settings_screen
                            return

                        if clicked["type"] == "choice" and not owner.setting_is_locked(clicked["attr"]):
                            if settings_editor.active:
                                settings_editor.commit()
                            d.settings_selection = "setting"
                            d.settings_cursor = clicked_index + 1
                            settings_editor.begin(clicked, owner)
                            sound("map_right")
                            game.goto = settings_screen
                            return

                        if (
                            clicked.get("display") in SLIDER_DISPLAYS
                            and over_value_row
                            and not clicked.get("disabled")
                            and not owner.setting_is_locked(clicked["attr"])
                        ):
                            clicked_value = volume_value_at_mouse(
                                k["x"],
                                clicked,
                                SETTINGS_COL,
                                BOX_WIDTH,
                                label_width=slider_label_width,
                            )
                            if clicked_value is not None:
                                was_same_active_setting = same_active_setting
                                if settings_editor.active and not same_active_setting:
                                    settings_editor.commit()
                                    if d.settings_category == SOUND_CATEGORY:
                                        sound("REFRESH_AUDIO")

                                d.settings_selection = "setting"
                                d.settings_cursor = clicked_index + 1
                                if not same_active_setting:
                                    settings_editor.begin(clicked, owner)
                                previous_value = settings_editor.value
                                settings_editor.set_value(clicked_value)
                                settings_editor.message = ""
                                d.settings_slider_dragging = True
                                d.settings_click_sound = True
                                sound("map_switch3" if clicked_value < previous_value else "map_switch2")
                                if was_same_active_setting and not visually_editing:
                                    draw_slider_setting_value(
                                        clicked,
                                        clicked_value,
                                        value_row,
                                        selected=True,
                                    )
                                    continue
                                game.goto = settings_screen
                                return

                        if mouse_event == "double":
                            continue
                        if (
                            mouse_event == "down"
                            and clicked["type"] == "bool"
                            and over_value_row
                            and boolean_control_contains(k["x"], SETTINGS_COL, BOX_WIDTH, slider_label_width)
                            and not clicked.get("disabled")
                            and not owner.setting_is_locked(clicked["attr"])
                        ):
                            settings_editor.message = ""
                            if settings_editor.active:
                                if same_active_setting:
                                    settings_editor.clear()
                                else:
                                    settings_editor.commit()
                            d.settings_selection = "setting"
                            d.settings_cursor = clicked_index + 1
                            new_value = not getattr(owner, clicked["attr"])
                            setattr(
                                owner,
                                clicked["attr"],
                                new_value,
                            )
                            owner.save()
                            if d.settings_category == SOUND_CATEGORY:
                                sound("REFRESH_AUDIO")
                            play_boolean_toggle_sound(new_value)
                            d.settings_click_sound = True
                            game.goto = settings_screen
                            return

                        if (
                            settings_editor.active and same_active_setting
                        ):
                            continue

                        if settings_editor.active:
                            settings_editor.commit()
                            if d.settings_category == SOUND_CATEGORY:
                                sound("REFRESH_AUDIO")

                        d.settings_selection = "setting"
                        d.settings_cursor = clicked_index + 1
                        if clicked["type"] in ("slider", "bool") and not owner.setting_is_locked(clicked["attr"]):
                            settings_editor.clear()
                            game.goto = settings_screen
                            return
                        result = settings_editor.begin(clicked, owner)
                        sound(
                            "map_locked"
                            if result in ("disabled", "locked")
                            else "map_right"
                        )
                        game.goto = settings_screen
                        return

                    if mouse_event == "down":
                        clicked_category = category_index_at(k["x"], k["y"], count=len(visible_categories), height=category_height, offset=d.settings_category_scroll)
                        if clicked_category is not None:
                            if settings_editor.active:
                                settings_editor.commit()
                                if d.settings_category == SOUND_CATEGORY:
                                    sound("REFRESH_AUDIO")

                            previous_category = d.settings_category
                            d.settings_category = clicked_category + 1
                            d.settings_category_manual_scroll = False
                            d.settings_selection = "category"
                            d.settings_cursor = 1
                            d.settings_scroll = 0
                            d.settings_manual_scroll = False
                            settings_editor.clear()
                            sounds_list = CATEGORY_SOUNDS
                            direction_sound = (
                                "map_switch3"
                                if d.settings_category < previous_category
                                else "map_switch2"
                            )
                            sound(direction_sound)
                            sound(sounds_list[d.settings_category - 1])
                            game.goto = settings_screen
                            return
                continue
            else:
                # keyboard navigation follows focus; pointer scrolling only
                # moves the viewport and leaves the focused control alone.
                d.settings_manual_scroll = False
                if k.lower() != bind.confirm.lower() and not (settings_editor.active and settings_editor.item["type"] == "keybind"):
                    k = menu_navigation_key(k)
                d.settings_scrollbar_dragging = False
                d.settings_category_scrollbar_dragging = False
                if d.settings_category == CONTROLS_CATEGORY and k.lower() == "ctrl/r":
                    # add this back when the reset confirmation screen is ready
                    # if not confirm_keybind_reset():
                    # continue
                    bind.reset()
                    settings_editor.clear()
                    d.settings_slider_dragging = False
                    settings_editor.message = "All keybinds reset to defaults."
                    sound("map_switch3")
                    game.goto = settings_screen
                    return

                if settings_editor.active:
                    if k.lower() in ("up", "down"):
                        d.settings_slider_dragging = False
                        settings_editor.commit()
                        sound("map_switch3")
                        if d.settings_category == SOUND_CATEGORY:
                            sound("REFRESH_AUDIO")

                        if is_keybind_grid:
                            neighbor = neighboring_tile(tiles, d.settings_cursor - 1, k.lower())
                            if neighbor is not None:
                                d.settings_cursor = neighbor + 1
                        elif k.lower() == "up":
                            d.settings_cursor = max(1, d.settings_cursor - 1)
                        else:
                            d.settings_cursor = min(
                                scroll_item_count,
                                d.settings_cursor + 1,
                            )
                        d.settings_selection = "setting"
                        game.goto = settings_screen
                        return

                    edit_key = k
                    if settings_editor.item["type"] != "keybind":
                        if k.lower() == bind.confirm.lower():
                            edit_key = "enter"
                        elif k.lower() == bind.deny.lower():
                            edit_key = "esc"
                    result = settings_editor.handle_key(edit_key)
                    if result == "saved":
                        d.settings_slider_dragging = False
                        if d.settings_category == SOUND_CATEGORY:
                            sound("REFRESH_AUDIO")
                        if settings_editor.item["type"] == "bool":
                            play_boolean_toggle_sound(settings_editor.value)
                        else:
                            sound("map_switch3")
                    elif result == "cancelled":
                        d.settings_slider_dragging = False
                        sound("map_left")
                    elif result == "error":
                        d.settings_edit_flash = True
                        sound("error2")
                    elif result == "changed":
                        sound("map_switch3" if edit_key.lower() in ("left", "a") else "map_switch2")
                        if settings_editor.item.get("display") in SLIDER_DISPLAYS:
                            if not focused_visible:
                                game.goto = settings_screen
                                return
                            focused_row = (
                                SETTINGS_ROW
                                + (d.settings_cursor - 1 - d.settings_scroll)
                                * BOX_HEIGHT
                            )
                            draw_slider_setting_value(
                                settings_editor.item,
                                settings_editor.value,
                                focused_row,
                                selected=True,
                            )
                            if "warn_above" in settings_editor.item:
                                draw_value_description(settings_editor.item, settings_editor.value, setting_description(settings_editor.item))
                            continue
                    elif result == "ignored":
                        continue
                    game.goto = settings_screen
                    return
                if is_keybind_grid and d.settings_selection == "setting" and k.lower() in ("left", "right", "up", "down"):
                    neighbor = neighboring_tile(tiles, d.settings_cursor - 1, k.lower())
                    if neighbor is not None:
                        settings_editor.message = ""
                        d.settings_cursor = neighbor + 1
                        sound("map_switch3" if k.lower() in ("left", "up") else "map_switch2")
                        game.goto = settings_screen
                        return
                    if k.lower() != "left":
                        sound("map_switch2_end" if k.lower() in ("right", "down") else "map_switch1_end")
                        continue
                if k.lower() == "down":
                    settings_editor.message = ""
                    if d.settings_selection == "category":
                        d.settings_category_manual_scroll = False
                        d.settings_category += 1
                        d.settings_scroll = 0
                        if d.settings_category > len(CATEGORY_NAMES):
                            d.settings_category = len(CATEGORY_NAMES)
                            sound("map_switch2_end")
                        else:
                            sounds_list = CATEGORY_SOUNDS
                            sound("map_switch2")
                            sound(sounds_list[d.settings_category - 1])
                    elif d.settings_selection == "setting":
                        d.settings_cursor += 1
                        if d.settings_cursor > scroll_item_count:
                            d.settings_cursor = scroll_item_count
                            if (
                                has_test_audio
                                and d.settings_scroll < max_scroll
                            ):
                                d.settings_scroll = max_scroll
                                sound("map_switch2")
                            else:
                                sound("map_switch2_end")
                        else:
                            sound("map_switch2")
                    game.goto = settings_screen
                    return
                if k.lower() == "up":
                    settings_editor.message = ""
                    if d.settings_selection == "category":
                        d.settings_category_manual_scroll = False
                        d.settings_category -= 1
                        d.settings_scroll = 0
                        if d.settings_category < 1:
                            d.settings_category = 1
                            sound("map_switch1_end")
                        else:
                            sounds_list = CATEGORY_SOUNDS
                            sound("map_switch3")
                            sound(sounds_list[d.settings_category - 1])
                    elif d.settings_selection == "setting":
                        d.settings_cursor -= 1
                        if d.settings_cursor < 1:
                            d.settings_cursor = 1
                            sound("map_switch1_end")
                        else:
                            sound("map_switch3")
                    game.goto = settings_screen
                    return    
                if d.settings_selection == "category" and k.lower() in (
                    "enter", bind.confirm.lower(), "right"
                ):
                    if not scroll_item_count:
                        sound("map_locked")
                        continue
                    settings_editor.message = ""
                    d.settings_selection = "setting"
                    d.settings_cursor = d.settings_scroll + 1
                    sound("map_right")
                    game.goto = settings_screen
                    return
                if d.settings_selection == "setting" and k.lower() in (
                    "enter", bind.confirm.lower()
                ):
                    if (
                        has_test_audio
                        and d.settings_cursor == len(page) + 1
                    ):
                        d.settings_audio_test_until = time.monotonic() + 0.45
                        sound("sound_test")
                        game.goto = settings_screen
                        return
                    current = page[d.settings_cursor - 1]
                    owner = setting
                    if current["type"] == "action":
                        game.goto = run_settings_action(current) or settings_screen
                        return
                    if current.get("disabled"):
                        show_unavailable(current)
                        game.goto = settings_screen
                        return
                    result = settings_editor.begin(current, owner)
                    if result == "focused" and current["type"] == "bool":
                        result = settings_editor.handle_key("enter")
                        if result == "saved" and d.settings_category == SOUND_CATEGORY:
                            sound("REFRESH_AUDIO")
                        play_boolean_toggle_sound(settings_editor.value)
                    else:
                        sound(
                            "map_locked"
                            if result in ("disabled", "locked")
                            else "map_right"
                        )
                    game.goto = settings_screen
                    return
                if d.settings_selection == "setting" and k.lower() in (
                    "esc", "left", "a", bind.back.lower(), bind.deny.lower()
                ): # go left
                    settings_editor.message = ""
                    d.settings_selection = "category"
                    d.settings_cursor = 1
                    sound("map_left")
                    game.goto = settings_screen
                    return
                if d.settings_selection == "category" and k.lower() in (
                    bind.back.lower(), bind.deny.lower(), "esc"
                ):
                    game.goto = way_back()[0]
                    return


def settings_old():
    """Keep the legacy entry point routed to the current Settings interface."""
    return settings()
