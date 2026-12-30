from Scripts.functions import (
    PROJECT_ROOT, RGB, WEAPON_MAX_LEVEL, WEAPON_REFINEMENT_MAX,
    compact_number, record_lifetime, save_operation, weapon_crit_damage, xa, xb, xd, xe, xf,
)
from pathlib import Path
from types import SimpleNamespace
from Scripts.save_backups import backup_before_write
from Scripts.save_backups import backup_transaction
from copy import copy
from Scripts import awakening, potions
from Scripts.console_input import key
from Scripts.player_colors import color_stops, portrait_colors
import os
import random
import math
import re
import shutil
from Scripts.sort import ITEM_FILE_PATTERN, sort_inventory, sort_item_category
import time
from Scripts.Screens import gear_scene, store_scene
from Scripts.Screens.canvas import busy_frame
from Scripts.Screens.armoury import armoury
from Scripts.Screens.living import aside, living, notes
from Scripts.Screens.rooms import explore
from Scripts.Screens.forge_scene import WORDS
from Scripts.Screens.terminal_frame import render_ansi_title, terminal_frame
from Scripts.Settings.key_labels import settings_key_label


CATEGORY_TITLES = {
    "Weapons": "Weapons",
    "Bodywear": " Armor ",
    "Helmets": "Helmets",
    "Fragments": "Fragments",
    "Consumables": "Consumables",
}
ITEM_LABELS = {
    "Weapons": "weapon",
    "Bodywear": "armour",
    "Helmets": "helmet",
    "Fragments": "fragment",
}
ITEM_ICONS = {
    None: "❌", "": "❌", "None": "❌",
    "bracelet": "📿", "necklace": "🔗", "ring": "💍", "potion": "🧪",
    "bow": "🏹", "sword": "⚔️", "knife": "🔪", "dagger": "🗡️",
    "helmet": "⛑️", "bodywear": "👗", "book": "📖", "wand": "🪄",
    "axe": "🪓", "hammer": "⚒️", "pistol": "🔫", "flower": "🌹",
    "shoe": "👞", "ladder": "🪜", "coat": "🧥", "mat": "🧺", "pot": "🍲", "cone": "🚧",
    # Trophies have their own pixel art, and share the usual icons in lists.
    **dict.fromkeys(("stick", "mallet", "toothpick", "pointer", "drumstick", "opinion"), "⚔️"),
    **dict.fromkeys(("crown", "nightcap", "lantern", "muffs", "visor"), "⛑️"),
    **dict.fromkeys(("tent", "mitts", "robe", "cloak", "scales"), "👗"),
}
ITEM_ICONS.update({f"{key} potion": ITEM_ICONS["potion"] for key in potions.SPECIAL})


INVENTORY_RARITY_STYLES = {
    "08": (xf, (255, 255, 255)),
    "02": (xa, (70, 198, 107)),
    "03": (xb, (122, 195, 230)),
    "0d": (xd, (214, 138, 230)),
    "0e": (xe, (240, 232, 158)),
    # Ultra-divine: only an awakened Divine weapon gets here.
    "0f": ("\x1b[38;2;255;143;116m", (255, 143, 116)),
}


GEAR_TITLE_ART = {
    "Weapons": (
        "\033[0;31m█\033[0;37m   \033[0;31m█\033[0;37m                                    \033[0m",
        "\033[0;31m█\033[0;37m   \033[0;31m█\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m  \033[0;31m▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;37m \033[0m",
        "\033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90;41m▄▄▄▄\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m \033[0;31m▄\033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;37m \033[0;90m▀\033[0;90;41m▄▄▄\033[0;37m▄\033[0m",
        "\033[0;90m▀\033[0;90;47m▄\033[0;90m▀\033[0;90;47m▄\033[0;90m▀\033[0;37m \033[0;90m▀\033[0;90;47m▄▄▄▄\033[0;37m \033[0;90m▀\033[0;90;47m▄▄\033[0;90m▀\033[0;90;47m▄\033[0;37m █\033[0;90;47m▄▄▄\033[0;90m▀\033[0;37m \033[0;90m▀\033[0;90;47m▄▄▄\033[0;90m▀\033[0;37m \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90;47m▄▄▄▄\033[0;90m▀\033[0m",
        "\033[0;37m                  \033[0;90;47m▄\033[0;37m                      \033[0m",
    ),
    "Bodywear": (
        "\033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m                            \033[0m",
        "\033[0;31m█▄▄▄█\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄\033[0m",
        "\033[0;37;41m▒\033[0;90m▀▀▀\033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;90m▀\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;37m   \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;90m▀\033[0m",
        "\033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90;47m▄\033[0;37m     \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90m▀\033[0;90;47m▄▄▄\033[0;90m▀\033[0;37m \033[0;90;47m▄\033[0;37m    \033[0m",
    ),
    "Helmets": (
        "\033[0;31m█\033[0;37m   \033[0;31m█\033[0;37m       \033[0;31m█\033[0;37m                  \033[0;31m█\033[0;37m       \033[0m",
        "\033[0;31m█▄▄▄█\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m \033[0;31m█\033[0;37m \033[0;31m█▄\033[0;90;41m▄▄\033[0;31m▄▄\033[0;90;41m▄▄\033[0;31m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;31m▄\033[0;37m \033[0;90;41m▄\033[0;31m█\033[0;90;41m▄\033[0;37m \033[0;31m▄\033[0;90;41m▄▄▄\033[0;37m \033[0m",
        "\033[0;37;41m▒\033[0;90m▀▀▀\033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90;41m▄▄▄▄\033[0;37m \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;90m▀\033[0;37m  \033[0;37;41m▒\033[0;37m \033[0;37;41m▒\033[0;90;41m▄▄▄▄\033[0;37m  \033[0;37;41m▒\033[0;37m  \033[0;90m▀\033[0;90;41m▄▄▄\033[0;37m▄\033[0m",
        "\033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90m▀\033[0;90;47m▄▄▄▄\033[0;37m \033[0;90;47m▄\033[0;37m \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m   \033[0;90;47m▄\033[0;37m \033[0;90m▀\033[0;90;47m▄▄▄▄\033[0;37m  \033[0;90m▀\033[0;90;47m▄\033[0;37m \033[0;90;47m▄▄▄▄\033[0;90m▀\033[0m",
    ),
}


# The letters of the titles above, for words that were not drawn by hand.
_TITLE_INKS = {"R": "0;31m█", "u": "0;31m▄", "D": "0;90;41m▄", "M": "0;37;41m▒", "k": "0;90m▀", "g": "0;90;47m▄", "w": "0;37m▄", ".": "0;37m "}
_TITLE_LETTERS = {
    "P": ("uDDDu", "RuuuR", "Mkkk.", "g....", "....."),
    "F": ("uDDDD", "Ruuu.", "Mkkk.", "g....", "....."),
    "o": (".....", "uDDDu", "M...M", "kgggk", "....."),
    "t": (".R.", "DRD", ".M.", ".kg", "..."),
    "i": ("u", "R", "M", "g", "."),
    "n": (".....", "RuDDu", "Mk..M", "g...g", "....."),
    "s": (".....", "uDDD.", "kDDDw", "ggggk", "....."),
    "r": (".....", "RuDDu", "Mk..k", "g....", "....."),
    "a": (".....", "uDDDu", "Mk.uM", "kggkg", "....."),
    "g": (".....", "uDDuR", "M..kM", "kggkg", "ggggk"),
    "m": (".........", "RuDDuuDDu", "Mk..Mk..M", "g...g...g", "........."),
    "e": (".....", "uDDDu", "MDDDD", "kgggg", "....."),
}


def _title_art(word):
    return tuple("".join(f"\033[{_TITLE_INKS[mark]}" for mark in ".".join(_TITLE_LETTERS[letter][row] for letter in word)) + "\033[0m" for row in range(5))


GEAR_TITLE_ART.update({"Consumables": _title_art("Potions"), "Fragments": _title_art("Fragments")})


def draw_gear_title(category):
    art = GEAR_TITLE_ART.get(category)
    if art is None:
        return False
    columns = shutil.get_terminal_size(fallback=(126, 36)).columns
    if category in ('Bodywear', 'Helmets'):
        accent = (82, 133, 183)
    else:
        accent = (240, 232, 158)
    title = render_ansi_title(art, 10, columns, accent)
    # leave space for the item panels.
    print(title + '\x1b[15;1H', end='', flush=True)
    return True


def inventory_item_count(category):
    count = 0
    for path in (PROJECT_ROOT / "Items" / category).glob("item*.txt"):
        if path.is_file() and ITEM_FILE_PATTERN.fullmatch(path.name):
            count += 1
    return count


@save_operation
def inventory():
    from Scripts.Screens.house import house
    from Scripts.Screens.smithy import smithy
    from Scripts.Screens.trophies import achievements_screen
    from Scripts.functions import bind, format_number, game, player, setting, sound

    player.color = getattr(player, "color", xa)
    if setting.sort_items_automatically:
        sorting = setting.inventory_sorting
    else:
        sorting = 'Off'
    id_maps = sort_inventory(
        PROJECT_ROOT / "Items", sorting, setting.inventory_sort_order,
        before_change=lambda path: backup_before_write(PROJECT_ROOT, path, "", setting.backup_count),
    )
    selections = dict(setting.inventory_last_selections)
    for category, id_map in id_maps.items():
        if category in selections:
            selections[category] = id_map.get(selections[category], selections[category])
    if selections != setting.inventory_last_selections:
        setting.inventory_last_selections = selections
    player.load()
    counts = {category: inventory_item_count(category) for category in ("Weapons", "Bodywear", "Helmets", "Fragments")}
    counts["Consumables"] = potions.total(player)
    owned = sum(counts.values())
    counts["Achievements"] = len(player.achievements)
    back = settings_key_label(bind.back)
    look = dict(stops=color_stops(player), home="Smithy" if getattr(game, "items_from", "") == "smithy" else "House", counts=counts, tints=storeroom_tints(), back="Esc" if bind.back == "esc" else f"{back}/Esc", facts=(
        ("✧", "Total items", format_number(owned), (186, 243, 219)), ("◈", "Gold", format_number(getattr(player, "money", 0)), (255, 207, 112)),
        ("✦", "Magic dust", format_number(getattr(player, "dust", 0)), (192, 226, 248))))

    def draw(state, clock):
        name = state["chosen"]
        amount = counts.get(name, 0)
        story, thing = STORE_STORIES[name]
        look.update(chosen=name, hero=state["walk"].place, left=state["walk"].left, walking=state["walk"].walking, story=story,
                    detail="" if not thing else f"{format_number(amount)} {thing}{'' if amount == 1 else 's'}" if amount else f"No {thing}s yet")
        return store_scene.store_canvas(look, clock)

    first = getattr(game, "sel", None)
    name = explore(key, draw, store_scene.SPOTS, store_scene.store_target, start=first if first in counts else "Weapons")
    if name == "back":
        sound("scene_climb", channel="sfx")
        game.goto = smithy if getattr(game, "items_from", "") == "smithy" else house
        return
    if name == "Achievements":
        sound("scene_shelf", channel="sfx")
        game.sel = name
        game.goto = achievements_screen
        return
    sound({"Weapons": "scene_steel", "Bodywear": "scene_leather", "Helmets": "scene_helmet", "Fragments": "scene_crystal", "Consumables": "scene_glass"}[name], channel="sfx")
    game.sel = name
    game.goto = inventory_consumables if name == "Consumables" else inventory_prep


STORE_STORIES = {
    "back": ("Up the stairs, back to the fire.", ""),
    "Weapons": ("Choose the right weapon for your next battle.", "weapon"),
    "Bodywear": ("Check and equip your bodywear.", "piece"),
    "Helmets": ("Find something to protect your head.", "helmet"),
    "Fragments": ("Equip fragments and build set bonuses.", "fragment"),
    "Consumables": ("Bottled help for the hard fights.", "potion"),
    "Achievements": ("Everything you have done, and what is left to do.", "achievement"),
}


def storeroom_tints():
    """The rarity color of what the player wears, one per category."""
    from Scripts import functions as api

    worn = {category: getattr(api, name, None) for category, name in (("Weapons", "item"), ("Bodywear", "armor"), ("Helmets", "head"))}
    fragments = getattr(api, "FRAGMENT_EQUIPPED_OBJECTS", {}).values()
    worn["Fragments"] = next((piece for piece in fragments if getattr(piece, "name", None)), None)
    usual = {"Weapons": "08", "Bodywear": "08", "Helmets": "08", "Fragments": "03"}
    return {category: INVENTORY_RARITY_STYLES.get(getattr(piece, "rarity", None) or usual[category], INVENTORY_RARITY_STYLES["08"])[1] for category, piece in worn.items()}


def inventory_consumables():
    from Scripts.functions import game, player

    player.load()
    game.sel = "Consumables"
    weapons_menu()


def empty_stand():
    """An empty stand in the armoury, with the way back."""
    from Scripts.functions import bind, bold, d, game, reset, rgb, x7, xf, xlorange

    kind = {"Bodywear": "armour", "Consumables": "potions"}.get(game.sel, game.sel.lower())
    with terminal_frame():
        print(f"\033[7;3H{x7}╭{'─' * 67}╮", end="")
        for row in range(8, 35):
            print(f"\033[{row};3H{x7}│\033[{row};71H│", end="")
        print(f"\033[24;3H├{'─' * 67}┤\033[35;3H╰{'─' * 67}╯{reset}", end="")
        print(f"\033[14;43H{xf}{bold}Nothing here yet{reset}\033[15;43H{rgb(193, 195, 201)}This stand is waiting.{reset}", end="")
        print(f"\033[26;6H{xf}You have no {kind} yet. Battle rewards bring them.{reset}", end="")
        if getattr(d, "inventory_result", ""):
            print(f"\033[28;6H{xlorange}{d.inventory_result}{reset}", end="")
        print(f"\033[33;6H{xlorange}{bold}{bind.back.upper()}/Esc{reset} {xf}Back to your items{reset}", end="")


def noitems():
    from Scripts.functions import game

    with living(armoury, category=game.sel):
        _noitems()


