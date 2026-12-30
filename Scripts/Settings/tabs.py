"""Shared terminal Settings tab bar and category page partitions."""
from Scripts.Screens.terminal_frame import fit_text
from Scripts.Settings.schema import BATTLE_CATEGORY, CATEGORY_NAMES, CONTROLS_CATEGORY, SETTINGS_PAGES, SOUND_CATEGORY

TAB_ROW = 8
TAB_WIDTH = 24
APPEARANCE_CATEGORY = CATEGORY_NAMES.index("Look & feel") + 1
ACCESSIBILITY_CATEGORY = CATEGORY_NAMES.index("Accessibility") + 1
CATEGORY_TABS = {
    SOUND_CATEGORY: ("♫ Volume", "◇ Advanced"),
    CONTROLS_CATEGORY: ("⌘ Keybinds", "◇ Advanced"),
    BATTLE_CATEGORY: ("◆ General", "▣ Interface"),
    APPEARANCE_CATEGORY: ("◐ General", "✦ Animations", "◇ Interaction"),
    ACCESSIBILITY_CATEGORY: ("◎ Visual", "⌘ Input"),
}
CATEGORY_ACCENTS = {
    "Battles": (255, 146, 151),
    "Controls": (87, 152, 214),
    "Look & feel": (255, 202, 102),
    "Sound": (186, 243, 219),
    "Accessibility": (139, 202, 248),
    "Inventory": (255, 219, 187),
    "Save & data": (122, 195, 230),
    "Developer": (217, 173, 240),
    "Experimental": (236, 171, 207),
}
SECOND_TAB_SETTINGS = {
    BATTLE_CATEGORY: {"player_health_display", "battle_health_display", "battle_details",
                      "battle_log", "battle_short_action_log", "victory_celebration"},
    APPEARANCE_CATEGORY: {"rainbow_text", "text_shine", "animation_speed", "max_fps", "menu_transitions"},
    ACCESSIBILITY_CATEGORY: {"confirmation_method", "auto_advance_dialogue"},
}


def tab_at(x, y, count, *, row=TAB_ROW, left=None, width=TAB_WIDTH):
    widths = (width,) * count if isinstance(width, int) else width
    left = _tab_start(widths) if left is None else left
    if not row - 1 <= y <= row + 1:
        return None
    for index, tab_width in enumerate(widths):
        if left - 1 <= x < left - 1 + tab_width:
            return index
        left += tab_width + 1
    return None


def _tab_start(widths):
    return 23 + (100 - (sum(widths) + len(widths) - 1)) // 2


def settings_category_accent(category):
    return CATEGORY_ACCENTS[CATEGORY_NAMES[category - 1]]


def draw_tab_bar(labels, selected, colors, *, row=TAB_ROW, left=None, width=TAB_WIDTH, hovered=None,
                 inactive_edge=None):
    from Scripts.functions import bold, reset, rgb, xf

    widths = (width,) * len(labels) if isinstance(width, int) else width
    col = _tab_start(widths) if left is None else left
    for index, (name, tab_width) in enumerate(zip(labels, widths)):
        ink = rgb(*colors[index]) if index == selected else xf
        style = bold if index == selected else ""
        edge = inactive_edge if index != selected and inactive_edge is not None else ink
        if index == hovered and (index != selected or inactive_edge is None):
            edge = rgb(193, 212, 237)
        inside = tab_width - 2
        rule = "─" * inside
        for offset, line in enumerate((f"╭{rule}╮",
                                       f"│{ink}{style}{name:^{inside}}{reset}{edge}│",
                                       f"╰{rule}╯")):
            print(f"\033[{row + offset};{col}H{edge}{fit_text(line, tab_width)}{reset}", end="")
        col += tab_width + 1


def setting_tab(category, item):
    if category == APPEARANCE_CATEGORY and item["attr"] == "slider_haptics":
        return 2
    if category == SOUND_CATEGORY:
        return int(item.get("display") != "volume")
    if category == CONTROLS_CATEGORY:
        return int(item["type"] != "keybind")
    return int(item["attr"] in SECOND_TAB_SETTINGS.get(category, ()))


def tab_page(category, tab):
    return [item for item in SETTINGS_PAGES[category - 1] if setting_tab(category, item) == tab]