def _noitems():
    from Scripts.functions import (
        bind, bold, cls, cursor, d, game, player, reset, setting, unbold, x6, x7, x8, xe, xf, xlorange,
        xlyellow,
    )


    cls()
    cursor(False)
    if notes() is not None:
        empty_stand()
        d.inventory_result = ""
        return _leave_empty()
    print()

    category_title = CATEGORY_TITLES.get(game.sel, str(game.sel))


    if game.sel in ("Bodywear", "Helmets"):
        print("                                                      \033[38;5;4m██████████████        ")
        print("                                                      \033[38;5;4m██\033[38;5;6m██████████\033[38;5;4m██")
        print("                                                      \033[38;5;4m██\033[38;5;6m██████████\033[38;5;4m██")
        print("                                                      \033[38;5;4m ██\033[38;5;6m████████\033[38;5;4m██ ")
        print("                                                       \033[38;5;4m ██\033[38;5;6m██████\033[38;5;4m██  ")
        print("                                                         \033[38;5;4m ██\033[38;5;6m██\033[38;5;4m██    ")
        print("                                                            \033[38;5;4m██              ")
    elif game.sel == "Weapons":
        atksymbol1=f"{x6}██████{xlyellow}"
        atksymbol2=f"{x6}██{xlyellow}██{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol3=f"{x6}██{xlyellow}██████{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol4=f"{x6}██{xlyellow}{xe}██████████{xlyellow}{x6}██{xlyellow}"
        atksymbol5=f"{x6}██{xlyellow}██████{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol6=f"{x6}██{xlyellow}██{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol7=f"{x6}██████{xlyellow}"
        print(f"                                                          \033[38;2;2;74;48m{atksymbol1}")
        print(f"                                                        \033[38;2;2;74;48m{atksymbol2}")
        print(f"                                                      \033[38;2;2;74;48m{atksymbol3}")
        print(f"                                                      \033[38;2;2;74;48m{atksymbol4}")
        print(f"                                                      \033[38;2;2;74;48m{atksymbol5}")
        print(f"                                                        \033[38;2;2;74;48m{atksymbol6}")
        print(f"                                                          \033[38;2;2;74;48m{atksymbol7}")
    else:
        for _ in range(7):
            print()

    if not draw_gear_title(game.sel):
        print(f"\033#3{reset}                  {xlorange}╭───────────────────────{xlorange}╮")
        print(f"\033#4                  {xlorange}╭───────────────────────{xlorange}╮")
        print(f"\033#3                  {xlorange}│        {bold}{xlyellow}{category_title}        {xlorange}│")
        print(f"\033#4                  {xlorange}│        {bold}{xlyellow}{category_title}        {xlorange}│")
        print(f"\033#3                  {xlorange}╰───────────────────────{xlorange}╯")
        print(f"\033#4                  {xlorange}╰───────────────────────{xlorange}╯")

    print(f"{x8}",end="")
    portrait_ink = portrait_colors(player, 14)
    print(f"               {x8} ╭───────────────────────────────────────────┬─────────────────────────────────────────────────╮")
    print(f"               {x8} │                                           │                                                 │")
    print(f"{portrait_ink[0]}      ██████   {x8} ├───────────────────────────────────────────┼─────────────────────────────────────────────────┤")
    print(f"{portrait_ink[1]}    ██      ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[2]}    ██ •  • ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[3]}    ██      ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[4]}      ██████   {x8} │                                           │                                                 │")
    print(f"{portrait_ink[5]}        ██  ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[6]}  ██    ██   ██{x8} │                                           │                                                 │")
    print(f"{portrait_ink[7]}    ██  ██  ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[8]}      ██████   {x8} │                                           │                                                 │")
    print(f"{portrait_ink[9]}        ██     {x8} │                                           │                                                 │")
    print(f"{portrait_ink[10]}        ██     {x8} │                                           │                                                 │")
    print(f"{portrait_ink[11]}        ██     {x8} │                                           │                                                 │")
    print(f"{portrait_ink[12]}      ██  ██   {x8} │                                           │                                                 │")
    print(f"{portrait_ink[13]}    ██      ██ {x8} ├───────────────────────────────────────────┼─────────────────────────────────────────────────┤")
    print(f"               {x8} │                                           │                                                 │")
    print(f"               {x8} ╰───────────────────────────────────────────┴─────────────────────────────────────────────────╯\033[0m")

    print(f"{reset}\033[16;19H🔱 {bold}{xlorange}{category_title} {xlyellow}{unbold}→ {xlorange}{bold}Empty {x7}(items: {xf}{bold}0{x7}{unbold}){reset}")
    print(f"\033[23;26H{x8}{x7}— {xlyellow}No items in this category. {x7}—{reset}")
    print(f"\033[31;19H{xlorange}Go back → {xlyellow}{bold}{bind.back.upper()} {reset}{xlorange}or {xlyellow}{bold}ESC{reset}")

    if getattr(d, "inventory_result", ""):
        print(f"\033[25;26H{xlyellow}{d.inventory_result}{reset}")
        d.inventory_result = ""

    _leave_empty()


def _leave_empty():
    from Scripts.functions import bind, game, setting, sound

    while True:
        k = key(mouse=getattr(setting, "mouse_controls", False))
        if isinstance(k, dict):
            spot = k.get("y") == 32 and 2 <= k.get("x", -1) < 71 if notes() is not None else k.get("y") == 30 and 17 <= k.get("x", -1) < 61
            if k.get("event") == "down" and k.get("button") == "left" and spot:
                k = bind.back
            else:
                continue
        if not isinstance(k, str):
            continue
        if k.lower() == bind.back or k.lower() == "esc":
            sound("map_left")
            game.goto = inventory
            return


def inv_type_icon(item_obj):
    type_raw = getattr(item_obj, "type_raw", None)
    return ITEM_ICONS.get(type_raw, type_raw)


def draw_confirmation_progress(filled, action):
    from Scripts.functions import d, reset, rgback, xb0, xba, xbc


    filled = max(0, min(43, int(filled)))
    d.hold_item = filled
    if action == "upgrade":
        filled_colour = xba
        empty_colour = rgback(17, 45, 69)
    else:
        filled_colour = xbc
        empty_colour = rgback(48, 18, 18)
    xpbar = (
        f"{filled_colour}{' ' * filled}"
        f"{empty_colour}{' ' * (43 - filled)}"
    )
    print(f"\033[20;63H{xb0}  {xpbar}{xb0}  {reset}")
    print(f"\033[21;63H{xb0}  {xpbar}{xb0}  {reset}", end="", flush=True)


def hold_for_confirmation(action, duration=None, initial_confirm=False, *,
                          read_input=None, draw_progress=None, mouse_hit=None):
    from Scripts.functions import bind, d, setting

    if getattr(d, "inventory_action_mode", None) != action:
        return False
    if duration is None:
        duration = setting.confirmation_hold_duration
    duration = max(0.05, duration)

    if draw_progress is None:
        draw_progress = draw_confirmation_progress
    if mouse_hit is None:
        def mouse_hit(x, y):
            if 62 <= x < 111:
                if y in (19, 20, 23):
                    return "confirm"
                if y == 24:
                    return "cancel"
            return None

    method = getattr(setting, "confirmation_method", "Hold")
    if action == "batch":
        method = "Hold"
    hold = method == "Hold"
    if method == "Single-tap" and initial_confirm:
        draw_progress(43, action)
        return True
    double_tap = method == "Double-tap"
    if initial_confirm:
        taps = 1
    else:
        taps = 0
    if initial_confirm:
        started = time.monotonic()
    else:
        started = None
    last_confirm = started
    repeating = False
    mouse_held = False
    last_filled = -1
    if double_tap and taps:
        last_filled = round(43 / 2)
        draw_progress(last_filled, action)

    while True:
        if read_input is not None:
            k = read_input(timeout=0.05, mouse=getattr(setting, 'mouse_controls', False), hover=True)
        else:
            k = key(timeout=0.05, mouse=getattr(setting, 'mouse_controls', False), hover=True)
        now = time.monotonic()
        if action == "delete" and k == "backspace" and getattr(d, "weapon_dialog_items", None):
            return "batch"
        if action == "batch" and isinstance(k, dict):
            if k.get("event") == "down":
                return False
            k = "TIMEOUT"
        if isinstance(k, dict):
            event = k.get("event")
            x = k.get("x", -1)
            y = k.get("y", -1)
            target = mouse_hit(x, y)
            over_confirm = target == "confirm"
            if event == "down" and k.get("button") == "left" and target == "cancel":
                k = "esc"
            elif event in ("down", "double") and k.get("button") == "left" and over_confirm:
                mouse_held = hold
                k = "enter"
            elif event in ("move", "drag") and mouse_held and over_confirm:
                k = "enter"
            elif event == "move" and not mouse_held:
                continue
            elif event == "up" and double_tap:
                continue
            else:
                mouse_held = False
                k = "released"
        elif k == "TIMEOUT" and mouse_held:
            k = "enter"

        if isinstance(k, str):
            lowered = k.lower()
        else:
            lowered = ''
        if lowered in ("esc", bind.back.lower()):
            draw_progress(0, action)
            return False

        if method == "Single-tap":
            if lowered in ("enter", bind.confirm.lower()):
                draw_progress(43, action)
                return True
            continue

        if double_tap:
            if lowered in ("enter", bind.confirm.lower()):
                taps += 1
                if taps >= 2:
                    filled = 43
                else:
                    filled = round(43 / 2)
                if filled != last_filled:
                    draw_progress(filled, action)
                    last_filled = filled
                if taps >= 2:
                    return True
            elif k != "TIMEOUT":
                taps = 0
                if last_filled != 0:
                    draw_progress(0, action)
                    last_filled = 0
            continue

        if lowered in ("enter", bind.confirm.lower()):
            if repeating or action == "batch":
                allowed_gap = 0.15
            else:
                allowed_gap = 0.7
            if last_confirm is None or now - last_confirm > allowed_gap:
                started = now
                repeating = False
            else:
                repeating = True
            last_confirm = now
            elapsed = now - started
            filled = round(43 * min(1.0, elapsed / duration))
            if filled != last_filled:
                draw_progress(filled, action)
                last_filled = filled
            if elapsed >= duration:
                draw_progress(43, action)
                return True
            continue

        if k == "TIMEOUT":
            if repeating or action == "batch":
                allowed_gap = 0.15
            else:
                allowed_gap = 0.7
            if last_confirm is None or now - last_confirm <= allowed_gap:
                continue
        if action == "batch":
            return False
        started = None
        last_confirm = None
        repeating = False
        if last_filled != 0:
            draw_progress(0, action)
            last_filled = 0


def draw_upgrade_menu(
    item_obj,
    category,
    levels,
    message="",
    draw_title=False,
):
    from Scripts.functions import d
    if getattr(d, "weapon_dialog_items", None) is not None:
        draw_weapon_action_menu(item_obj, "upgrade", levels, message)
        return

    from Scripts.Settings.screen import simple_text
    from Scripts.functions import (
        bind, blank, bold, clamp_item_level, format_fragment_stat, format_number, game,
        get_fragment_substats, get_item_max_level, item_stat_preview, item_upgrade_cost,
        normalize_fragment_stat, player, reset, rgback, x7, xa, xb0, xbb, xf, xlorange, xlred,
        xlyellow,
    )


    current_level = clamp_item_level(getattr(item_obj, "level", 0), category)
    max_level = get_item_max_level(category)
    target_level = min(max_level, current_level + levels)
    total_cost = item_upgrade_cost(item_obj, category, levels)
    current_stat = item_stat_preview(item_obj, category, current_level)
    target_stat = item_stat_preview(item_obj, category, target_level)
    if category == "Weapons":
        stat_name = "ATK"
    elif category == "Fragments":
        stat_name = normalize_fragment_stat(item_obj.main_stat)
    else:
        stat_name = "DEF"

    blank(18, 63, 29, 110)
    blank(31, 63, 31, 110)
    if draw_title:
        blank(16, 63, 16, 110)
        print(f"\033[16;63H{bold}↑ {xlyellow}Upgrade {item_obj.name}{reset}")

    current_filled = round((current_level * 43) / max_level)
    target_filled = round((target_level * 43) / max_level)
    xpbar = (
        f"{xbb}{' ' * current_filled}"
        f"{rgback(70, 120, 150)}{' ' * (target_filled - current_filled)}"
        f"{rgback(17,45,69)}{' ' * (43 - target_filled)}"
    )
    print(f"\033[19;63H{xb0}{' ' * 47}{reset}")
    print(f"\033[20;63H{xb0}  {xpbar}{xb0}  {reset}")
    print(f"\033[21;63H{xb0}  {xpbar}{xb0}  {reset}")
    print(f"\033[22;63H{xb0}{' ' * 47}{reset}")

    print(f"\033[24;63H{xf}{simple_text('Target level', 'New level')}: {x7}{current_level} {xf}→ {xlyellow}{bold}{target_level}/{max_level}{reset}")
    print(f"\033[25;63H{xf}Levels: {xlyellow}{bold}+{levels}{reset}{x7}  (+ increase / - decrease){reset}")
    if category == "Fragments":
        current_display = format_fragment_stat(stat_name, current_stat)
        target_display = format_fragment_stat(stat_name, target_stat)
        print(f"\033[27;63H{xf}Main stat: {x7}{current_display} {xf}→ {xa}{bold}{target_display}{reset}")
    else:
        print(f"\033[27;63H{xf}{stat_name}: {x7}{format_number(current_stat)} {xf}→ {xa}{bold}{format_number(target_stat)}{reset}")
    if category == 'Fragments':
        currency = player.dust
    else:
        currency = player.money
    if category == 'Fragments':
        currency_name = 'magic dust'
    else:
        currency_name = 'gold'
    if currency >= total_cost:
        cost_colour = xlyellow
    else:
        cost_colour = xlred
    print(f"\033[28;63H{xf}Cost: {cost_colour}{bold}{format_number(total_cost)} {currency_name}{reset}{x7}  (you have {format_number(currency)}){reset}")
    if category == "Fragments":
        existing_count = len(get_fragment_substats(item_obj))
        target_count = min(3, target_level // 5)
        new_substat_count = max(0, target_count - existing_count)
        if new_substat_count:
            if new_substat_count != 1:
                plural = 'substats'
            else:
                plural = 'substat'
            print(
                f"\033[29;63H{xf}{simple_text('After confirmation', 'New bonuses')}: "
                f"{xa}{bold}{new_substat_count} random {plural}{reset}"
            )
    if message:
        print(f"\033[31;63H{message}{reset}")
    else:
        print(f"\033[31;63H{xlorange}Confirm → {xlyellow}{bold}Enter/{bind.confirm.title()} {reset}{xlorange}| Back → {xlyellow}{bold}{bind.back.title()}/Esc{reset}")
    print(f"\033[32;63H{xlyellow}U  Upgrade all {WORDS[game.sel][0]}{reset}")


def draw_refinement_menu(item_obj, message="", draw_title=False):
    from Scripts.functions import d
    if getattr(d, "weapon_dialog_items", None) is not None:
        draw_weapon_action_menu(item_obj, "refine", message=message)
        return

    from Scripts.Settings.screen import simple_text
    from Scripts.functions import (
        bind, blank, bold, format_number, game, get_actual_atk, player, reset,
        rgback, weapon_refinement_preview, x7, xb0, xbd, xd, xf, xlorange, xlred, xlyellow,
    )


    preview = weapon_refinement_preview(item_obj)
    current_stage = preview["current_stage"]
    target_stage = preview["target_stage"]
    current_atk = get_actual_atk(item_obj)
    current_crit = compact_number(weapon_crit_damage(item_obj))
    target_crit = compact_number(weapon_crit_damage(item_obj, stored=preview["target_crit_damage"]))


    blank(18, 63, 29, 110)
    blank(31, 63, 31, 110)
    if draw_title:
        blank(16, 63, 16, 110)
        print(f"\033[16;63H{bold}✦ {xd}Refine {item_obj.name}{reset}")

    current_filled = round((current_stage * 43) / WEAPON_REFINEMENT_MAX)
    target_filled = round((target_stage * 43) / WEAPON_REFINEMENT_MAX)
    refine_bar = (
        f"{xbd}{' ' * current_filled}"
        f"{rgback(135,78,140)}{' ' * (target_filled - current_filled)}"
        f"{rgback(54,18,49)}{' ' * (43 - target_filled)}"
    )
    print(f"\033[19;63H{xb0}{' ' * 47}{reset}")
    print(f"\033[20;63H{xb0}  {refine_bar}{xb0}  {reset}")
    print(f"\033[21;63H{xb0}  {refine_bar}{xb0}  {reset}")
    print(f"\033[22;63H{xb0}{' ' * 47}{reset}")

    print(
        f"\033[24;63H{xf}{simple_text('Refinement', 'Weapon boost')}: {x7}R{current_stage} {xf}→ "
        f"{xd}{bold}R{target_stage}/{WEAPON_REFINEMENT_MAX}{reset}"
    )
    print(
        f"\033[26;63H{xf}ATK: {x7}{current_atk} {xf}→ "
        f"{xd}{bold}{preview['target_actual_atk']}{reset}"
    )
    print(
        f"\033[27;63H{xf}Crit DMG: {x7}{current_crit}% {xf}→ "
        f"{xd}{bold}{target_crit}%{reset}"
    )
    if player.money >= preview['gold_cost']:
        gold_colour = xd
    else:
        gold_colour = xlred
    if player.dust >= preview['dust_cost']:
        dust_colour = xd
    else:
        dust_colour = xlred
    print(
        f"\033[28;63H{xf}Gold: {gold_colour}{bold}{preview['gold_cost']}"
        f"{reset}{x7}  (you have {format_number(player.money)}){reset}"
    )
    print(
        f"\033[29;63H{xf}Magic dust: {dust_colour}{bold}"
        f"{preview['dust_cost']}"
        f"{reset}{x7}  (you have {format_number(player.dust)}){reset}"
    )

    if message:
        print(f"\033[31;63H{message}{reset}")
    elif current_stage >= WEAPON_REFINEMENT_MAX:
        if awakening.ready(item_obj):
            words = "Choose its effect" if awakening.waiting(item_obj) else f"Awaken for {awakening.GEMS} gems, 1,000,000 gold, 5,000 dust"
            print(f"\033[31;63H{xlred}{bold}{words} → Enter{reset}")
        else:
            print(f"\033[31;63H{xd}{bold}{'Awakened.' if awakening.effect_of(item_obj) else 'Maximum refinement reached.'}{reset}")
    else:
        print(
            f"\033[31;63H{xd}Refine → {bold}Enter/{bind.confirm.title()} "
            f"{reset}{xlorange}| Back → {xlyellow}{bold}"
            f"{bind.back.title()}/Esc{reset}"
        )
    print(f"\033[32;63H{xlyellow}U  Upgrade all {WORDS[game.sel][0]}{reset}")


def awaken_weapon(number, item_obj):
    """Pay for the awakening of a finished weapon if needed, and choose its effect. Returns a message."""
    from Scripts.functions import player, read_inventory_item, sound
    from Scripts.Screens import awaken_scene

    try:
        if not awakening.waiting(item_obj):
            short = awakening.missing(player)
            if short:
                sound("payment_failed")
                return "You need " + (", ".join(short[:-1]) + " and " + short[-1] if len(short) > 1 else short[0]) + "."
            awakening.begin(player, number)
            item_obj = read_inventory_item(number, "Weapons")
        awaken_scene.choose(player, number, item_obj)
    except OSError:
        sound("error2")
        return "The save file could not be written. Nothing was changed."
    return ""


def upgrade_selected_item():
    from Scripts.functions import d, cls
    from Scripts.Screens.batch_upgrade import run_batch_upgrade
    from Scripts.Screens.level_slider import level_target, type_number


    if getattr(d, "inventory_action_mode", "inventory") != "inventory":
        return False
    d.inventory_action_mode = "upgrade"
    try:
        from Scripts.functions import (
            apply_item_upgrade, apply_weapon_refinement, bind, clamp_item_level, d, fragment_substat_labels, game,
            get_item_max_level, item_upgrade_cost, load_item, max_affordable_upgrade_levels,
            max_item_level_for_player, player, refresh_player_core_stats,
            required_player_level_for_item, reset, save_item, setting, sound,
            weapon_refinement_preview, xa, xd, xlred, xlyellow,
        )


        def open_batch():
            completed = run_batch_upgrade(game.sel)
            cls()
            game.preserve_offset = True
            if completed or dialog is None:
                d.preserved_item_id = d.currsel
                game.goto = inventory_prep
                return True
            dialog.reopen()
            return False

        item_obj = load_item(d.currsel, game.sel)
        max_level = get_item_max_level(game.sel)
        if not item_obj or max_level is None:
            return False

        # None picks the usual starting amount, which a setting can change.
        levels = None
        message = ""
        typed = ""
        draw_title = True
        screen_mode, refined_at = None, 0.0
        dialog = open_gear_dialog()


        while True:
            item_obj = load_item(d.currsel, game.sel)
            current_level = clamp_item_level(
                getattr(item_obj, "level", 0),
                game.sel,
            )

            if game.sel == "Weapons" and current_level >= WEAPON_MAX_LEVEL:
                if screen_mode != "refinement":
                    screen_mode = "refinement"
                    draw_title = True
                    message = ""

                draw_refinement_menu(
                    item_obj,
                    message,
                    draw_title=draw_title,
                )
                draw_title = False
                if dialog is not None:
                    k = dialog.read()
                else:
                    k = key(mouse=getattr(setting, 'mouse_controls', False))
                if isinstance(k, dict):
                    if k.get("event") != "down" or k.get("button") != "left":
                        continue
                    if k.get("y") == 30 and 62 <= k.get("x", -1) < 83:
                        k = "enter"
                    elif k.get("y") == 30 and 83 <= k.get("x", -1) < 111:
                        k = "esc"
                    else:
                        continue
                if isinstance(k, str):
                    lowered = k.lower()
                else:
                    lowered = ''

                if lowered == "u":
                    if open_batch():
                        return True
                    draw_title = True
                    continue
                if lowered in ("esc", bind.back.lower()):
                    sound("map_left")
                    game.preserve_offset = True
                    draw_selected_item()
                    return False
                if lowered not in ("enter", bind.confirm.lower()):
                    continue

                if awakening.ready(item_obj):
                    # The key that finished the last refinement may still be held.
                    if time.monotonic() - refined_at < .6:
                        refined_at = time.monotonic()
                        continue
                    message = awaken_weapon(d.currsel, item_obj)
                    refresh_player_core_stats()
                    if dialog is not None:
                        dialog.items[dialog.selected] = load_item(d.currsel, game.sel)
                        dialog.reopen()
                    else:
                        cls()
                    draw_title = True
                    continue
                preview = weapon_refinement_preview(item_obj)
                if preview["current_stage"] >= WEAPON_REFINEMENT_MAX:
                    message = f"{xd}Maximum refinement reached.{reset}"
                    sound("error2")
                    continue
                missing_costs = []
                if player.dust < preview["dust_cost"]:
                    missing_costs.append(
                        f"{preview['dust_cost'] - player.dust} more magic dust"
                    )
                if missing_costs:
                    message = (
                        f"{xlred}🚫 You need {' and '.join(missing_costs)}.{reset}"
                    )
                    sound("payment_failed")
                    continue

                refined, _ = apply_weapon_refinement(item_obj)
                if not refined:
                    message = f"{xlred}🚫 This refinement is no longer available.{reset}"
                    sound("error2")
                    continue

                with backup_transaction(PROJECT_ROOT):
                    save_item(d.currsel, "Weapons")
                    record_lifetime(player, weapons_refined=1)
                    player.save()
                item_obj = copy(item_obj)
                refined_at = time.monotonic()
                refresh_player_core_stats()
                # The new crystal says it all.
                message = ""
                if dialog is not None:
                    dialog.update(item_obj, "refine", message=message)
                    dialog.start("refine", 1, [(0, f"forge_refine_{preview['target_stage']}")])
                else:
                    sound(f"ref{preview['target_stage']}")
                continue

            if screen_mode != "upgrade":
                screen_mode = "upgrade"
                draw_title = True
                message = ""

            usable_level = min(
                max_level,
                max_item_level_for_player(game.sel, player.level),
            )
            available_levels = max(0, usable_level - current_level)
            if game.sel == 'Fragments':
                currency = player.dust
            else:
                currency = player.money

            if available_levels <= 0:
                levels = 0
                if not message:
                    if current_level >= max_level:
                        message = (
                            f"{xlyellow}This item is already at its maximum level."
                            f"{reset}"
                        )
                    else:
                        next_level = min(max_level, current_level + 1)
                        required_level = required_player_level_for_item(
                            next_level,
                            game.sel,
                        )
                        message = (
                            f"{xlred}🚫 Reach player level {required_level} "
                            f"to upgrade this item again.{reset}"
                        )
            else:
                affordable_levels = max_affordable_upgrade_levels(
                    item_obj,
                    game.sel,
                    available_levels,
                    currency,
                )
                if levels is None and getattr(setting, "item_level_up_mode", "One at a time") == "All":
                    levels = affordable_levels
                levels = max(1, min(levels or 1, available_levels))

            if dialog is not None:
                dialog.typed = typed
            draw_upgrade_menu(
                item_obj,
                game.sel,
                levels,
                message if dialog is not None or not typed else f"{xf}Target level: {typed}",
                draw_title=draw_title,
            )
            draw_title = False
            if dialog is not None:
                k = dialog.read()
            else:
                k = key(mouse=getattr(setting, 'mouse_controls', False))
            if isinstance(k, dict):
                event = k.get("event")
                x = k.get("x", -1)
                y = k.get("y", -1)
                if event == "wheel" and 62 <= x < 111 and 18 <= y < 29:
                    if k.get("delta", 0) == 0:
                        continue
                    if k.get('delta', 0) > 0:
                        k = '+'
                    else:
                        k = '-'
                elif event == "down" and k.get("button") == "left":
                    if y == 30 and 62 <= x < 83:
                        k = "enter"
                    elif y == 30 and 83 <= x < 111:
                        k = "esc"
                    else:
                        continue
                else:
                    continue
            if isinstance(k, int):
                # A spot picked on the level track.
                wanted = max(1, min(available_levels, k))
                if available_levels and wanted != levels:
                    dialog.slide.tick(levels, wanted, available_levels)
                    levels, message = wanted, ""
                typed = ""
                continue
            if isinstance(k, str):
                lowered = k.lower()
            else:
                lowered = ''

            if available_levels > 0:
                typed, wanted, used = type_number(typed, lowered, bind.confirm.lower(), bind.back.lower())
                if wanted is not None:
                    needed = required_player_level_for_item(min(wanted, max_level), game.sel)
                    chosen, warning = level_target(wanted, current_level, affordable_levels, usable_level, max_level, needed)
                    message = f"{xlred}🚫 {warning}{reset}" if warning else ""
                    if warning:
                        sound("payment_failed")
                    elif chosen != levels:
                        sound("map_switch2" if chosen > levels else "map_switch3")
                    levels = chosen or levels
                elif used:
                    message = ""
                if used:
                    continue

            if lowered == "u":
                if open_batch():
                    return True
                draw_title = True
                continue
            if lowered == "m" and available_levels > 0 and lowered != bind.confirm.lower():
                if not affordable_levels:
                    message = f"{xlred}🚫 You cannot afford the next level yet.{reset}"
                    sound("payment_failed")
                else:
                    sound("map_switch2" if affordable_levels > levels else "map_switch3" if affordable_levels < levels else "map_switch2_end")
                    levels, message = affordable_levels, ""
            elif lowered == "+":
                if levels < available_levels:
                    levels += 1
                    message = ""
                    sound("map_switch2")
                else:
                    sound("map_switch2_end")
            elif lowered == "-":
                if levels > 1:
                    levels -= 1
                    message = ""
                    sound("map_switch3")
                else:
                    sound("map_switch1_end")
            elif lowered in ("esc", bind.back.lower()):
                sound("map_left")
                game.preserve_offset = True
                draw_selected_item()
                return False
            elif lowered in ("enter", bind.confirm.lower()):
                if available_levels <= 0 or levels <= 0:
                    sound("error2")
                    continue

                total_cost = item_upgrade_cost(item_obj, game.sel, levels)
                if game.sel == 'Fragments':
                    currency = player.dust
                else:
                    currency = player.money
                if game.sel == 'Fragments':
                    currency_name = 'magic dust'
                else:
                    currency_name = 'gold'
                if currency < total_cost:
                    message = f"{xlred}🚫 You need {total_cost - currency} more {currency_name}.{reset}"
                    sound("payment_failed")
                    continue

                target_level = min(max_level, current_level + levels)
                if target_level <= current_level:
                    sound("error2")
                    continue

                fragment = game.sel == "Fragments"
                known = len(fragment_substat_labels(item_obj, player.level)) if fragment else 0
                upgraded, _ = apply_item_upgrade(
                    item_obj,
                    game.sel,
                    levels,
                )
                if not upgraded:
                    message = f"{xlred}🚫 This upgrade is no longer available.{reset}"
                    sound("error2")
                    continue
                with backup_transaction(PROJECT_ROOT):
                    save_item(d.currsel, game.sel)
                    record_lifetime(player, gear_levels_added=target_level - current_level)
                    player.save()
                item_obj = copy(item_obj)
                refresh_player_core_stats()
                new_level = current_level + levels
                new = fragment_substat_labels(item_obj, player.level)[known:] if fragment else []
                # Without animations, words announce what the crystals would show.
                message = ""
                if new and (dialog is None or not dialog.animated):
                    message = f"New substat{'s' if len(new) > 1 else ''}: " + ", ".join(f"{value} {name}" for _, value, name in new)
                if dialog is not None:
                    # Higher levels ring a little brighter.
                    pitch = 0.88 + 0.3 * (new_level - 1) / max(1, max_level - 1)
                    cues = gear_scene.strike_cues(levels, pitch)
                    begins = gear_scene.strike_length(levels)
                    cues += [(begins + gear_scene.NEXT * index, f"forge_substat_{known + index + 1}") for index in range(len(new))]
                    dialog.update(item_obj, "upgrade", 1, message)
                    dialog.start("strike", levels, cues, len(new))
                else:
                    pitch = 0.5 + 0.75 * (new_level - 1) / max(1, max_level - 1)
                    sound(f"smith {pitch:.4f}")
                levels = None

    finally:

        close_gear_dialog()
        d.inventory_action_mode = "inventory"


def draw_delete_menu(item_obj, category):
    from Scripts.functions import d
    if getattr(d, "weapon_dialog_items", None) is not None:
        draw_weapon_action_menu(item_obj, "delete")
        return

    from Scripts.functions import (
        bind, blank, bold, format_number, item_salvage_rewards, reset, rgb, setting, x0, x3,
        x7, xb, xc, xf, xlorange, xlred, xlyellow,
    )


    blank(16, 63, 16, 110)
    blank(18, 63, 29, 110)
    blank(31, 63, 31, 110)
    print(f"\033[16;63H{bold}🗑️ {xlred}Salvage {item_obj.name}?{reset}")
    print(f"\033[19;63H{x0}███████████████████████████████████████████████")
    draw_confirmation_progress(0, "delete")
    print(f"\033[22;63H{x0}███████████████████████████████████████████████{reset}")

    item_label = ITEM_LABELS.get(category, "item")
    confirm_keys = f"Enter/{bind.confirm.upper()}"
    confirmation_prompt = {
        "Single-tap": f"Press {confirm_keys} once, or click here",
        "Double-tap": f"Press {confirm_keys} twice, or click here twice",
        "Hold": f"Hold {confirm_keys}, or hold here",
    }[getattr(setting, "confirmation_method", "Hold")]
    print(f"\033[24;63H{reset}{xc}→ {confirmation_prompt}{reset}")
    print(f"\033[25;63H{reset}{xb}→ [{bind.back.upper()} / Esc] Cancel · or click here{reset}")

    gold, dust = item_salvage_rewards(item_obj, category)
    print(f"\033[27;63H{reset}{xf}{rgb(255, 206, 124)}📦 Salvaging this {item_label} gives:{reset}")
    if category == "Fragments":
        print(f"\033[28;66H{reset}{x7}╰─ ✨ {xlyellow}{bold}{format_number(dust)} {reset}{xlyellow}magic dust")
    else:
        print(f"\033[28;66H{reset}{x7}├─ 🪙 {xlyellow}{bold}{format_number(gold)} {reset}{xlyellow}gold")
        print(f"\033[29;66H{reset}{x7}╰─ ✨ {xlyellow}{bold}{format_number(dust)} {reset}{xlyellow}magic dust")
    print(f"\033[31;63H{xlorange}⚠️ You will lose this {item_label} permanently!{reset}")


def delete_selected_item():
    from Scripts.functions import d
    from Scripts.save_backups import backup_transaction
    from Scripts.functions import PROJECT_ROOT


    if getattr(d, "inventory_action_mode", "inventory") != "inventory":
        return False
    d.inventory_action_mode = "delete"
    try:

        with backup_transaction(PROJECT_ROOT):
            from Scripts.functions import (
                blank, d, game, inventory_item_is_protected, item_salvage_rewards, load_item, player, remove_inventory_item, reset,
                sound, xlred,
            )


            item_obj = load_item(d.currsel, game.sel)
            if not item_obj:
                return False
            if int(getattr(item_obj, "locked", 0)) == 1:
                blank(31, 63, 31, 110)
                print(f"\033[31;63H{xlred}🔒 Unlock this item before deleting it.{reset}")
                sound("error2")
                return False

            if inventory_item_is_protected(d.currsel, game.sel):
                blank(31, 63, 31, 110)
                print(f"\033[31;63H{xlred}Unequip this item before salvaging it.{reset}")
                sound("error2")
                return False

            dialog = open_gear_dialog()
            draw_delete_menu(item_obj, game.sel)
            sound("salvage_on_1" if dialog is None else "forge_unmake")
            if dialog is None:
                confirmed = hold_for_confirmation("delete")
            else:
                confirmed = dialog.confirm_salvage(hold_for_confirmation)
            if confirmed == "batch":
                return "batch"
            if not confirmed:
                sound("salvage_undo" if dialog is None else "forge_spare")
                game.preserve_offset = True
                draw_selected_item()
                return False

            gold, dust = item_salvage_rewards(item_obj, game.sel)
            if not remove_inventory_item(d.currsel, game.sel, d.length):
                sound("error2")
                game.preserve_offset = True
                draw_selected_item()
                return False

            player.money += gold
            player.dust += dust
            record_lifetime(player, gear_salvaged=1)
            player.save()
            d.length -= 1
            game.comparing.clear()
            game.is_comparing = False

        # The salvage is saved, so skipping the animation cannot lose it.
        if dialog is None:
            sound(f"salvage{random.randint(1, 3)}")
        else:
            dialog.shatter()
        d.inventory_equip_blocked_until = time.monotonic() + 1.0
        if d.length <= 0:
            game.goto = noitems
            return True

        d.preserved_item_id = max(1, min(d.currsel, d.length))
        game.goto = reload_items
        return True

    finally:

        close_gear_dialog()
        d.inventory_action_mode = "inventory"


WEAPONS_PER_PAGE = 9
WEAPON_CONTROLS = (
    ("Enter", "Equip", "enter"), ("U", "Upgrade", "u"), ("⌫", "Salvage", "backspace"),
    ("Space", "Compare", "space"), ("L", "Lock", "l"),
)
WEAPON_CONTROL_HINT = " · ".join(f"{label} {action}" for label, action, _ in WEAPON_CONTROLS)


def gear_browser_controls(category):
    from Scripts.functions import supports_comparison

    if category == "Consumables":
        return ()
    if supports_comparison(category):
        return WEAPON_CONTROLS
    return tuple(control for control in WEAPON_CONTROLS if control[2] != "space")


def browser_equipped_ids(category):
    from Scripts.functions import inv_active_paths, read

    return {str(read(path, default="none")).strip() for path in inv_active_paths(category)}


def weapon_card_line(item_obj, item_id, selected=False, offset=0, hovered=False, equipped=False):
    from Scripts.functions import bold, reset, rgb, shine, x7, xf
    from Scripts.Screens.terminal_frame import fit_text, cell_width

    ink, values = INVENTORY_RARITY_STYLES.get(item_obj.rarity, (xf, (255, 255, 255)))
    if equipped:
        marker = '✓'
    else:
        if selected:
            marker = '→'
        else:
            marker = '›'
    if selected:
        name = shine(text=item_obj.name, color=values, bold=True, offset=offset)
        label = f"{xf}{bold}[{item_id}] {marker} {inv_type_icon(item_obj)} {name}{reset}"
    else:
        ink = rgb(*(max(75, round(value * 0.48 + 65 * 0.52)) for value in values))
        if hovered:
            ink = rgb(*(round(value * 0.35 + 255 * 0.65) for value in values))
        label = f"{ink}[{item_id}] {marker} {inv_type_icon(item_obj)} {item_obj.name}{reset}"
    if hasattr(item_obj, "quantity"):
        from Scripts.functions import format_number

        level = "×" + format_number(item_obj.quantity)
    else:
        level = "—" if getattr(item_obj, "load_error", None) else f"↑{item_obj.level}"
    level_width = sum(cell_width(char) for char in level)
    return fit_text(label, 46 - level_width) + " " + (xf if selected else rgb(112, 115, 124)) + level + reset


def browser_title(category):
    art = GEAR_TITLE_ART.get(category, GEAR_TITLE_ART["Weapons"])
    accent = (82, 133, 183) if category in ("Bodywear", "Helmets") else (240, 232, 158)
    title = render_ansi_title(art, 2, 69, accent)
    return re.sub(r"\x1b\[(\d+);(\d+)H", lambda match: f"\x1b[{match[1]};{int(match[2]) + 2}H", title)


def open_gear_dialog():
    """Return the animated dialog for the gear browser, or None outside it."""
    from Scripts.functions import d, game
    from Scripts.Screens.gear_dialog import GearDialog

    if getattr(d, "weapon_dialog_items", None) is None:
        return None
    if getattr(d, "gear_dialog", None) is None:
        d.gear_dialog = GearDialog(d.weapon_dialog_items, d.currsel, game.sel, browser_title(game.sel), getattr(d, "weapon_dialog_scene", None))
    return d.gear_dialog


def close_gear_dialog():
    from Scripts.functions import d

    dialog = getattr(d, "gear_dialog", None)
    if dialog is not None:
        dialog.flush()
    d.gear_dialog = None


def draw_weapon_action_menu(item_obj, action, levels=1, message=""):
    dialog = open_gear_dialog()
    dialog.update(item_obj, action, levels, message)
    dialog.draw()


def fragment_browser_details(item_obj):
    from Scripts.functions import (
        FRAGMENT_SETS, bold, format_fragment_set_effect, fragment_substat_labels,
        player, reset, rgb, scale_fragment_bonus, unbold, x7, xf,
    )

    details = []
    for row, (pieces, effects) in enumerate(FRAGMENT_SETS.get(item_obj.set_name, {}).items(), start=26):
        bonus = ", ".join(format_fragment_set_effect(effect, scale_fragment_bonus(effect, value, player.level))
                          for effect, value in effects.items())
        label = f"{item_obj.set_name} set · {pieces} pieces"
        details.append((row, f"{xf}✦ {bold}{label}{unbold}{x7} · {xf}{bonus}{reset}"))

    fields = [
        (f"{rgb(*color)}{bold}◆ {name}{unbold}", f"{rgb(*color)}{value}")
        for color, value, name in fragment_substat_labels(item_obj, player.level)
    ]
    if len(fields) < 3:
        fields.append(("◇ Next substat", f"Lv {(len(fields) + 1) * 5}"))
    fields.extend([("", "")] * (4 - len(fields)))
    return details, (fields[:2], fields[2:])


def browser_order(items, category, equipped):
    if category == "Fragments":
        return sorted(items, key=lambda number: str(number) not in equipped)
    return list(items)


def salvage_batch(dialog):
    """Commit only the gear shown in the live forge, from highest file ID down."""
    from Scripts import functions as game_api

    items, category = dialog.items, dialog.category
    d = game_api.d
    ids = sorted(dialog.marked, reverse=True)
    if not ids:
        return False
    rewards = [dialog.rewards[i] for i in reversed(ids)]
    gold, dust = map(sum, zip(*rewards))
    with backup_transaction(PROJECT_ROOT):
        for number in ids:
            try:
                current = game_api.read_inventory_item(number, category)
            except (OSError, ValueError, TypeError, OverflowError):
                game_api.sound("error2")
                return False
            if (not current or int(getattr(current, "locked", 0))
                    or game_api.inventory_item_is_protected(number, category)
                    or vars(current) != vars(items[number])):
                game_api.sound("error2")
                return False
        removed = []
        for number in ids:
            if not game_api.remove_inventory_item(number, category, d.length):
                break
            removed.append(items[number])
            d.length -= 1
        if not removed:
            game_api.sound("error2")
            return False
        if len(removed) != len(ids):
            gold, dust = map(sum, zip(*rewards[-len(removed):]))
            dialog.facts.update(batch=removed, gold=gold, dust=dust)
            d.inventory_result = f"Stopped early. Salvaged {len(removed)} items."
        game_api.player.money += gold
        game_api.player.dust += dust
        record_lifetime(game_api.player, gear_salvaged=len(removed))
        game_api.player.save()
    dialog.shatter()
    d.inventory_equip_blocked_until = time.monotonic() + 1
    return True


def draw_weapons_menu(items, selected, comparing=(), notice="", hovered=None, shine_offset=0,
                      *, equipped_ids=None, control_entries=None, filtered=False):
    from Scripts.functions import (
        bind, bold, effective_weapon_base, format_fragment_stat, format_number, fragment_stat_icon, game, inv_compare_value,
        item_level_display, item_stat_preview, player, required_player_level_for_item, reset, rgb,
        setting, unbold, italic, visible_len, x7, x8, xa, xc, xf, xlorange, xlred, xlyellow,
    )
    from Scripts.Screens.terminal_frame import fit_text
    from Scripts.encounters import TRAIT_DESCRIPTIONS, potion_rules
    import textwrap

    category = game.sel
    confirm_key = getattr(bind, "confirm", "enter").upper()
    equip_hint = "Enter" if confirm_key == "ENTER" else f"Enter/{confirm_key}"
    category_title = CATEGORY_TITLES.get(category, str(category)).strip()
    fragment = category == "Fragments"
    consumable = category == "Consumables"
    stat_name = "ATK" if category == "Weapons" else "DEF"
    if equipped_ids is None:
        equipped_ids = browser_equipped_ids(category)
    order = browser_order(items, category, equipped_ids)
    page = order.index(selected) // WEAPONS_PER_PAGE if items else 0
    page_count = max(1, (len(items) + WEAPONS_PER_PAGE - 1) // WEAPONS_PER_PAGE)
    item_obj = items.get(selected)
    load_error = getattr(item_obj, "load_error", None)
    equipped = str(selected) in equipped_ids
    if control_entries is None:
        control_entries = gear_browser_controls(category) if items else ()

    gray = tuple(map(int, x7[7:-1].split(";")))
    red = tuple(map(int, xc[7:-1].split(";")))
    new_edges = {}
    for listed_row in range(24, 36):
        new_edges[listed_row] = rgb(*(round(a + (b - a) * (listed_row - 24) / 11) for a, b in zip(gray, red)))
    edges = new_edges
    with terminal_frame():
        # house's frame and bottom fade, with more room for the illustration.
        told = notes()
        if told is not None:
            # The scene draws the hero and the chosen piece.
            told.update(item=item_obj, key=(selected, getattr(item_obj, "name", "")))
        for row in range(7, 36):
            edge = edges.get(row, x7)
            print(f"\033[{row};3H{edge}│{' ' * 67}│{reset}", end="")
        print(f"\033[7;3H{x7}╭{'─' * 67}╮{reset}", end="")
        print(f"\033[24;3H{edges[24]}├{'─' * 67}┤{reset}", end="")
        print(f"\033[33;3H{edges[33]}├{'─' * 67}┤{reset}", end="")
        print(f"\033[35;3H{edges[35]}╰{'─' * 67}╯{reset}", end="")

        # the supplied axe keeps its shape; its handle rests on the divider.
        axe = (
            "          A", "         /!\\", "        / ! \\",
            " /\\     )___(", "(  `.____(_)_________", '|           __..--""',
            "(       _.-|", " \\    ,' | |", "  \\  /   | |",
            "   \\(    | |", "    `    | |", "         | |",
        )
        steel = rgb(176, 207, 225)
        if told is not None:
            pass
        elif category == "Weapons":
            for row, line in enumerate(axe, start=12):
                print(f"\033[{row};6H{xf}{line}{reset}", end="")
        else:
            if category != "Helmets":
                art = ("   ___ ___", " /| |/|\\| |\\", "/_| ´ |.` |_\\",
                       "  |   |.  |", "  |   |.  |", "  |___|.__|")
                start_row = 16
            else:
                art = ('     ,~"""~.', '  ,-/       \\-.' , ".' '`._____.'` `.",
                       "`-._         _,-'", "    `--...--'")
                start_row = 16
            for row, line in enumerate(art, start=start_row):
                art_column = 6 if category == "Helmets" else 8
                print(f"\033[{row};{art_column}H{steel}{line}{reset}", end="")

        figure = (
            "   ██████", " ██      ██", " ██ •  • ██", " ██      ██",
            "   ██████", "     ██", "     ██    ██", "     ██  ██",
            "  ███████", "██   ██", "     ██", "     ██",
            "   ██  ██", " ██      ██",
        )
        if category in ("Bodywear", "Fragments", "Consumables"):
            shift = 4
        else:
            if category == 'Helmets':
                shift = 2
            else:
                shift = 0
        for row, (line, figure_ink) in enumerate(zip(figure if told is None else (), portrait_colors(player, len(figure))), start=10):
            print(f"\033[{row};{27 - shift}H{figure_ink}{line}{reset}", end="")

        if item_obj is None:
            subtitle = ""
            stats = ()
            empty = 'No matches' if filtered else 'No fragments'
            print(f"\033[14;{43 - shift}H{fit_text(xf + bold + empty, 26 + shift)}", end="")
        else:
            name = item_obj.name
            if visible_len(name) > 23 + shift:
                short_name = ""
                for char in name:
                    if visible_len(short_name + char) > 20 + shift:
                        break
                    short_name += char
                name = short_name.rstrip() + "..."
            print(f"\033[14;{43 - shift}H{fit_text(xf + bold + inv_type_icon(item_obj) + ' ' + name + reset, 26 + shift)}", end="")
            if load_error:
                subtitle = ""
                stats = ()
            elif fragment:
                subtitle = f"({item_obj.set_name} set · {item_obj.slot})"
                main = format_fragment_stat(item_obj.main_stat, item_stat_preview(item_obj, category, item_obj.level), signed=True)
                required = required_player_level_for_item(item_obj.level, category)
                stats = [(17, fragment_stat_icon(item_obj.main_stat), "Main", main),
                         (18, "⌬", "Level", item_level_display(item_obj, category)),
                         (19, "⌬", "Requires", f"Lv {required}")]
            elif consumable:
                subtitle = "(single-use potion)"
                percent, interval = potion_rules(player.level, None)
                heals, lasts = item_obj.potion.key == "heal", item_obj.potion.lasting
                stats = [(17, "▣", "Owned", format_number(item_obj.quantity)),
                         (18, "✚", "HP restored", f"{percent}%") if heals else (18, "◷", "Lasts", f"{potions.TURNS + (item_obj.potion.key == 'renewal')} turns" if lasts else "at once")]
            else:
                rarity = {"08": "common", "02": "rare", "03": "special", "0d": "legendary", "0e": "divine", "0f": "ultra-divine"}.get(item_obj.rarity, "common")
                type_name = str(getattr(item_obj, "type_raw", "weapon")).lower()
                subtitle = f"({rarity} {type_name})"
                value = item_stat_preview(item_obj, category, item_obj.level)
                stats = [(17, "⇲", stat_name, format_number(value))]
                if category == "Weapons":
                    crit = format_number(weapon_crit_damage(item_obj))
                    stats.append((18, "𐫰", "Crit damage", crit + "%"))
                stats.append((17 + len(stats), "⌬", "Level", str(item_obj.level)))
        summary = [(15, f"{rgb(193, 195, 201)}{subtitle}{reset}")]
        new_counts = []
        for (listed___, listed_icon, listed_label, listed___) in stats:
            new_counts.append(max(1, 13 - visible_len(listed_icon + ' ' + listed_label)) + 2 + (1 if listed_label != 'Crit damage' and category == 'Weapons' else 0))
        counts = new_counts
        if 3 in counts:
            new_counts = []
            for listed_count in counts:
                new_counts.append(listed_count + 1)
            counts = new_counts
        for (row, icon, label, value), count in zip(stats, counts):
            room = 26 + shift - visible_len(f"{icon} {label}{value}")
            dashes = "." * min(count, max(1, room))
            summary.append((row, f"{xf}{icon} {rgb(255, 219, 187)}{label}{x8}{dashes}{xlyellow}{bold}{value}{reset}"))
        status_row = stats[-1][0] + 2 if stats else 20
        statuses = []
        if equipped and not load_error:
            statuses.append(f"✅ {rgb(170, 225, 184)}{bold}Equipped{reset}")
        if int(getattr(item_obj, "locked", 0)):
            statuses.append(f"🔒 {rgb(242, 169, 169)}{bold}Locked{reset}")
        summary.extend((status_row + index, text) for index, text in enumerate(statuses[:3]))
        for row, text in summary:
            print(f"\033[{row};{43 - shift}H{fit_text(text, 26 + shift)}", end="")

        advanced = ()
        if load_error:
            details = [(26, xlred + load_error + reset)]
        elif item_obj is None:
            help_text = "Press F to change or clear filters." if filtered else "Equip fragments in Bracelet, Necklace and Ring slots."
            details = [(26, xf + help_text + reset)]
        elif consumable:
            details = [
                (26, f"{xf}✦ {bold}Effect:{unbold} {f'Restores {percent}% of your maximum HP on the road.' if item_obj.potion.key == 'heal' else item_obj.potion.effect}{reset}"),
                (27, f"{x7}Drink free every {interval} turns. Drinking sooner costs a turn.{reset}"),
                (28, f"{x7}In a fight, hold {bind.heal.upper()} to switch between your potions.{reset}"),
            ]
        elif fragment:
            details, advanced = fragment_browser_details(item_obj)
        else:
            required_level = required_player_level_for_item(item_obj.level, category)
            ability = str(item_obj.ability or "None").strip()
            ability_text = TRAIT_DESCRIPTIONS.get(ability, ability)
            special_descriptions = {
                "Befriend a Shark in 30 Days": "A phantom shark attacks after you. Phantom beings cannot be killed.",
                "Krita User Manual": "Hits make the enemy dizzy permanently. Each stack slows it by 1% and increases damage taken by 1%.",
                "Wand of Galanb III.": "Three pigeons inflict two turns of bleeding based on the enemy's max HP.",
            }
            ability_text = special_descriptions.get(item_obj.name, ability_text)
            awake = awakening.effect_of(item_obj) if category == "Weapons" else None
            if awake is not None:
                # Both effects matter, so each gets one line.
                ability_text = fit_text(ability_text, 50).rstrip()
            ability_lines = textwrap.wrap("✦ Ability: " + ability_text, 63)
            if len(ability_lines) > 2:
                ability_lines = ability_lines[:2]
                ability_lines[-1] = ability_lines[-1][:60].rstrip() + "..."
            new_details = []
            for (listed_index, listed_line) in enumerate(ability_lines):
                new_details.append((26 + listed_index, xf + (listed_line.replace('Ability:', bold + 'Ability:' + unbold, 1) if listed_index == 0 else listed_line) + reset))
            if awake is not None:
                new_details = new_details[:1] + [(27, f"\x1b[38;2;255;143;116m{awake.icon} {bold}{awake.name}:{unbold} {xf}{fit_text(awake.text, 58 - len(awake.name)).rstrip()}{reset}")]
            details = new_details

            growth = format_number(float(getattr(item_obj, "level_power", 0)) * 100) + "%/level"
            base = effective_weapon_base(item_obj) if category == "Weapons" else getattr(item_obj, "defense", 0)
            advanced = [
                (("⇲ Base " + stat_name, format_number(base)), ("↗ Growth", growth)),
                (("⌬ Required Lv", str(required_level)), ("✦ Refinement", f"{getattr(item_obj, 'refine', 0)}/{WEAPON_REFINEMENT_MAX}")),
            ]
            if category != "Weapons":
                advanced[1] = (advanced[1][0], ("", ""))
        new_counts = []
        for listed_fields in advanced:
            for (listed_label, listed__) in listed_fields:
                if listed_label:
                    new_counts.append(max(1, 15 - visible_len(listed_label)) + 2)
        counts = new_counts
        if 3 in counts:
            extra = 1
        else:
            extra = 0
        for row, fields in zip((28, 29), advanced):
            columns = []
            for label, value in fields:
                if label:
                    preferred = max(1, 15 - visible_len(label)) + 2 + extra
                    dashes = "." * min(preferred, max(1, 30 - visible_len(label + value)))
                else:
                    dashes = ''
                columns.append(fit_text(f"{rgb(255, 219, 187)}{label}{x8}{dashes}{xlyellow}{bold}{value}{reset}", 30))
            details.append((row, "   ".join(columns)))
        details.append((30, f"{xlorange}{notice}{reset}"))
        control_parts = []
        for key_label, action, _ in control_entries:
            control_parts.append(f"{xlorange}{bold}{key_label}{unbold} {xf}{italic}{action}{reset}")
        controls = f"{x7}{unbold} · ".join(control_parts) + reset
        control_padding = ""
        details.append((32, control_padding + controls))

        if len(comparing) == 2:
            first, second = (items[item_id] for item_id in comparing)
            first_value = inv_compare_value(first, category)
            second_value = inv_compare_value(second, category)
            if category == 'Weapons':
                metric = setting.weapon_comparison_metric
            else:
                metric = 'Defense'
            width = 29
            if visible_len(first.name) <= width:
                first_name = first.name
            else:
                first_name = first.name[:width - 3] + '...'
            if visible_len(second.name) <= width:
                second_name = second.name
            else:
                second_name = second.name[:width - 3] + '...'
            title = f"{category_title} comparison · {metric}"
            left_value = format_number(first_value)
            right_value = format_number(second_value)
            if first_value == second_value:
                outcome = 'Equal values'
            else:
                if first_value > second_value:
                    outcome = '← Higher'
                else:
                    outcome = 'Higher →'
            details = [
                (26, " " * max(0, (63 - visible_len(title)) // 2) + f"{xlyellow}{bold}{title}{reset}"),
                (28, fit_text(f"{xf}{first_name}{reset}", width) + f"{x7}  │  {reset}" + fit_text(f"{xf}{second_name}{reset}", width)),
                (29, fit_text(f"{xlyellow}{bold}{left_value}{reset}", width) + f"{x7}  │  {reset}" + fit_text(f"{xlyellow}{bold}{right_value}{reset}", width)),
                (30, " " * max(0, (63 - visible_len(outcome)) // 2) + f"{xa}{bold}{outcome}{reset}"),
                (32, control_padding + controls),
            ]
        for row, text in details:
            edge = edges[row]
            print(f"\033[{row};3H{edge}│  {fit_text(text, 63)}{edge}  │{reset}", end="")
        print(f"\033[31;3H{edges[31]}├{'─' * 67}┤{reset}", end="")
        back = f"{xlred}{bold}[{bind.back.upper()}] ← 🏠 Back to inventory{reset}"
        print(f"\033[34;3H{edges[34]}│ {fit_text(back, 65)}{edges[34]} │{reset}", end="")

        item_count = sum(item.quantity for item in items.values()) if consumable else len(items)
        print(f"\033[5;74H{fit_text(f'{xf}{bold}{category_title} → Page {page + 1}/{page_count} (items: {format_number(item_count)})', 51)}", end="")
        if control_entries:
            hint = f"↑↓ pick · {equip_hint} equip · ←→ page"
        elif consumable:
            hint = "↑ ↓ inspect · ← → pages"
        else:
            hint = ""
        print(f"\033[6;74H{fit_text(x7 + hint, 37)}", end="")
        filter_label = "[F] Filters" + (" ✓" if filtered else "  ")
        print(f"\033[6;112H{xlorange}{bold}{filter_label}{reset}", end="")
        for slot in range(WEAPONS_PER_PAGE):
            row = 8 + slot * 3
            position = page * WEAPONS_PER_PAGE + slot
            item_id = order[position] if position < len(order) else None
            if item_id not in items:
                for empty_row in range(row, row + 3):
                    print(f"\033[{empty_row};74H{reset}{' ' * 51}", end="")
                continue
            chosen = item_id == selected
            _, values = INVENTORY_RARITY_STYLES.get(items[item_id].rarity, (xf, (255, 255, 255)))
            if chosen:
                border = rgb(*(round(value * 0.25 + 255 * 0.75) for value in values))
            else:
                border = x7
            if item_id == hovered and not chosen:
                border = rgb(*(round(value * 0.55 + 190 * 0.45) for value in values))
            label = weapon_card_line(items[item_id], item_id, chosen, shine_offset, hovered=item_id == hovered, equipped=str(item_id) in equipped_ids)
            print(f"\033[{row};74H{border}╭{'─' * 49}╮{reset}", end="")
            print(f"\033[{row + 1};74H{border}│ {label}{border} │{reset}", end="")
            print(f"\033[{row + 2};74H{border}╰{'─' * 49}╯{reset}", end="")
        print(f"\033[35;74H{reset}{' ' * 51}", end="")


def weapons_menu():
    from Scripts.functions import game

    with living(armoury, category=game.sel):
        _weapons_menu()


def _weapons_menu():
    from Scripts.functions import (
        animations_enabled, bind, cls, cursor, d, duplicate_inventory_item, game,
        inv_active_path, supports_comparison, inventory_item_is_protected, load_item,
        menu_navigation_key, player, read,
        refresh_player_core_stats, remove_inventory_item, save_item, setting, sound,
        required_player_level_for_item, update,
    )

    category = game.sel
    confirm_key = getattr(bind, "confirm", "enter").lower()
    d.inventory_action_mode = "inventory"
    consumable = category == "Consumables"
    items, id_map = {}, {}
    if consumable:
        for number, potion in enumerate(potions.POTIONS.values(), 1):
            items[number] = SimpleNamespace(name=potion.name, rarity="03", type_raw="potion" if potion.key == "heal" else f"{potion.key} potion",
                                            quantity=potions.owned(player, potion.key), potion=potion)
        d.length = len(items)
    else:
        id_map = sort_item_category(
            PROJECT_ROOT / "Items", category, "Off", "Ascending",
            before_change=lambda path: backup_before_write(
                PROJECT_ROOT, path, "", getattr(setting, "backup_count", 3)
            ),
        )
        d.length = inventory_item_count(category)
        if not d.length and category != "Fragments":
            game.goto = noitems
            return
        for listed_item_id in range(1, d.length + 1):
            try:
                items[listed_item_id] = copy(load_item(listed_item_id, category))
            except (OSError, ValueError, TypeError, OverflowError):
                filename = f"item{listed_item_id}.txt"
                items[listed_item_id] = SimpleNamespace(
                    name=f"Unreadable gear #{listed_item_id}", rarity="", level=0, type_raw="!", ability="",
                    load_error=f"Cannot open {category}/{filename}. The file was kept.",
                )
    from Scripts.Screens.inventory_filters import edit_filters, filtered_items

    all_items = items
    filters = getattr(d, "browser_filters", {}).get(category, {})
    items = filtered_items(all_items, category, filters)
    controls = gear_browser_controls(category) if items else ()
    control_hint = " · ".join(f"{label} {action}" for label, action, _ in controls)
    can_compare = supports_comparison(category)
    remembered = 1
    if not consumable and getattr(setting, "remember_last_inventory_selection", False):
        remembered = setting.inventory_last_selections.get(category, 1)
    selected = getattr(d, "preserved_item_id", None) or remembered
    d.preserved_item_id = None
    selected = int(selected)
    selected = max(1, min(id_map.get(selected, selected), d.length))
    comparing = []
    notice = getattr(d, "inventory_result", "")
    d.inventory_result = ""
    hovered = None
    redraw = True
    cls()
    cursor(False)
    if notes() is None:
        print(browser_title(category), end="", flush=True)
    equipped_ids = browser_equipped_ids(category)
    blocked = False

    def refresh_view(keep=None):
        nonlocal items, controls, control_hint, hovered, redraw, selected, notice
        items = filtered_items(all_items, category, filters)
        controls = gear_browser_controls(category) if items else ()
        control_hint = " · ".join(f"{label} {action}" for label, action, _ in controls)
        comparing.clear()
        hovered, redraw, notice = None, True, ""
        selected = keep if keep in items else next(iter(browser_order(items, category, equipped_ids)), 1)

    def mass_salvage():
        from Scripts.Screens.gear_dialog import MassSalvage
        with aside():
            picker = MassSalvage(all_items, selected, category, equipped_ids, visible=items, filters=filters)
            picker.run()
        d.preserved_item_id = max(1, min(picker.selected, d.length))
        game.goto = inventory_prep

    shine_started = time.monotonic()
    last_shine_frame = 0
    while True:
        order = browser_order(items, category, equipped_ids)
        if order and selected not in items:
            selected = order[0]
        d.currsel = selected
        position = order.index(selected) + 1 if items else 1
        page = (position - 1) // WEAPONS_PER_PAGE
        begin = page * WEAPONS_PER_PAGE + 1
        end = min(len(order), begin + WEAPONS_PER_PAGE - 1)
        now = time.monotonic()
        shine_offset = (now - shine_started) * 0.36
        if redraw:
            draw_weapons_menu(items, selected, comparing, notice, hovered, shine_offset,
                              equipped_ids=equipped_ids, control_entries=controls, filtered=bool(filters))
            redraw = False
            last_shine_frame = now
        animate = bool(items) and animations_enabled() and getattr(setting, "text_shine", True)
        if animate and now - last_shine_frame >= busy_frame():
            label = weapon_card_line(items[selected], selected, True, shine_offset, equipped=str(selected) in equipped_ids)
            row = 9 + (position - begin) * 3
            with terminal_frame():
                print(f"\033[{row};76H{label}", end="")
            last_shine_frame = now
        if animate:
            timeout = max(0, busy_frame() - (time.monotonic() - last_shine_frame))
        else:
            timeout = None
        pressed = key(timeout=timeout, mouse=getattr(setting, "mouse_controls", False), hover=True)
        if pressed in (None, "TIMEOUT"):
            continue
        if isinstance(pressed, dict):
            event = pressed.get("event")
            x, y = pressed.get("x", -1), pressed.get("y", -1)
            if event == "move":
                if 73 <= x < 124 and 7 <= y < 34:
                    target_hover = begin + (y - 7) // 3
                else:
                    target_hover = None
                if target_hover is not None and target_hover > end:
                    target_hover = None
                if target_hover is not None:
                    target_hover = order[target_hover - 1]
                if target_hover != hovered:
                    hovered = target_hover
                    redraw = True
                continue
            if event == "down" and pressed.get("button") == "left" and y == 5 and 111 <= x < 124:
                target, pressed = selected, "f"
            elif event == "wheel" and 73 <= x < 124 and 7 <= y < 34:
                if pressed.get('delta', 0) > 0:
                    direction = -1
                else:
                    direction = 1
                target = max(1, min(len(order), position + direction))
                target = order[target - 1] if order else selected
                pressed = None
            elif event in ("down", "double") and pressed.get("button") == "left" and 73 <= x < 124 and 7 <= y < 34:
                target = begin + (y - 7) // 3
                if target > end:
                    continue
                target = order[target - 1]
                if event == 'double':
                    pressed = 'enter'
                else:
                    pressed = None
            elif event == "down" and pressed.get("button") == "left" and 2 <= x < 71 and y == 33:
                target = selected
                pressed = bind.back
            elif event == "down" and pressed.get("button") == "left" and y == 31:
                target = selected
                action = None
                for label, name, shortcut in controls:
                    text = f"{label} {name}"
                    start = 4 + control_hint.index(text)
                    if start <= x < start + len(text):
                        action = shortcut
                        break
                if action is None:
                    continue
                pressed = action
            else:
                continue
            if target != selected:
                sound(f"map_switch2 {.96 + .02 * ((target - 1) % WEAPONS_PER_PAGE):.2f}")
                selected = target
                if len(comparing) == 2:
                    comparing.clear()
                notice = ""
                redraw = True
            if pressed is None:
                continue
        if not isinstance(pressed, str):
            continue
        pressed = pressed.lower()
        if pressed in ("f", "/"):
            blocked = False
            with aside():
                choice = edit_filters(all_items, category, filters, search=pressed == "/")
            if choice is not filters:
                filters = choice
                d.browser_filters = {category: filters}
                refresh_view()
            redraw = True
            if notes() is None:
                print(browser_title(category), end="", flush=True)
            continue
        if pressed not in (confirm_key, "esc", bind.back.lower()):
            pressed = menu_navigation_key(pressed)
        if pressed == "ctrl/x" and setting.debug_shortcuts:
            pressed = "backspace"
        if blocked and pressed == "backspace":
            mass_salvage()
            return
        blocked = False
        target = position
        if pressed == "up":
            target = max(begin, position - 1)
        elif pressed == "down":
            target = max(begin, min(end, position + 1))
        elif pressed == "left" and not consumable:
            target = max(1, begin - WEAPONS_PER_PAGE)
        elif pressed == "right" and end < len(order):
            target = end + 1
        elif pressed in "1234567890" and len(pressed) == 1:
            if pressed == '0':
                slot = 10
            else:
                slot = int(pressed)
            if slot <= WEAPONS_PER_PAGE and begin + slot - 1 <= end:
                target = begin + slot - 1
        elif pressed in (bind.back.lower(), "esc") or (consumable and pressed == "left"):
            d.browser_filters = {}
            if items and not consumable and getattr(setting, "remember_last_inventory_selection", False):
                selections = dict(setting.inventory_last_selections)
                selections[category] = selected
                setting.inventory_last_selections = selections
            game.goto = inventory
            return
        elif not controls:
            continue
        elif getattr(items[selected], "load_error", None) and pressed in (
            "enter", confirm_key, "l", "space", "u", "backspace", "ctrl/d", "ctrl/x", "e",
        ):
            blocked = pressed == "backspace"
            sound("error2")
        elif pressed in ("enter", confirm_key):
            if time.monotonic() < getattr(d, "inventory_equip_blocked_until", 0):
                continue
            item_obj = items[selected]
            required = required_player_level_for_item(item_obj.level, category)
            if required > player.level:
                notice = f"Requires level {required}. You are level {player.level}."
                sound("error2")
            else:
                path = inv_active_path(category, item_obj)
                previous_id = str(read(path, default="none")).strip()
                equipped = previous_id == str(selected)
                update(path, "none" if equipped else selected)
                refresh_player_core_stats()
                equipped_ids.discard(previous_id)
                if not equipped:
                    equipped_ids.add(str(selected))
                notice = ""
                if not equipped:
                    sound("equip_1")
                if filters:
                    refresh_view(selected)
            redraw = True
        elif pressed == "l":
            item_obj = load_item(selected, category)
            item_obj.locked = 0 if int(getattr(item_obj, "locked", 0)) else 1
            save_item(selected, category)
            all_items[selected] = copy(item_obj)
            locked_id = selected
            if filters:
                refresh_view(selected)
            notice = ""
            told = notes()
            if told is None:
                sound("lock 1")
            else:
                told["latched"] = locked_id, time.monotonic()
                sound("forge_lock" if item_obj.locked else "forge_unlock", channel="sfx")
            redraw = True
        elif pressed == "space" and can_compare:
            if len(comparing) == 2:
                comparing.clear()
            if selected in comparing:
                comparing.remove(selected)
            else:
                comparing.append(selected)
            notice = f"Comparison: {len(comparing)}/2 {CATEGORY_TITLES.get(category, str(category)).strip().lower()} selected."
            sound("pop_2")
            redraw = True
        elif pressed in ("u", "backspace"):
            if pressed == "backspace" and int(getattr(items[selected], "locked", 0)):
                blocked = True
                notice = "Locked. Press Backspace again for mass salvage."
                sound("error2")
                redraw = True
                continue
            if pressed == "backspace" and inventory_item_is_protected(selected, category):
                blocked = True
                notice = "Equipped. Press Backspace again for mass salvage."
                sound("error2")
                redraw = True
                continue
            d.weapon_dialog_items = items.copy()
            d.weapon_dialog_scene = None if notes() is None else dict(notes(), item=items[selected])
            game.comparing = []
            game.is_comparing = False
            batch = False
            try:
                with aside():
                    if pressed == "u":
                        upgrade_selected_item()
                    else:
                        batch = delete_selected_item() == "batch"
            finally:
                d.weapon_dialog_items = d.weapon_dialog_scene = None
            if batch:
                mass_salvage()
                return
            d.preserved_item_id = max(1, min(d.currsel, d.length))
            game.goto = inventory_prep
            return
        elif setting.debug_shortcuts and pressed == "ctrl/d":
            if duplicate_inventory_item(selected, category, d.length):
                d.preserved_item_id = selected
                game.goto = inventory_prep
                return
        elif setting.debug_shortcuts and pressed == "e":
            from Scripts.Tools.modify import open_text_file
            open_text_file(str(PROJECT_ROOT / "Items" / category / f"item{selected}.txt"))
        if pressed in ("l", "enter", confirm_key):
            continue
        target = order[target - 1] if order else selected
        if target != selected:
            sound(f"map_switch2 {.96 + .02 * ((target - 1) % WEAPONS_PER_PAGE):.2f}")
            selected = target
            hovered = None
            if len(comparing) == 2:
                comparing.clear()
            notice = ""
            redraw = True


def inventory_prep():
    from Scripts.functions import (
        bold, cls, cursor, d, game, player, reset, setting, unbold, visible_len, x6, x7, x8,
        xe, xf, xlorange, xlyellow,
    )


    if game.sel in ("Weapons", "Bodywear", "Helmets", "Fragments") and not getattr(d, "weapon_legacy_action", False):
        game.goto = weapons_menu
        return

    d.massdelete = 0
    d.current = 0
    d.hold_item = 0
    d.inventory_action_mode = "inventory"
    d.length = inventory_item_count(game.sel)

    if d.length == 0:
        game.goto = noitems
        return

    cls()
    cursor(False)
    print()

    category_title = CATEGORY_TITLES.get(game.sel, str(game.sel))


    if game.sel in ("Bodywear", "Helmets"):
        print("                                                      \033[38;5;4m██████████████        ")
        print("                                                      \033[38;5;4m██\033[38;5;6m██████████\033[38;5;4m██")
        print("                                                      \033[38;5;4m██\033[38;5;6m██████████\033[38;5;4m██")
        print("                                                      \033[38;5;4m ██\033[38;5;6m████████\033[38;5;4m██ ")
        print("                                                       \033[38;5;4m ██\033[38;5;6m██████\033[38;5;4m██  ")
        print("                                                         \033[38;5;4m ██\033[38;5;6m██\033[38;5;4m██    ")
        print("                                                            \033[38;5;4m██              ")
    elif game.sel == "Weapons":
        atksymbol1=f"{x6}██████{xlyellow}"
        atksymbol2=f"{x6}██{xlyellow}██{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol3=f"{x6}██{xlyellow}██████{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol4=f"{x6}██{xlyellow}{xe}██████████{xlyellow}{x6}██{xlyellow}"
        atksymbol5=f"{x6}██{xlyellow}██████{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol6=f"{x6}██{xlyellow}██{xe}██{xlyellow}██{x6}██{xlyellow}"
        atksymbol7=f"{x6}██████{xlyellow}"
        print(f"                                                          \033[38;2;2;74;48m{atksymbol1}")
        print(f"                                                        \033[38;2;2;74;48m{atksymbol2}")
        print(f"                                                      \033[38;2;2;74;48m{atksymbol3}")
        print(f"                                                      \033[38;2;2;74;48m{atksymbol4}")
        print(f"                                                      \033[38;2;2;74;48m{atksymbol5}")
        print(f"                                                        \033[38;2;2;74;48m{atksymbol6}")
        print(f"                                                          \033[38;2;2;74;48m{atksymbol7}")
    elif game.sel == "Fragments":
        fragment_colour = RGB + "186;243;219m"
        print(f"                                                            {fragment_colour}╭──╮")
        print(f"                                                          {fragment_colour}╭─╯  ╰─╮")
        print(f"                                                        {fragment_colour}╭─╯  🧩  ╰─╮")
        print(f"                                                        {fragment_colour}│          │")
        print(f"                                                        {fragment_colour}╰─╮      ╭─╯")
        print(f"                                                          {fragment_colour}╰─╮  ╭─╯")
        print(f"                                                            {fragment_colour}╰──╯")


    if not draw_gear_title(game.sel):
        title_inner_width = 23
        title_padding = max(0, title_inner_width - visible_len(category_title))
        title_left = " " * (title_padding // 2)
        title_right = " " * (title_padding - len(title_left))
        print(f"\033#3{reset}                  {xlorange}╭───────────────────────{xlorange}╮")
        print(f"\033#4                  {xlorange}╭───────────────────────{xlorange}╮")
        print(f"\033#3                  {xlorange}│{title_left}{bold}{xlyellow}{category_title}{title_right}{xlorange}│")
        print(f"\033#4                  {xlorange}│{title_left}{bold}{xlyellow}{category_title}{title_right}{xlorange}│")
        print(f"\033#3                  {xlorange}╰───────────────────────{xlorange}╯")
        print(f"\033#4                  {xlorange}╰───────────────────────{xlorange}╯")

    d.moving_progress = 0
    remembered = 1
    if getattr(setting, "remember_last_inventory_selection", False):
        remembered = getattr(setting, "inventory_last_selections", {}).get(
            game.sel,
            1,
        )
    d.currsel = max(1, min(int(remembered), d.length))
    d.page = (d.currsel - 1) // 10
    d.begin = d.page * 10 + 1
    d.end = d.begin + 9
    d.current = d.begin - 1


    print(f"{x8}",end="")
    portrait_ink = portrait_colors(player, 14)
    print(f"               {x8} ╭───────────────────────────────────────────┬─────────────────────────────────────────────────╮")
    print(f"               {x8} │                                           │                                                 │")
    print(f"{portrait_ink[0]}      ██████   {x8} ├───────────────────────────────────────────┼─────────────────────────────────────────────────┤")
    print(f"{portrait_ink[1]}    ██      ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[2]}    ██ •  • ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[3]}    ██      ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[4]}      ██████   {x8} │                                           │                                                 │")
    print(f"{portrait_ink[5]}        ██  ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[6]}  ██    ██   ██{x8} │                                           │                                                 │")
    print(f"{portrait_ink[7]}    ██  ██  ██ {x8} │                                           │                                                 │")
    print(f"{portrait_ink[8]}      ██████   {x8} │                                           │                                                 │")
    print(f"{portrait_ink[9]}        ██     {x8} │                                           │                                                 │")
    print(f"{portrait_ink[10]}        ██     {x8} │                                           │                                                 │")
    print(f"{portrait_ink[11]}        ██     {x8} │                                           │                                                 │")
    print(f"{portrait_ink[12]}      ██  ██   {x8} │                                           │                                                 │")
    print(f"{portrait_ink[13]}    ██      ██ {x8} ├───────────────────────────────────────────┼─────────────────────────────────────────────────┤")
    print(f"               {x8} │                                           │                                                 │")
    print(f"               {x8} ╰───────────────────────────────────────────┴─────────────────────────────────────────────────╯\033[0m")


    print(f"{reset}\033[16;19H🔱 {bold}{xlorange}{category_title} {xlyellow}{unbold}→ {xlorange}{bold}Page {bold}{d.page + 1} {unbold}{x7}(items: {xf}{bold}{d.length}{x7}{unbold}){reset}")
    print(f"\033[31;19H{xlorange}Move {xlyellow}{bold}{setting.menu_up.upper()}/{setting.menu_down.upper()} {setting.menu_left.upper()}/{setting.menu_right.upper()} {reset}{xlorange}| Upgrade {xlyellow}{bold}U {reset}{xlorange}| Salvage {xlyellow}{bold}⌫{reset}")

    game.preserve_offset = False


    game.comparing = []

    game.is_comparing = False

    item_pager()


def get_specials(name):


    from Scripts.functions import (
        blank, bold, d, draw_box_border, draw_box_text, rainbow, reset, shine, x7, xc, xf,
        xlbrown, xlorange, xlred, xlyellow,
    )


    d.ability_line1 = None
    d.ability_line2 = None
    d.notice = None
    d.notice_text = None
    blank(1,80,8,126)
    from Scripts.encounters import TRAIT_DESCRIPTIONS
    import textwrap
    for trait, description in TRAIT_DESCRIPTIONS.items():
        if name.startswith(trait + " "):
            lines = textwrap.wrap(description, 43)
            d.ability_line1 = lines[0]
            d.ability_line2 = lines[1] if len(lines) > 1 else None
            break
    if name == "Befriend a Shark in 30 Days":
        d.ability_line1 = f"A cute shark will attack after you do!"
        d.ability_line2 = f"He's considered a {rainbow(text='phantom', bold=True, offset=d.offset)} during a battle."
        d.notice = "Phantom"
        d.notice_text = f"Phantom beings can't be killed. They appear {shine(text='invisible', bold=True, offset=d.offset+0.2)} to all enemies."
    elif name == "Krita User Manual":
        d.ability_line1 = f"Hitting an enemy makes it panic about"
        d.ability_line2 = f"color theory → it gets {xlbrown}dizzy{reset} permanently."
        d.notice = "Dizzy"
        d.notice_text = f"Every stack makes the target move 1% slower and take 1% more damage from attacks."
    elif name == "Wand of Galanb III.":
        d.ability_line1 = f"3 pigeons will aid you in battle! Each one"
        d.ability_line2 = f"inflicts 2 turns of {xc}{bold}bleeding{reset} every turn."
        d.notice = "Bleeding"
        from Scripts.Classes.companions import BLEED_PERCENT
        d.notice_text = f"Each stack deals up to {xlred}{bold}{BLEED_PERCENT}%{reset} of the enemy's max HP per turn."


    if d.ability_line1:
        print(f"\033[27;64H› {xf}{d.ability_line1}")
    if d.ability_line2:
        print(f"\033[28;64H  {xf}{d.ability_line2}")
    if d.notice:
        draw_box_border(2,90,8,126,text=f"{d.notice}",text_color=xlyellow,border_color=xlorange,bold=True,align="right")
    if d.notice_text:
        draw_box_text(text=d.notice_text,y1=4,x1=93,y2=6,x2=123)


def inventory_waitkey():

    from Scripts.Tools.modify import open_text_file
    from Scripts.functions import (
        animations_enabled, bind, blank, bold, d, duplicate_inventory_item, format_number,
        game, inv_active_path, supports_comparison, inv_compare_value,
        inv_item_number_marker, load_item, menu_navigation_key, player, read,
        refresh_player_core_stats, remove_inventory_item, required_player_level_for_item,
        reset, save_item, setting, shine, sound, unbold, update, x7, x8, xa, xf, xlorange,
        xlred, xlyellow,
    )


    if not game.preserve_offset:
        d.offset = 0
    else:
        game.preserve_offset = False
    animate_inventory_effects = animations_enabled()
    last_shine = 0

    while True:
        now = time.monotonic()
        if now - last_shine >= 1 / 30:
            last_shine = now
            item = load_item(d.currsel, game.sel)
            ityped = inv_type_icon(item)
            number_marker = inv_item_number_marker(game.sel, d.currsel, item)
            itemcolour, itemcolour_rgb = INVENTORY_RARITY_STYLES.get(
                getattr(item, "rarity", None),
                (xf, (255, 255, 255)),
            )
            if animate_inventory_effects:
                d.offset += 0.012
            print(f"\033[{d.currselrow};20H{bold}{itemcolour}{d.currsel} {unbold}{number_marker} {ityped} {shine(text=item.name,bold=True,offset=d.offset,color=itemcolour_rgb)}",end="",flush=True)
        if animate_inventory_effects:
            timeout = max(0, 1 / 30 - (time.monotonic() - last_shine))
        else:
            timeout = None
        k = key(timeout=timeout, mouse=getattr(setting, "mouse_controls", False), hover=True)
        if isinstance(k, dict):
            event = k.get("event")
            x = k.get("x", -1)
            y = k.get("y", -1)
            if event == "wheel" and 16 <= x < 111 and 17 <= y < 30:
                delta = k.get("delta", 0)
                if delta == 0:
                    continue
                if delta < 0 and d.currsel == d.end and d.currsel < d.length:
                    change_inventory_page(1)
                elif delta > 0 and d.currsel == d.begin and d.page > 0:
                    change_inventory_page(-1)
                    unselect_current()
                    d.currsel = min(d.length, d.end)
                    d.currselrow = 19 + d.currsel - d.begin
                    draw_selected_item()
                else:
                    move_item_selection(-1 if delta > 0 else 1)
                continue
            if event not in ("down", "double") or k.get("button") != "left":
                continue
            if 19 <= x < 60 and 18 <= y < 28:
                target = d.begin + y - 18
                if target > min(d.length, d.end):
                    continue
                if target != d.currsel:
                    unselect_current()
                    d.currsel = target
                    d.currselrow = 19 + target - d.begin
                    draw_selected_item()
                if event == "double":
                    k = "enter"
                else:
                    continue
            elif y == 30:
                hint = (f"Move {setting.menu_up.upper()}/{setting.menu_down.upper()} "
                        f"{setting.menu_left.upper()}/{setting.menu_right.upper()} "
                        "| Upgrade U | Salvage ⌫")
                upgrade_start = 18 + hint.index("Upgrade")
                salvage_start = 18 + hint.index("Salvage")
                if upgrade_start <= x < upgrade_start + len("Upgrade U"):
                    k = "u"
                elif salvage_start <= x < salvage_start + len("Salvage ⌫"):
                    k = "backspace"
                else:
                    continue
            else:
                continue
        if not isinstance(k, str):
            continue
        k = menu_navigation_key(k)
        if k == "up":
            move_item_selection(-1)
        elif k == "down":
            move_item_selection(1)
        elif k == "left":
            change_inventory_page(-1)
        elif k == "right":
            change_inventory_page(1)
        elif k in (bind.back, "esc"):
            if getattr(setting, "remember_last_inventory_selection", False):
                selections = dict(
                    getattr(setting, "inventory_last_selections", {})
                )
                selections[game.sel] = d.currsel
                setting.inventory_last_selections = selections
            game.goto = inventory
            return
        elif k in ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]:

            target = (d.page * 10) + int(k)
            if target <= d.length and target >= d.begin:
                unselect_current()
                d.currsel = target
                d.currselrow = 19 + (d.currsel - d.begin)
                draw_selected_item()

            if k == "0":
                target = (d.page * 10) + 10
                if target <= d.length and target >= d.begin:
                    unselect_current()
                    d.currsel = target
                    d.currselrow = 19 + (d.currsel - d.begin)
                    draw_selected_item()

        elif setting.debug_shortcuts and k.lower() == "e":
            item_path = f"Items/{game.sel}/item{d.currsel}.txt"
            sound("positive7")
            if os.path.exists(item_path):
                open_text_file(item_path)

        elif k.lower() == "enter":
            if time.monotonic() < getattr(d, "inventory_equip_blocked_until", 0):
                continue
            item = load_item(d.currsel, game.sel)
            equipped_path = inv_active_path(game.sel, item)
            if not equipped_path:
                continue
            req_level = required_player_level_for_item(item.level, game.sel)
            if req_level <= player.level:
                current_equipped = str(read(equipped_path, default="none")).strip()
                if current_equipped == str(d.currsel):
                    update(equipped_path, "none")
                else:
                    sound(f"equip_{random.choice(['1','2','3'])}")
                    update(equipped_path, d.currsel)
                refresh_player_core_stats()

                game.preserve_offset = True
                draw_selected_item()
            else:
                blank(31,62, 31,62+48)
                item_label = ITEM_LABELS.get(game.sel, "item")
                print(f"\033[31;63H🚫 {xlred}This {item_label} requires level {bold}{req_level}{reset}{xlorange} (+{req_level-player.level} more){reset}{xlred}!")
                sound("error2")

        elif k.lower() == "l":
            item = load_item(d.currsel, game.sel)
            if getattr(item, "locked", None) is None:
                continue
            if int(getattr(item, "locked", 0)) == 1:
                item.locked = 0
                sound("lock 1")
            else:
                item.locked = 1
                sound("lock 1")

            save_item(item_id=d.currsel, category=game.sel)
            game.preserve_offset = True
            draw_selected_item()
        elif k.lower() == "u":
            if upgrade_selected_item():
                return

        elif setting.debug_shortcuts and k == "ctrl/d":
            if not duplicate_inventory_item(d.currsel, game.sel, d.length):
                sound("error2")
                continue
            d.length += 1
            sound("pop_2")
            game.preserve_offset = True
            game.goto = reload_items
            d.preserved_item_id = d.currsel
            return


        elif setting.debug_shortcuts and k == "ctrl/x":
            if delete_selected_item():
                return
            continue



        elif k == "backspace":
            if delete_selected_item():
                return


        elif k == "space" and supports_comparison(game.sel):


            if len(game.comparing) >= 2:
                game.comparing.clear()
                game.is_comparing = False

            if d.currsel not in game.comparing:
                game.comparing.append(d.currsel)
                blank(31,63, 31,110)
                print(f"\033[31;63H{reset}{xa}✅ Item {bold}added{unbold} to comparison! {x7}({len(game.comparing)}/2){reset}")
                sound("pop_2")


            else:
                game.comparing.remove(d.currsel)
                blank(31,63, 31,110)
                print(f"\033[31;63H{reset}{xlred}❌ Item {bold}removed{unbold} from comparison! {x7}({len(game.comparing)}/2){reset}")
                sound("pop_1")


            if len(game.comparing) == 2:
                game.is_comparing = True
                sound("pop_3")

                game.preserve_offset = True

                try:
                    del item1
                    del item2
                    del item1_value
                    del item2_value
                    del comparison_winner
                    del stat_diff_percentage
                except NameError:
                    pass

                item1 = copy(load_item(game.comparing[0], game.sel))
                item1_value = inv_compare_value(item1, game.sel)
                item2 = copy(load_item(game.comparing[1], game.sel))
                item2_value = inv_compare_value(item2, game.sel)
                if game.sel == 'Weapons':
                    stat_label = 'DMG'
                else:
                    stat_label = 'DEF'


                if item2_value > item1_value:
                    comparison_winner = 2
                elif item2_value < item1_value:
                    comparison_winner = 1
                else:
                    comparison_winner = 0

                if comparison_winner == 2:
                    if item1_value:
                        stat_diff_percentage = round((item2_value - item1_value) / item1_value * 100)
                    else:
                        stat_diff_percentage = 0
                elif comparison_winner == 1:
                    if item2_value:
                        stat_diff_percentage = round((item1_value - item2_value) / item2_value * 100)
                    else:
                        stat_diff_percentage = 0
                else:
                    stat_diff_percentage = 0
                blank(16,63, 16,110)
                blank(18,63, 29,110)
                blank(31,63, 31,110)
                item_label_title = ITEM_LABELS.get(game.sel, "item").title()
                print(f"\033[16;63H{bold}⚖ {xlyellow}{bold} {item_label_title} comparison complete!{reset}")


                item1_tag = ""
                item2_tag = ""
                if comparison_winner == 1:
                    item1_color = xlyellow
                    item2_color = xlorange
                    item1_tag = f"{xf}← {bold}Winner{reset}"
                    winner_name = item1.name
                elif comparison_winner == 2:
                    item1_color = xlorange
                    item2_color = xlyellow
                    item2_tag = f"{xf}← {bold}Winner{reset}"
                    winner_name = item2.name
                else:
                    item1_color = xlorange
                    item2_color = xlorange
                    item1_tag = f"{xf}← {bold}Tie{reset}"
                    item2_tag = f"{xf}← {bold}Tie{reset}"
                item1 = copy(load_item(game.comparing[0], game.sel))
                item1_icon = inv_type_icon(item1)
                print(f"\033[19;63H{reset}{item1_icon} {x7}↑{item1.level} {item1_color}{bold}{item1.name}{unbold} {item1_tag}{reset}")

                item2 = copy(load_item(game.comparing[1], game.sel))
                item2_icon = inv_type_icon(item2)
                print(f"\033[21;63H{reset}{item2_icon} {x7}↑{item2.level} {item2_color}{bold}{item2.name}{unbold} {item2_tag}{reset}")
                print(f"\033[23;61H{reset}{x8}├─────────────────────────────────────────────────┤{reset}")
                item_label = ITEM_LABELS.get(game.sel, "item")
                if game.sel == 'Weapons':
                    stat_caption = setting.weapon_comparison_metric.lower()
                else:
                    stat_caption = 'defense'
                if not comparison_winner == 0:
                    print(f"\033[25;63H{reset}{xlorange}⇝ {xf}Using {item_label} {bold}{xlorange}#{comparison_winner}{reset} will give you {bold}{xlorange}{format_number(stat_diff_percentage)}% more {stat_label}{reset}")
                    print(f"\033[26;63H{reset}{xf}  compared to the other selected {item_label} ({bold}#{3 - comparison_winner}{unbold}).{reset}")
                    if comparison_winner == 1:
                        print(f"\033[28;63H{reset}{xlorange}• {xlyellow}{bold}{round(item1_value)} {reset}vs {bold}{xlorange}{round(item2_value)} {reset}{stat_caption}{reset}")
                    if comparison_winner == 2:
                        print(f"\033[28;63H{reset}{xlorange}• {xlorange}{bold}{round(item1_value)} {reset}vs {bold}{xlyellow}{round(item2_value)} {reset}{stat_caption}{reset}")
                else:
                    print(f"\033[25;63H{reset}{xlorange}⇝ {xf}Both items have the {bold}{xlorange}exact same{reset} {stat_label}!{reset}")
                    print(f"\033[26;63H{reset}{xf}  Check other stats to determine your choice.{reset}")
                    print(f"\033[28;63H{reset}{xlorange}• {bold}{round(item1_value)} {reset}{stat_caption} for both items{reset}")

                print(f"\033[31;63H{reset}{xf}📜 Navigate any way to exit comparison.{reset}")


def unselect_current():
    from Scripts.functions import (
        d, game, inv_item_number_marker, load_item, player, required_player_level_for_item,
        rgb, x7, xlred,
    )


    item = load_item(d.currsel, game.sel)
    if not item:
        return
    ityped = inv_type_icon(item)
    number_marker = inv_item_number_marker(game.sel, d.currsel, item)

    req_level = required_player_level_for_item(item.level, game.sel)
    if req_level <= int(player.level):
        colour = x7
    else:
        colour = xlred
    print(f"\033[{d.currselrow};20H\033[38;5;8m{d.currsel} {number_marker} {ityped} \033[0m{rgb(110, 113, 122)}{item.name} \033[{d.currselrow};56H{colour}↑{item.level}")


def move_item_selection(direction):
    from Scripts.functions import d

    unselect_current()
    d.currsel += direction
    if direction > 0:
        if d.currsel > d.length:
            d.currsel = d.length
        elif d.currsel > d.current:
            d.currsel = d.current
        else:
            d.currselrow += 1
    else:
        if d.currsel < d.begin:
            d.currsel = (d.page * 10) + 1
        elif d.currsel == 0:
            d.currsel = 1
        else:
            d.currselrow -= 1
    draw_selected_item()


def reload_items():
    from Scripts.functions import d


    if d.moving_progress not in (1, 2):
        if getattr(d, 'preserved_item_id', None) is not None:
            d.currsel = d.preserved_item_id
            d.page = (d.currsel - 1) // 10
            d.begin = (d.page * 10) + 1
            d.end = d.begin + 9
            d.preserved_item_id = None
        else:
            d.currsel = (d.page * 10) + 1
    d.current = d.begin - 1

    if d.moving_progress not in (1, 2):
        for r in range(19, 29):
            print(f"\033[{r};20H                                        ")
    item_pager()


def change_inventory_page(direction):
    from Scripts.functions import d


    if direction > 0:
        if d.length <= 10 + (d.page * 10):
            return
    elif d.page < 1:
        return

    d.page += direction
    d.begin += 10 * direction
    d.end += 10 * direction
    d.currsel = (d.page * 10) + 1
    d.current = d.begin - 1
    reload_items()


def item_pager():
    from Scripts.functions import (
        bold, d, game, inv_item_number_marker, load_item, player,
        required_player_level_for_item, reset, rgb, unbold, x7, x8, xf, xlred,
    )

    d.rowdisplay = 18
    d.currselrow = 19 + (d.currsel - d.begin)
    while d.current < min(d.length, d.end):
        d.current += 1
        d.rowdisplay += 1
        item = load_item(d.current, game.sel)
        if not item:
            break

        icon = inv_type_icon(item)
        marker = inv_item_number_marker(game.sel, d.current, item)
        required_level = required_player_level_for_item(item.level, game.sel)
        if required_level <= int(player.level):
            colour = x7
        else:
            colour = xlred
        print(f"\033[{d.rowdisplay};20H{x8}{' ' * 40}{xf}", end="")
        print(f"\033[{d.rowdisplay};20H\033[38;5;8m{bold}{d.current} {unbold}{rgb(110, 113, 122)}{marker} {icon} {rgb(110, 113, 122)}{item.name} {reset}\033[{d.rowdisplay};56H{colour}↑{item.level}")

    draw_selected_item()
    game.goto = inventory_waitkey


def draw_selected_item():

    from Scripts.functions import (
        blank, bold, d, format_fragment_stat, format_number, fragment_stat_color, fragment_stat_icon, game,
        get_actual_atk, get_actual_defense, get_fragment_main_stat_value,
        get_fragment_substats, get_item_max_level, inv_active_path, inv_item_number_marker,
        item_level_display, load_item, move, player, read, required_player_level_for_item,
        reset, rgb, rgback, scale_fragment_stat, shine, unbold, underline, x7, x8, xa, xb, xb0,
        xbb, xd, xf, xlorange, xlred, xlyellow,
    )


    if getattr(d, "weapon_dialog_items", None) is not None:
        items = d.weapon_dialog_items
        items[d.currsel] = copy(load_item(d.currsel, game.sel))
        draw_weapons_menu(items, d.currsel, filtered=bool(getattr(d, "browser_filters", {}).get(game.sel)))
        return

    print(f"\033[23;61H{reset}{x8}│                                                 │{reset}")

    if game.is_comparing:
        game.is_comparing = False
        game.comparing.clear()
    category_title = CATEGORY_TITLES.get(game.sel, str(game.sel))
    print(f"{reset}\033[16;19H🔱 {bold}{xlorange}{category_title} {xlyellow}{unbold}→ {xlorange}{bold}Page {bold}{d.page + 1} {unbold}{x7}(items: {xf}{bold}{d.length}{x7}{unbold}){reset}")

    d.currselrow = 8 + d.currsel - ((d.page - 1) * 10)

    for r in range(18, 30):
        if r != 30:
            print(f"\033[{r};62H                                                ")
    print(f"\033[31;62H                                                ")

    item = load_item(d.currsel, game.sel)
    if not item:
        return

    ityped = inv_type_icon(item)
    type_raw = getattr(item, "type_raw", None)
    if not type_raw or type_raw == 'None':
        type_label = 'None'
    else:
        type_label = str(type_raw).title()
    number_marker = inv_item_number_marker(game.sel, d.currsel, item)


    indicator = "↑"
    req_level = required_player_level_for_item(item.level, game.sel)
    if req_level <= int(player.level):
        colour = x7
    else:
        colour = xlred
    itemcolour, itemcolour_rgb = INVENTORY_RARITY_STYLES.get(
        getattr(item, "rarity", None),
        (xf, (255, 255, 255)),
    )
    req_level = required_player_level_for_item(item.level, game.sel)
    if req_level <= int(player.level):
        colour = x7
    else:
        colour = xlred
    if not game.preserve_offset:
        d.offset = 0
    else:
        game.preserve_offset = False
    print(f"\033[{d.currselrow};20H{bold}{itemcolour}{d.currsel} {unbold}{number_marker} {ityped} {shine(text=item.name, color=itemcolour_rgb,bold=True,offset=d.offset)} {reset}\033[{d.currselrow};56H{colour}{indicator}{item.level}")


    blank(16,63, 16,110)
    blank(18,63, 29,110)


    xpbar = ""
    max_lvl = get_item_max_level(game.sel) or 1
    filled = round((item.level*43)/max_lvl)
    empty = 43-filled

    for i in range(filled):
        xpbar += f"{xbb} "
    for i in range(empty):
        xpbar += f"{rgback(17,45,69)} "

    print(f"[19;63H{xb0}{' ' * 47}{reset}")
    print(f"[20;63H{xb0}  {xpbar}{xb0}  {reset}")
    print(f"[21;63H{xb0}  {xpbar}{xb0}  {reset}")
    print(f"[22;63H{xb0}{' ' * 47}{reset}")
    indicators = ""

    equipped_path = inv_active_path(game.sel, item)
    if equipped_path and str(d.currsel) == str(read(equipped_path)):
        indicators += "✅"

    if str(getattr(item, "locked", 0)) == "1":
        indicators += "🔒"

    req_level = required_player_level_for_item(item.level, game.sel)
    if req_level > int(player.level):
        indicators += f"🚫"

    if d.currsel in game.comparing:
        indicators += f"⚔️"
    if not indicators == "":
        print(f"\033[16;63H{ityped} {bold}{underline}{itemcolour}{item.name}{reset}{x7} ({type_label} → {reset}{indicators}{reset}{x7}){reset}")

    if indicators == "":
        print(f"\033[16;63H{ityped} {bold}{underline}{itemcolour}{item.name}{reset}{x7} ({type_label}){reset}")
    if game.sel == "Weapons":
        item.actual_atk = get_actual_atk()
        print(f"\033[24;66H❇️ {xa}{bold}{format_number(item.actual_atk)}{unbold} ATK")

        atkcrit = compact_number(weapon_crit_damage(item))
        print(f"\033[24;80H✴️ {xlyellow}{bold}{atkcrit}{unbold}% Crit")

        if item.level >= WEAPON_MAX_LEVEL:
            print(
                f"\033[24;94H{xd}✦ Ref. {bold}"
                f"{int(getattr(item, 'refine', 0))}"
                f"/{WEAPON_REFINEMENT_MAX}{reset}"
            )
        else:
            print(
                f"\033[24;94H📶 {xf}Lv {bold}"
                f"{item_level_display(item, game.sel)}{unbold}{x7}"
            )

        if item.ability and item.ability.strip():
            ability = item.ability
        else:
            ability = 'None'
        from Scripts.encounters import TRAIT_DESCRIPTIONS
        import textwrap
        ability_lines = textwrap.wrap(TRAIT_DESCRIPTIONS.get(ability, ability), 43)
        print(f"\033[26;63H🍹 {bold}{xf}Combat ability:{reset}")
        print(f"\033[27;64H› {xf}{ability_lines[0]}")
        if len(ability_lines) > 1:
            print(f"\033[28;64H  {xf}{ability_lines[1]}")
        print(f"\033[31;63H📜{xlorange} {item.description}\033[0m")
    elif game.sel == "Fragments":
        main_value = scale_fragment_stat(
            item.main_stat,
            get_fragment_main_stat_value(item),
            player.level,
        )
        main_display = format_fragment_stat(item.main_stat, main_value, signed=True)
        main_icon = fragment_stat_icon(item.main_stat)
        print(
            f"\033[24;63H{main_icon} {xa}{bold}{main_display}{unbold}"
            f"{reset}{x7}  ↑ Lv {xf}{item_level_display(item, game.sel)}"
            f"{reset}{x7}  ◈ {xlyellow}{item.set_name}{reset}"
        )
        substats = get_fragment_substats(item)
        print(f"\033[26;63H✦ {bold}{xf}Substats:{reset}")
        for index, unlock_level in enumerate((5, 10, 15)):
            row = 27 + index
            if index < len(substats):
                stat_name, value = substats[index]
                effective_value = scale_fragment_stat(stat_name, value, player.level)
                stat_display = format_fragment_stat(
                    stat_name,
                    effective_value,
                    signed=True,
                )
                print(f"\033[{row};64H{rgb(*fragment_stat_color(stat_name))}{bold}◆ {stat_display}{reset}")
            else:
                print(
                    f"\033[{row};64H◇ {x7}Unlocks at Lv {unlock_level}{reset}"
                )
        print(f"\033[31;63H📜{xlorange} {item.description}\033[0m")
    else:
        item.actual_defense = get_actual_defense(item)
        print(f"\033[24;66H🛡️ {xb}{bold}{format_number(item.actual_defense)}{unbold}% DEF")
        print(f"\033[24;94H📶 {xf}Lv {bold}{item_level_display(item, game.sel)}{unbold}{x7}")
        if item.ability and item.ability.strip():
            ability = item.ability
        else:
            ability = 'None'
        from Scripts.encounters import TRAIT_DESCRIPTIONS
        import textwrap
        ability_lines = textwrap.wrap(TRAIT_DESCRIPTIONS.get(ability, ability), 43)
        if item.description and item.description.strip():
            description = item.description
        else:
            description = 'None'
        print(f"\033[26;63H🍹 {bold}{xf}Combat ability:{reset}")
        print(f"\033[27;64H› {xf}{ability_lines[0]}")
        if len(ability_lines) > 1:
            print(f"\033[28;64H  {xf}{ability_lines[1]}")
        print(f"\033[31;63H📜{xlorange} {description}\033[0m")

    get_specials(item.name)
