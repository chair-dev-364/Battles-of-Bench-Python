from Scripts.haptics import slider_tick
from colorsys import hsv_to_rgb, rgb_to_hsv
from math import atan2, cos, hypot, sin, tau
import random
import shutil
import time
from textwrap import wrap

from Scripts.functions import CHARACTER_MAX_LEVEL, FRAGMENT_SLOTS, RGB, WEAPON_REFINEMENT_MAX, weapon_crit_damage
from Scripts.console_input import key
from Scripts.player_colors import (
    BASIC_GRADIENTS, CUSTOM_COLOR, CUSTOM_GRADIENT, DEFAULT_CUSTOM_COLOR, DEFAULT_GRADIENT,
    FIRST_BASIC_GRADIENT, FIRST_GRADIENT, GRADIENT_LEVEL, LAST_COLOR_CHOICE, MAX_GRADIENT_STOPS,
    PALETTE, SPECIAL_GRADIENTS, can_equip_color, color_name, color_rows, color_stops, color_values,
    equipped_choice, pack_color,
)
from Scripts.Screens.character_room import character_room
from Scripts.Screens.living import backed, living, notes
from Scripts.Screens.terminal_frame import render_ansi_title
from Scripts.Settings.tabs import draw_tab_bar, tab_at


CHARACTER_TITLE_ART = (
    '\x1b[0;31m▄\x1b[0;90;41m▄▄▄▄\x1b[0;37m \x1b[0;31m█\x1b[0;37m                             \x1b[0;31m█\x1b[0;37m             \x1b[0m',
    '\x1b[0;31m█\x1b[0;37m     \x1b[0;31m█\x1b[0;90;41m▄▄▄\x1b[0;31m▄\x1b[0;37m  \x1b[0;31m▄\x1b[0;90;41m▄▄\x1b[0;31m▄\x1b[0;37m \x1b[0;31m█▄\x1b[0;90;41m▄▄\x1b[0;31m▄\x1b[0;37m  \x1b[0;31m▄\x1b[0;90;41m▄▄\x1b[0;31m▄\x1b[0;37m \x1b[0;31m▄\x1b[0;90;41m▄▄▄\x1b[0;37m \x1b[0;90;41m▄\x1b[0;31m█\x1b[0;90;41m▄\x1b[0;37m \x1b[0;31m▄\x1b[0;90;41m▄▄▄\x1b[0;31m▄\x1b[0;37m \x1b[0;31m█▄\x1b[0;90;41m▄▄\x1b[0;31m▄\x1b[0m',
    '\x1b[0;37;41m▒\x1b[0;37m     \x1b[0;37;41m▒\x1b[0;37m   \x1b[0;37;41m▒\x1b[0;37m \x1b[0;37;41m▒\x1b[0;90m▀\x1b[0;37m \x1b[0;31m▄\x1b[0;37;41m▒\x1b[0;37m \x1b[0;37;41m▒\x1b[0;90m▀\x1b[0;37m  \x1b[0;90m▀\x1b[0;37m \x1b[0;37;41m▒\x1b[0;90m▀\x1b[0;37m \x1b[0;31m▄\x1b[0;37;41m▒\x1b[0;37m \x1b[0;37;41m▒\x1b[0;90m▀\x1b[0;37m    \x1b[0;37;41m▒\x1b[0;37m  \x1b[0;37;41m▒\x1b[0;90;41m▄▄▄▄\x1b[0;37m \x1b[0;37;41m▒\x1b[0;90m▀\x1b[0;37m  \x1b[0;90m▀\x1b[0m',
    '\x1b[0;90m▀\x1b[0;90;47m▄▄▄▄\x1b[0;37m \x1b[0;90;47m▄\x1b[0;37m   \x1b[0;90;47m▄\x1b[0;37m \x1b[0;90m▀\x1b[0;90;47m▄▄\x1b[0;90m▀\x1b[0;90;47m▄\x1b[0;37m \x1b[0;90;47m▄\x1b[0;37m     \x1b[0;90m▀\x1b[0;90;47m▄▄\x1b[0;90m▀\x1b[0;90;47m▄\x1b[0;37m \x1b[0;90m▀\x1b[0;90;47m▄▄▄\x1b[0;37m  \x1b[0;90m▀\x1b[0;90;47m▄\x1b[0;37m \x1b[0;90m▀\x1b[0;90;47m▄▄▄▄\x1b[0;37m \x1b[0;90;47m▄\x1b[0;37m    \x1b[0m',
)


def draw_character_title():
    if notes() is not None:
        return
    columns = shutil.get_terminal_size(fallback=(126, 36)).columns
    print(render_ansi_title(CHARACTER_TITLE_ART, 3, columns, (170, 177, 187)),
          end="", flush=True)


def character_navigation_shines():
    from Scripts import functions

    setting = getattr(functions, "setting", None)
    return getattr(setting, "text_shine", False) and functions.animations_enabled()


def draw_character_navigation(active, pointer=(0, 0), *, active_only=False):
    from Scripts.functions import bold, reset, rgb, shine, x7, xa, xe, xf, xlyellow
    from Scripts.Screens.terminal_frame import fit_text, terminal_frame
    entries = (("📊", "Attributes"), ("⚔️", "Equipment & fragments"),
               ("🪖", "Class"), ("🎨", "Player color"),
               ("🔢", "Lifetime stats"))
    animate = character_navigation_shines()
    with terminal_frame():
        for index, (icon, label) in enumerate(entries, 1):
            row = 25 + index * 2
            selected = index == active
            if active_only and not selected:
                continue
            if selected:
                symbol = '✅'
                key_color = rgb(197, 229, 200)
                label_text = shine(label, offset=time.monotonic() * 0.65, start_color=(70, 198, 107),
                                   color=(157, 247, 175)) if animate else xa + label
            else:
                symbol = icon
                hovered = pointer_in(pointer, row, 3, 38, 2)
                key_color = rgb(255, 218, 133) if hovered else xlyellow
                label_text = (rgb(247, 241, 181) if hovered else xe) + label
            content = f"{xf}  {symbol} {key_color}{bold}[{index}]{reset} {xf}– {label_text}{reset}"
            print(f"\033[{row};3H{x7}│{fit_text(content, 36)}{x7}│{reset}", end="")


def read_character_key(active, *, reader=None, on_idle=None):
    from Scripts.functions import setting

    reader = reader or key
    animate = character_navigation_shines()
    animate_portrait = animate and on_idle is not None
    while True:
        timeout = 1 / 60 if animate_portrait else 0.05 if animate else None
        event = reader(timeout=timeout, mouse=getattr(setting, "mouse_controls", False), hover=True)
        if event != "TIMEOUT":
            return event
        if animate_portrait:
            animate_portrait = on_idle()
        if animate:
            draw_character_navigation(active, active_only=True)


def character_tab_input(event, active):
    if isinstance(event, str):
        return event.lower()
    if not isinstance(event, dict):
        return None
    x, y = event.get("x", -1), event.get("y", -1)
    if not 2 <= x < 40:
        return None
    if event.get("event") == "down" and event.get("button") == "left" and 26 <= y < 36:
        return str((y - 26) // 2 + 1)
    if event.get("event") == "wheel" and 25 <= y < 36:
        delta = event.get("delta", 0)
        if delta:
            return str(max(1, min(5, active + (-1 if delta > 0 else 1))))
    return None


def navigate_character_tab(pressed, active):
    from Scripts.Screens.house import house
    from Scripts.functions import bind, d, game, sound

    if pressed in (bind.back.lower(), "esc"):
        if active in (2, 3):
            sound("map_switch3")
        game.goto = house
        return True
    if pressed in ("1", "2", "3", "4", "5") and int(pressed) != active:
        target = int(pressed)
        d.character_view = target
        sound("map_switch2" if target > active else "map_switch3")
        game.goto = character
        return True
    return False


def wait_for_character_tab(active):
    while True:
        event = read_character_key(active)
        if isinstance(event, dict) and event.get("event") == "move":
            draw_character_navigation(active, character_pointer(event))
        if navigate_character_tab(character_tab_input(event, active), active):
            return


def character_exp_progress(level, xp, xp_needed, bar_length=30):
    # no xp bar after reaching max level
    if int(level) >= CHARACTER_MAX_LEVEL:
        return None
    if xp_needed <= 0:
        return 0, 0
    percent = min(100, max(0, round((xp / xp_needed) * 100)))
    filled = min(bar_length, max(0, (xp * bar_length) // xp_needed))
    return percent, filled


def character():
    from Scripts.functions import d

    if d.character_view != 1 or d.frombattle:
        return _character()
    with living(character_room, page=1):
        return _character()


def _character():
    from Scripts.Screens.battle_screen import battle_preparation
    from Scripts.Screens.house import house
    from Scripts.functions import (
        armor, background_blocks, bind, bold, char_round, cls, d, format_number, game, head,
        item, item_level_display, load_binds, load_item, player, read,
        refresh_player_core_stats, reset, rgb, rgback, sound, visible_len, x2, x3, x4, x5, x6,
        x7, x8, x9, xa, xb, xb0, xba, xc, xd, xe, xf, xlorange, xlred, xlyellow,
    )


    player.load()
    load_binds()
    load_item(0)
    cls()
    player.color = rgb(*color_values(player))

    core_stats = refresh_player_core_stats(reload_equipment=False)
    basehp = core_stats["base_hp"]
    baseatk = core_stats["base_atk"]
    basedef = core_stats["base_def"]

    atksymbol1=f"    {x6}██████{xlyellow}"
    atksymbol2=f"  {x6}██{xlyellow}██{xe}██{xlyellow}██{x6}██{xlyellow}"
    atksymbol3=f"{x6}██{xlyellow}██████{xe}██{xlyellow}██{x6}██{xlyellow}"
    atksymbol4=f"{x6}██{xlyellow}{xe}██████████{xlyellow}{x6}██{xlyellow}"
    atksymbol5=f"{x6}██{xlyellow}██████{xe}██{xlyellow}██{x6}██{xlyellow}"
    atksymbol6=f"  {x6}██{xlyellow}██{xe}██{xlyellow}██{x6}██{xlyellow}"
    atksymbol7=f"    {x6}██████{xlyellow}"

    defsymbol1=f"{x3}██████████████        "
    defsymbol2=f"{x3}██{xb}██████████{x3}██"
    defsymbol3=f"{x3}██{xb}██████████{x3}██"
    defsymbol4=f"{x3} ██{xb}████████{x3}██ "
    defsymbol5=f" {x3} ██{xb}██████{x3}██  "
    defsymbol6=f"   {x3} ██{xb}██{x3}██    "
    defsymbol7=f"      {x3}██              "


    hpsymbol1=f"  {x4}██{x4}██  {x4}██{x4}██"
    hpsymbol2=f"{x4}██{xc}██{xc}██{x4}██{xc}██{xc}██{x4}██"
    hpsymbol3=f"{x4}██{xc}████{xc}██{xc}██{xc}██{x4}██"
    hpsymbol4=f"{x4}██{xc}██████████{x4}██  "
    hpsymbol5=f"  {x4}██{xc}██████{x4}██    "
    hpsymbol6=f"   {x4} ██{xc}██{x4}██      "
    hpsymbol7=f"      {x4}██  "

    lvsymbol1=f"{RGB}195;255;253m  {RGB}192;253;248m  {RGB}190;251;242m  {RGB}189;249;237m  {RGB}187;247;231m  {RGB}186;245;225m  {RGB}186;243;219m██"
    lvsymbol2=f"{RGB}195;255;253m  {RGB}192;253;248m  {RGB}190;251;242m  {RGB}189;249;237m  {RGB}187;247;231m  {RGB}186;245;225m██{RGB}186;243;219m██"
    lvsymbol3=f"{RGB}195;255;253m  {RGB}192;253;248m  {RGB}190;251;242m  {RGB}189;249;237m  {RGB}187;247;231m██{RGB}186;245;225m██{RGB}186;243;219m██"
    lvsymbol4=f"{RGB}195;255;253m  {RGB}192;253;248m  {RGB}190;251;242m  {RGB}189;249;237m██{RGB}187;247;231m██{RGB}186;245;225m██{RGB}186;243;219m██"
    lvsymbol5=f"{RGB}195;255;253m  {RGB}192;253;248m  {RGB}190;251;242m██{RGB}189;249;237m██{RGB}187;247;231m██{RGB}186;245;225m██{RGB}186;243;219m██"
    lvsymbol6=f"{RGB}195;255;253m  {RGB}192;253;248m██{RGB}190;251;242m██{RGB}189;249;237m██{RGB}187;247;231m██{RGB}186;245;225m██{RGB}186;243;219m██"
    lvsymbol7=f"{RGB}195;255;253m██{RGB}192;253;248m██{RGB}190;251;242m██{RGB}189;249;237m██{RGB}187;247;231m██{RGB}186;245;225m██{RGB}186;243;219m██"
    abilityatk=0
    abilitydef=0
    abilityhp=0
    totaldmg = core_stats["total_dmg"]
    totalcritdmg=round(totaldmg*(1+player.crit_damage/100))
    critrate = max(0, min(100, player.crit_rate))
    expected = round(totaldmg * (1 + (critrate / 100) * (player.crit_damage / 100)))
    number = 1
    totaldef = core_stats["total_def"]
    totalhp = core_stats["total_hp"]
    # ===== inputs =====
    EXP = player.xp
    EXP_NEEDED = player.xpneeded

    # ===== config =====
    BAR_LENGTH = 30
    player_values = color_values(player)
    player_bar = rgback(*player_values)
    FILLED_SEG = f"{player_bar} "
    EMPTY_SEG = f"{rgback(*(round(value * .22) for value in player_values))} "

    # ===== calculate filled segments =====
    if EXP_NEEDED > 0:
        FILLED = (EXP * BAR_LENGTH) // EXP_NEEDED
    else:
        FILLED = 0

    if FILLED > BAR_LENGTH:
        FILLED = BAR_LENGTH
    if FILLED < 0:
        FILLED = 0

    # ===== build bar =====
    EXP_BAR = ""

    for i in range(1, BAR_LENGTH + 1):
        if i <= FILLED:
            EXP_BAR += FILLED_SEG
        else:
            EXP_BAR += EMPTY_SEG


    # life steal
    # base life steal is 0
    base_life_steal = 0
    # for every 10 levels in weapon, +0.05% life steal
    weapon_life_steal = (getattr(item, "level", 0) // 10) * 0.05
    # weapon life steal multiplier based on rarity of weapon
    rarity_multiplier = {
        "08": 1.0, # common
        "02": 1.5, # uncommon
        "03": 2.0, # rare
        "0d": 2.5, # epic
        "0e": 3.0, # legendary
        "0f": 3.5,
    }
    weapon_life_steal *= rarity_multiplier.get(getattr(item, "rarity", "08"), 1.0)
    # round it to at most one decimal place
    weapon_life_steal = round(weapon_life_steal, 1)
    # if weapon substat, add the same
    if getattr(item, "substat", None) == "Life Steal":
        weapon_life_steal += item.substat_value    
    # if any bonuses:
    bonus_life_steal = 0
    player.life_steal = base_life_steal + weapon_life_steal + bonus_life_steal


    # make total atk, def and hp actually global
    player.total_dmg = totaldmg
    player.total_def = totaldef
    player.total_hp = totalhp

    # if "from battle" is defined, jump straight to battle (easier loading; no need to write a separate battle loading function)
    if d.frombattle == True:
        game.goto = battle_preparation
        return

    # comes the insane part: page switching!
    if d.character_view == 1:
        pass # attributes
    elif d.character_view == 2:
        game.goto = character2
        return # equipment
    elif d.character_view == 3:
        game.goto = character3
        return # skills & classes
    elif d.character_view == 4:
        game.goto = personalization_screen
        return
    elif d.character_view == 5:
        game.goto = character5
        return

    draw_character_title()
    draw_character_sidebar(1, color_rows(color_stops(player), len(PORTRAIT)))
    # The scene draws the emblems itself.
    block = " " if notes() is not None else "█"
    print(background_blocks(f"""
[28;45H{defsymbol1}
[29;45H{defsymbol2}
[30;45H{defsymbol3}
[31;45H{defsymbol4}
[32;45H{defsymbol5}
[33;45H{defsymbol6}
[34;45H{defsymbol7}
[28;86H{hpsymbol1}
[29;86H{hpsymbol2}
[30;86H{hpsymbol3}
[31;86H{hpsymbol4}
[32;86H{hpsymbol5}
[33;86H{hpsymbol6}
[34;86H{hpsymbol7}
[10;45H{atksymbol1}
[11;45H{atksymbol2}
[12;45H{atksymbol3}
[13;45H{atksymbol4}
[14;45H{atksymbol5}
[15;45H{atksymbol6}
[16;45H{atksymbol7}
[10;86H{lvsymbol1}
[11;86H{lvsymbol2}
[12;86H{lvsymbol3}
[13;86H{lvsymbol4}
[14;86H{lvsymbol5}
[15;86H{lvsymbol6}
[16;86H{lvsymbol7}
[11;60H{reset}☺ 
[11;62H{RGB}255;219;187mBase ATK{x8}------{xlyellow}{bold}{char_round(baseatk)}{reset}
[12;60H{reset}† 
[12;62H{RGB}255;219;187mWeapon{x8}--------{xlyellow}{bold}{char_round(core_stats["weapon_atk"])}{reset}
[13;60H{reset}✸ 
[13;62H{RGB}255;219;187mCrit Rate{x8}-----{xlyellow}{bold}{char_round(player.crit_rate)}%{reset}
[14;60H{reset}※ 
[14;62H{RGB}255;219;187mCrit DMG{x8}------{xlyellow}{bold}{char_round(player.crit_damage)}%{reset}
[15;60H{reset}⟐ 
[15;62H{RGB}255;219;187mSpeed{x8}---------{xlyellow}{bold}{char_round(player.speed)}{reset}
[16;60H{reset}+
[16;62H{RGB}255;219;187mBonus ATK{x8}-----{xlyellow}{bold}{char_round(player.bonus_atk + abilityatk)}{reset}
[18;44H{reset}{RGB}255;219;187m⇝{xf} 
[13;101H{reset}⌬ 
[13;103H{RGB}186;243;219mSkill Lv.{x8}-----{xa}{bold}{player.skill_skill}/10{reset}
[14;101H{reset}⇋ 
[14;103H{RGB}186;243;219mWeapon Lv.{x8}----{xa}{bold}{item_level_display(item, "Weapons")}{reset}{RGB}186;243;219m{reset}
[21;86H{reset}{RGB}186;243;219m⇝{xf} 
[21;88HHigher levels provide upgrades to {reset}
[22;86H{reset}{RGB}255;219;187m {xf} 
[22;88Hhealth, defence and power. Moreover{reset}
[23;86H{reset}{RGB}255;219;187m {xf} 
[23;88Hthey also unlock skill tree items.{reset}
[21;44H{reset}{RGB}255;219;187m•{xf} 
[21;46HDamage every normal hit: {RGB}255;219;187m{bold}{char_round(totaldmg)}{reset}

[29;60H{reset}◇ 
[29;62H{RGB}173;216;225mBase DEF{x8}------{xb}{bold}{char_round(basedef)}{reset}
[30;60H{reset}∆ 
[30;62H{RGB}173;216;225mArmour DEF{x8}----{xb}{bold}{char_round(core_stats["armor_def"])}{reset}
[31;60H{reset}⦿ 
[31;62H{RGB}173;216;225mHelmet DEF{x8}----{xb}{bold}{char_round(core_stats["helmet_def"])}{reset}
[32;60H{reset}★ 
[32;62H{RGB}173;216;225mFragment DEF{x8}--{xb}{bold}{char_round(abilitydef + player.bonus_def)} pp{reset}
[33;60H{reset}⊗ 
[33;62H{RGB}173;216;225mEffective DEF{x8}-{xb}{bold}{char_round(totaldef)}%{reset}
[29;101H{reset}♥ 
[29;103H{RGB}255;203;204mBase HP{x8}---------{xlred}{bold}{char_round(basehp)}{reset}
[30;101H{reset}♡ 
[30;103H{RGB}255;203;204mBonus HP{x8}--------{xlred}{bold}{char_round(abilityhp + player.bonus_hp)}{reset}
[31;101H{reset}⬣ 
[31;103H{RGB}255;203;204mHealing received{xlred}{bold}×{player.healing_received_multiplier:g}{reset}
[32;101H{reset}↺ 
[32;103H{RGB}255;203;204mHit (fragments){x8}-{xlred}{bold}×{player.damage_taken_multiplier:g}{reset}
[33;101H{reset}⸕ 
[33;103H{RGB}255;203;204mLife Steal{x8}------{xlred}{bold}{char_round(round(player.life_steal,1))}%{reset}
[36;3H{x7}╰────────────────────────────────────╯{reset}
""".replace("█", block)).strip().replace("\n", ""),end="",flush=True)
    print(f"""
[18;46HCritical hit chance: {RGB}255;219;187m{bold}{char_round(critrate)}%{reset}
[19;46HCritical damage bonus: {RGB}255;219;187m{bold}+{char_round(player.crit_damage)}%{reset}
[22;44H{reset}{RGB}255;219;187m•{xf}
[22;46HDamage every critical hit: {RGB}255;219;187m{bold}{char_round(totalcritdmg)}{reset}
[23;44H{reset}{RGB}255;219;187m•{xf}
[23;46HExpected average damage: {RGB}255;219;187m{bold}{char_round(expected)}{reset}
""".strip().replace("\n", ""), end="", flush=True)
    print(f"[12;101H{reset}✧ [12;103H{RGB}186;243;219mLevel{x8}---------{xa}{bold}{player.level}{reset}{RGB}186;243;219m/100{reset}")
    EXP = player.xp
    EXP_NEEDED = player.xpneeded

    BAR_LENGTH = 30
    player_values = color_values(player)
    player_bar = rgback(*player_values)
    FILLED_SEG = f"{player_bar} "
    EMPTY_SEG = f"{rgback(*(round(value * .22) for value in player_values))} "

    exp_progress = character_exp_progress(
        player.level,
        EXP,
        EXP_NEEDED,
        BAR_LENGTH,
    )
    if exp_progress is None:
        print(f"\033[18;86H{reset}{rgb(186,243,219)}✦ \033[18;88H{bold}MAX LEVEL{reset}")
        print(f"\033[19;88H{reset}{x7}Level cap reached.{reset}")
    else:
        percent, FILLED = exp_progress
        percentage = f"{percent}%"
        EXP_BAR = "".join(
            (player_bar if index < FILLED else rgback(*(round(value * .22) for value in player_values)))
            + xf + bold + (percentage[index] if index < len(percentage) else " ")
            for index in range(BAR_LENGTH)
        )
        print(f"\033[18;86H{reset}{rgb(186,243,219)}✚{xf}\033[18;88H{bold}EXP: {EXP_BAR}{reset} ", end="")
        print(f"\033[19;93H{reset}{x7}{rgb(186,243,219)}↑ {bold}{format_number(EXP)}/{format_number(EXP_NEEDED)} {reset}XP to get level {player.level+1}{reset} ")
    draw_attribute_summary(item.type, totaldmg, totaldef, totalhp)
    del hpsymbol1,hpsymbol2,hpsymbol3,hpsymbol4,hpsymbol5,hpsymbol6,hpsymbol7, atksymbol1,atksymbol2,atksymbol3,atksymbol4,atksymbol5,atksymbol6,atksymbol7,defsymbol1,defsymbol2,defsymbol3,defsymbol4,defsymbol5,defsymbol6,defsymbol7,lvsymbol1,lvsymbol2,lvsymbol3,lvsymbol4,lvsymbol5,lvsymbol6,lvsymbol7
    from Scripts.Screens.character_gear_screen import wait_for_attributes

    wait_for_attributes()


def draw_attribute_summary(weapon_icon, attack, defense, health):
    from Scripts.functions import bold, char_round, reset, x3, x8, xc, xb, xe, xlred, xlyellow

    stats = (
        (weapon_icon, "Attack", char_round(round(attack)), xlyellow, xe),
        ("🛡️", "Defence", f"{char_round(round(defense, 1))}%", x3, xb),
        ("❤️", "Health", char_round(round(health)), xc, xlred),
    )
    for row, (icon, label, value, ink, value_ink) in enumerate(stats, start=15):
        # Position the words independently of the terminal's emoji width.
        character_text(row, 20, icon or "", 2)
        character_text(row, 22, " ", 1)
        dots = "." * (11 - len(label))
        character_text(row, 23, f"{ink}{label}{x8}{dots}{bold}{value_ink}{value}{reset}", 17)


SET_COLORS = {
    "Warrior": (255, 219, 187),
    "Guardian": (173, 216, 225),
    "Assassin": (217, 173, 240),
    "Titan": (255, 203, 204),
}
SET_BONUS_ROW = 10
SET_BONUS_STRIDE = 3


def equipment_number(value):
    from decimal import Decimal, ROUND_CEILING, InvalidOperation
    try:
        number = Decimal(str(round(float(value), 10))).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
        if number % 1:
            return format(number, 'f').rstrip('0').rstrip('.')
        else:
            return str(int(number))
    except (InvalidOperation, ValueError, TypeError):
        return "0"


def equipment_excerpt(text, width):
    from Scripts.Screens.terminal_frame import cell_width
    text = " ".join(str(text or "None").split())
    if sum(cell_width(char) for char in text) <= width:
        return text
    result = ""
    for char in text:
        if sum(cell_width(c) for c in result + char) > width - 3:
            break
        result += char
    return result.rstrip() + "..."


def draw_equipment_panels(focus=None, hovered=None):
    from Scripts.functions import (
        armor, head, item, effective_weapon_base, FRAGMENT_EQUIPPED_OBJECTS, FRAGMENT_SETS, bold, reset, rgb, x7, x8, xa, xb, xf,
        xlred, xlyellow, format_fragment_set_effect, player, scale_fragment_bonus,
    )
    from Scripts.character_equipment import fragment_set_counts
    from Scripts.Screens.inventory_screen import inv_type_icon
    from Scripts.Screens.terminal_frame import cell_width, fit_text, terminal_frame
    from Scripts.encounters import TRAIT_DESCRIPTIONS
    colors = (rgb(255, 219, 187), rgb(173, 216, 225), rgb(255, 203, 204), rgb(186, 243, 219))
    rarity_names = {"08": "Common", "02": "Rare", "03": "Special", "0d": "Legendary", "0e": "Divine", "0f": "Ultra-divine",
                    "07": "Special", "0b": "Rare", "0c": "Special"}




    equipment_panels = [
        [item, 8, 25, 42, 41, colors[0], "Weapon", True],
        [head, 26, 36, 42, 41, colors[1], "Helmet", False],
        [armor, 26, 36, 84, 43, colors[2], "Armor", False],
        [None, 8, 25, 84, 43, colors[3], "🧩 Set bonuses", False],
    ]
    with terminal_frame():
        for obj, top, bottom, col, width, color, fallback, weapon in equipment_panels:
            slot = "Fragment sets" if obj is None else fallback
            focused = slot == focus
            edge = xf if slot == hovered else color
            name = getattr(obj, "name", None)
            if obj is None:
                title = fallback
            else:
                title = f"{inv_type_icon(obj) or '◇'} {name or fallback}"
            title = equipment_excerpt(("› " if focused else "") + title, width - 6)
            draw_character_panel(col, width, lambda _row: edge, title=title, title_ink=color,
                                 top=top, bottom=bottom, bold_title=False, title_inset=0)
            if obj is None:
                continue
            inner = width - 4
            if not name:
                print(f"\x1b[{top + 2};{col + 2}H{fit_text(x7 + 'No item equipped', inner)}{reset}", end='')
                continue
            rarity = rarity_names.get(getattr(obj, "rarity", ""), "Common")
            data_rows = [[top + 2, "☆ Rarity", rarity]]
            if weapon:
                stats = [("⇲ Base ATK", equipment_number(effective_weapon_base(obj))),
                         ("𐫰 Crit DMG", equipment_number(weapon_crit_damage(obj)) + "%"),
                         ("🟃 Substat", equipment_number(getattr(obj, "substat_value", 0)) + " " + str(getattr(obj, "substat", "None"))),
                         ("⌬ Level", str(getattr(obj, "level", 0))),
                         ("♆ Growth", equipment_number(100 * float(getattr(obj, "level_power", 0))) + "%"),
                         ("♅ Refinement", f"{getattr(obj, 'refine', 0)}/{WEAPON_REFINEMENT_MAX}")]
                rows = (top + 5, top + 6, top + 7, top + 9, top + 10, top + 11)
            else:
                stats = [("◇ Base DEF", equipment_number(getattr(obj, "defense", 0))),
                         ("⌬ Level", str(getattr(obj, "level", 0))),
                         ("♆ Growth", equipment_number(100 * float(getattr(obj, "level_power", 0))) + "%")]
                rows = (top + 4, top + 5, top + 6)
            for row, (label, value) in zip(rows, stats):
                data_rows.append([row, label, value])
            data_col = col + 3
            data_width = inner - 1
            data_color = color
            for data_row, label, value in data_rows:
                label_width = sum((cell_width(char) for char in label))
                value_column = 18
                value = equipment_excerpt(value, data_width - value_column)
                dots = '.' * max(2, value_column - label_width)
                value_color = {colors[0]: xlyellow, colors[1]: xb, colors[2]: xlred, colors[3]: xa}.get(data_color, x7)
                print(f'\x1b[{data_row};{data_col}H{fit_text(data_color + label + x8 + dots + value_color + bold + value + reset, data_width)}{reset}', end='')
            ability = str(getattr(obj, "ability", "None") or "None")
            ability = TRAIT_DESCRIPTIONS.get(ability, ability)
            import textwrap
            if weapon:
                ability_row = top + 13
            else:
                ability_row = top + 8
            from Scripts.awakening import effect_of
            awake = effect_of(obj) if weapon else None
            if awake is not None:
                ability += f" {awake.icon} {awake.name}: {awake.text}"
            text = "Ability: " + ability
            wrapped = textwrap.wrap(text, width=inner, break_long_words=True, break_on_hyphens=False) or ["Ability: None"]
            available = bottom - ability_row
            if len(wrapped) > available:
                wrapped = wrapped[:available]
                wrapped[-1] = equipment_excerpt(wrapped[-1] + " ...", inner)
            for offset, part in enumerate(wrapped):
                if offset == 0:
                    styled = bold + 'Ability:' + reset + xf + part[len('Ability:'):]
                else:
                    styled = xf + part
                print(f'\x1b[{ability_row + offset};{col + 2}H{fit_text(xf + styled + reset, inner)}{reset}', end='')

        for index, (name, count) in enumerate(fragment_set_counts(FRAGMENT_EQUIPPED_OBJECTS)):
            row = SET_BONUS_ROW + index * SET_BONUS_STRIDE
            set_ink = rgb(*SET_COLORS[name])
            count_ink = colors[3] if count else x7
            character_text(row, 86, f"{set_ink}◇ {bold}{name}{reset}  {x8}·  {count_ink}{count}/3 equipped", 38)
            for offset, pieces in enumerate((2, 3), start=1):
                effects = FRAGMENT_SETS[name][pieces]
                description = ", ".join(format_fragment_set_effect(key, scale_fragment_bonus(key, value, player.level))
                                        for key, value in effects.items())
                unlocked = count >= pieces
                marker = "✓" if unlocked else "○"
                ink = colors[3] if unlocked else x7
                value_ink = colors[3] if unlocked else set_ink
                character_text(row + offset, 87,
                               f"{ink}{marker} {pieces} pieces{x8}{'·' * 6} {value_ink}{description}", 37)
        button_ink = colors[3] if focus == "Fragment sets" else rgb(151, 199, 177)
        action = fit_text(f"{button_ink}[G] {xf}Browse matching fragments", 34)
        button_edge = xf if hovered == "Fragment sets" else button_ink
        draw_character_card(22, 86, 38, button_edge, action)


@backed(character_room, page=2)
def character2():
    from Scripts.Screens.character_gear_screen import equipment_management

    draw_character_title()
    equipment_management()


@backed(character_room, page=3)
def character3():
    from Scripts.Screens.class_screen import class_page

    class_page()


PORTRAIT = (
    "   ██████", " ██      ██", " ██ •  • ██", " ██      ██",
    "   ██████", "     ██", "     ██    ██", "     ██  ██",
    "  ███████", "██   ██", "     ██", "     ██",
    "   ██  ██", " ██      ██",
)

COLOR_OPTIONS = (
    (1, "Automatic"),
    *((level, name) for level, name, _ in PALETTE),
    (CHARACTER_MAX_LEVEL, "Custom RGB"),
    *((GRADIENT_LEVEL, name) for name, _ in SPECIAL_GRADIENTS),
    (GRADIENT_LEVEL, "Custom gradient"),
    *((GRADIENT_LEVEL, name) for name, _ in BASIC_GRADIENTS),
    (GRADIENT_LEVEL, "Gradients"),
)

OPEN_GRADIENTS = LAST_COLOR_CHOICE + 1
PALETTE_BACK = (9, 109, 15)
PALETTE_COLUMNS = 4
PALETTE_ROW = 12
PALETTE_COL = 44
PALETTE_STRIDE = 20
SWATCH_WIDTH = 19
RGB_TABS = ("≡ Sliders", "◉ Color wheel")
RGB_TAB_COLOR = (139, 202, 248)
RGB_TAB_ROW = 9
RGB_TAB_COL = 59
RGB_TAB_WIDTH = 24
RGB_SLIDER_ROW = 15
RGB_SLIDER_COL = 44
RGB_SLIDER_WIDTH = 80
RGB_TRACK_HEIGHT = 3
RGB_SLIDER_STRIDE = RGB_TRACK_HEIGHT + 1
RGB_TRACK_COL = RGB_SLIDER_COL + 10
RGB_TRACK_WIDTH = RGB_SLIDER_WIDTH - 17
RGB_ACTION_ROW = 29
RGB_CANCEL_COL, RGB_CANCEL_WIDTH = 53, 20
RGB_EQUIP_COL, RGB_EQUIP_WIDTH = 75, 40
COLOR_WHEEL_ROW = 15
COLOR_WHEEL_COL = 58
COLOR_WHEEL_RADIUS = 12
WHEEL_PREVIEW_COL = 84
WHEEL_PREVIEW_WIDTH = 40
BRIGHTNESS_ROW = 22
BRIGHTNESS_COL = WHEEL_PREVIEW_COL + 13
BRIGHTNESS_STEPS = 20
GRADIENT_STOP_ROW = 12
GRADIENT_STOP_WIDTH = 12
GRADIENT_STOP_STRIDE = 13
GRADIENT_ACTION_ROW = RGB_TAB_ROW
GRADIENT_ADD_COL, GRADIENT_ADD_WIDTH = 44, 14
GRADIENT_DELETE_COL, GRADIENT_DELETE_WIDTH = 110, 14
COLOR_EQUIP_SOUNDS = ("equip_1", "equip_2", "equip_3")
COLOR_TOO_DARK = "Color too dark to be applied!"
PORTRAIT_SHINE_DURATION = 0.32
COLOR_SLIDER_SOUND_COOLDOWN = 0.065


def draw_character_portrait(colors, *, inset=1, shine_progress=None, shine_from=None):
    from Scripts.functions import rgb, shine

    told = notes()
    if told is not None:
        # The scene draws the hero itself.
        told.update(hero=tuple(tuple(color) for color in colors), center=inset > 1)
        return
    width = max(map(len, PORTRAIT))
    for row, (line, values) in enumerate(zip(PORTRAIT, colors), start=10):
        if shine_progress is None:
            line = rgb(*values) + line
        elif shine_from is not None:
            line = shine(line.ljust(width), offset=0.20 + 0.80 * shine_progress,
                         start_color=shine_from[row - 10], color=values, fade_out=True, smooth=True, speed=1.0)
        else:
            line = shine(line.ljust(width), offset=0.15 + 0.60 * shine_progress,
                         start_color=values, color=(255, 255, 255), smooth=True, speed=1.0)
        character_text(row, 4 + inset, line, width)


def draw_character_sidebar(active, colors, *, center_portrait=False, pointer=(0, 0),
                           shine_progress=None, shine_from=None):
    from Scripts.functions import reset, x7, xf
    from Scripts.Screens.terminal_frame import terminal_frame

    inset = (36 - max(map(len, PORTRAIT))) // 2 if center_portrait else 1
    with terminal_frame():
        print(f"\033[8;3H{xf}╭{'─' * 36}╮{reset}", end="")
        for row in range(9, 25):
            print(f"\033[{row};3H{xf}│{' ' * 36}│{reset}", end="")
        draw_character_portrait(colors, inset=inset, shine_progress=shine_progress, shine_from=shine_from)
        print(f"\033[25;3H{xf}╰{'─' * 36}╯{reset}", end="")
        print(f"\033[26;3H{x7}╭{'─' * 36}╮{reset}", end="")
        for row in (28, 30, 32, 34):
            print(f"\033[{row};3H{x7}│{' ' * 36}│{reset}", end="")
        print(f"\033[36;3H{x7}╰{'─' * 36}╯{reset}", end="")
        draw_character_navigation(active, pointer)


def draw_character_panel(left, width, edge, *, title=None, footer=None, top=8, bottom=36,
                         title_ink=None, bold_title=True, title_inset=1, outline_only=False):
    from Scripts.functions import bold, reset
    from Scripts.Screens.terminal_frame import cell_width, fit_text

    top_edge = edge(top)
    top_rule = "─" * (width - 2)
    if title:
        left_rule = "─" * title_inset
        heading = f"{left_rule}┤ {title} ├"
        heading_width = sum(2 if heading[index + 1:index + 2] == "️" else cell_width(char)
                            for index, char in enumerate(heading))
        title_style = bold if bold_title else ""
        title_text = f"{title_ink or top_edge}{title_style}{title}{reset}{top_edge}"
        top_rule = f"{left_rule}┤ {title_text} ├{top_rule[heading_width:]}"
    print(f"\033[{top};{left}H{reset}{top_edge}╭{top_rule}╮{reset}", end="")
    right = left + width - 1
    for row in range(top + 1, bottom):
        if outline_only and row != footer:
            print(f"\033[{row};{left}H{reset}{edge(row)}│\033[{row};{right}H│{reset}", end="")
            continue
        interior = "─" if row == footer else " "
        borders = ("├", "┤") if row == footer else ("│", "│")
        content = borders[0] + interior * (width - 2) + borders[1]
        print(f"\033[{row};{left}H{edge(row)}{fit_text(content, width)}{reset}", end="")
    print(f"\033[{bottom};{left}H{edge(bottom)}╰{'─' * (width - 2)}╯{reset}", end="")


def character_text(row, col, text, width):
    from Scripts.Screens.terminal_frame import fit_text

    print(f"\033[{row};{col}H{fit_text(text, width)}", end="")


def draw_character_card(row, col, width, edge, content, *, rule=None, end_edge=None, padding=" "):
    rule = rule or "─" * (width - 2)
    end_edge = end_edge or edge
    character_text(row, col, f"{edge}╭{rule}{end_edge}╮", width)
    character_text(row + 1, col, f"{edge}│{padding}{content}{end_edge}{padding}│", width)
    character_text(row + 2, col, f"{edge}╰{rule}{end_edge}╯", width)


def character_pointer(event):
    return event.get("x", -1) + 1, event.get("y", -1) + 1


def pointer_in(pointer, row, col, width, height=3):
    x, y = pointer
    return col <= x < col + width and row <= y < row + height


def character_back_ink():
    from Scripts.functions import rgb

    return rgb(255, 146, 151)


def draw_character_button(row, col, width, label, ink, *, pointer=(0, 0), enabled=True, centered=False,
                          bold_label=True):
    from Scripts.functions import bold, reset, rgb, x7, xf
    from Scripts.Screens.terminal_frame import cell_width, fit_text

    label_ink = ink if enabled else x7
    edge = label_ink
    if enabled and pointer_in(pointer, row, col, width):
        if ink == character_back_ink():
            edge = rgb(255, 186, 190)
        else:
            edge = rgb(193, 212, 237) if ink == xf else xf
    style = bold if enabled and bold_label else ""
    content = f"{reset}{label_ink}{style}{label}"
    if centered:
        padding = max(0, (width - 4 - sum(map(cell_width, label))) // 2)
        content = " " * padding + content
    draw_character_card(row, col, width, edge, fit_text(content, width - 4))


def preview_ink(stops):
    from Scripts.functions import rgb, rgback

    def brightness(values):
        red, green, blue = values
        return 2 * red + 7 * green + blue

    brightest = max(stops, key=brightness)
    ink = rgb(*brightest)
    if brightness(brightest) < 420:
        ink += rgback(180, 180, 180)
    return ink


def draw_color_summary(active, equipped, selected, candidate, *, updating=False):
    from Scripts.functions import bold, x7, xf

    width = 20
    if updating:
        for row in range(10, 10 + len(PORTRAIT)):
            character_text(row, 19, "", width)
    entries = []
    if color_rows(candidate, len(PORTRAIT)) != color_rows(equipped, len(PORTRAIT)):
        name = color_name(candidate[0]) if selected == CUSTOM_COLOR else COLOR_OPTIONS[selected][1]
        entries.append(("◉ Preview", name, preview_ink(candidate) + bold))
    name = color_name(equipped[0]) if active == CUSTOM_COLOR else COLOR_OPTIONS[active][1]
    entries.append(("✓ Equipped", name, xf))

    lines = []
    for label, name, ink in entries:
        lines.append(x7 + label)
        lines.extend(f"  {ink}{part}" for part in wrap(name, width - 2))
    top = 10 + (len(PORTRAIT) - len(lines)) // 2
    for row, line in enumerate(lines, start=top):
        character_text(row, 19, line, width)


def color_strip(stops, count, glyph="█"):
    from Scripts.functions import rgb

    if len(stops) == 1:
        return rgb(*stops[0]) + glyph * count
    return "".join(rgb(*values) + glyph for values in color_rows(stops, count))


def color_grid(gradients, level):
    if gradients:
        basic = (*range(FIRST_BASIC_GRADIENT, LAST_COLOR_CHOICE + 1), CUSTOM_GRADIENT)
        special = tuple(range(FIRST_GRADIENT, CUSTOM_GRADIENT))
        return basic + special, 3, 26, 27
    choices = (*range(CUSTOM_COLOR + 1), OPEN_GRADIENTS) if level >= GRADIENT_LEVEL else range(CUSTOM_COLOR + 1)
    return choices, PALETTE_COLUMNS, SWATCH_WIDTH, PALETTE_STRIDE


def color_tile_position(index, columns, stride, gradients):
    row, column = divmod(index, columns)
    group_gap = int(gradients and index > len(BASIC_GRADIENTS))
    return PALETTE_ROW + row * 3 + group_gap, PALETTE_COL + column * stride


def color_tile_at(x, y, choices, columns, width, stride, gradients):
    for index, choice in enumerate(choices):
        row, col = color_tile_position(index, columns, stride, gradients)
        if row <= y < row + 3 and col <= x < col + width:
            return choice
    return None


def draw_color_grid(player, selected, active, gradients, accent, pointer, *, keyboard_selection):
    from Scripts.functions import bold, reset, rgb, x7, xf, xlorange, xlyellow
    from Scripts.Screens.terminal_frame import cell_width, fit_text

    if gradients:
        draw_character_button(*PALETTE_BACK, "← Palette", character_back_ink(), pointer=pointer, centered=True)
        character_text(11, 44, f"{accent}{bold}Basic{reset}", PALETTE_BACK[1] - 44)
        character_text(18, 44, f"{accent}{bold}Specials{reset}", 79)
    else:
        unlocked = sum(player.level >= row[0] for row in PALETTE)
        title = "Character color selection"
        subtitle = f"Choose your favorite! {unlocked}/{len(PALETTE)} unlocked."
        title_width = PALETTE_COLUMNS * PALETTE_STRIDE
        text_width = sum(map(cell_width, f"🔱 {title} · {subtitle}"))
        padding = " " * ((title_width - text_width) // 2)
        character_text(10, PALETTE_COL, f"{padding}🔱 {xlyellow}{bold}{title}{reset} {x7}· {xlorange}{subtitle}",
                       title_width)

    choices, columns, width, stride = color_grid(gradients, player.level)
    for index, choice in enumerate(choices):
        required, label = COLOR_OPTIONS[choice]
        is_link = choice == OPEN_GRADIENTS
        if is_link:
            stops = color_stops(player, active if active >= FIRST_GRADIENT else FIRST_BASIC_GRADIENT)
        else:
            stops = color_stops(player, choice)
        locked = player.level < required
        equipped = choice == active or (is_link and active >= FIRST_GRADIENT)
        if gradients and choice != CUSTOM_GRADIENT:
            swatch_width = len(stops)
            swatch = "".join(rgb(*values) + "■" for values in stops)
        else:
            swatch_width = 3 if gradients or is_link else 1
            swatch = color_strip(stops, swatch_width, "■")
        label_ink = x7 if locked else xf
        row, col = color_tile_position(index, columns, stride, gradients)
        hovered = pointer_in(pointer, row, col, width)
        label_style = bold if choice == selected else ""
        spacer = " › " if choice == selected and keyboard_selection else " "
        label_text = f"{swatch}{xf}{spacer}{label_ink}{label_style}{label}"
        padding = " "
        if equipped:
            label_width = swatch_width + len(spacer) + sum(map(cell_width, label))
            spare = width - 4 - label_width
            left_pad = " " if spare >= 1 else ""
            right_pad = " " if spare >= 2 else ""
            label_room = width - 4 - len(left_pad) - len(right_pad)
            content = f"{left_pad}{fit_text(label_text, label_room)} {accent}✓{reset}{right_pad}"
            padding = ""
        else:
            content = fit_text(label_text, width - 4)
        borders = tuple(lighten_border(stop) for stop in stops) if hovered and choice == selected else stops
        edge = rgb(*borders[0]) if choice == selected else xf if hovered else x7
        rule = color_strip(borders, width - 2, "─") if choice == selected and len(stops) > 1 else None
        end_edge = rgb(*borders[-1]) if rule else edge
        draw_character_card(row, col, width, edge, content, rule=rule, end_edge=end_edge, padding=padding)
        if locked:
            character_text(row, col + width - 4, f"{end_edge}─{x7}×{end_edge}─", 3)


def wheel_rgb(selection):
    return tuple(round(component * 255) for component in hsv_to_rgb(*selection))


def wheel_polar(col, row, half):
    # Half-blocks make the horizontal and vertical samples roughly square.
    dx = col - COLOR_WHEEL_COL - COLOR_WHEEL_RADIUS
    dy = COLOR_WHEEL_RADIUS - (2 * (row - COLOR_WHEEL_ROW) + half)
    return atan2(dy, dx) / tau % 1, hypot(dx, dy) / COLOR_WHEEL_RADIUS


def lighten_border(values):
    return tuple((value + 255) // 2 for value in values)


def shade_marker(values):
    from Scripts.functions import rgb

    red, green, blue = values
    return rgb(26, 27, 32) if 2 * red + 7 * green + blue >= 1280 else rgb(250, 250, 250)


def color_track(start, end, width, fraction):
    from Scripts.functions import reset, rgback

    cursor = round(fraction * (width - 1))
    track = "".join(
        rgback(*values) + (shade_marker(values) + "●" if index == cursor else " ")
        for index, values in enumerate(color_rows((start, end), width))
    )
    return track + reset


def draw_color_wheel(selection):
    from Scripts.functions import reset, rgb, rgback, x7, xf

    hue, saturation, brightness = selection
    radius = COLOR_WHEEL_RADIUS - 0.75
    angle = hue * tau
    marker_col = COLOR_WHEEL_COL + COLOR_WHEEL_RADIUS + round(cos(angle) * saturation * radius)
    marker_row = COLOR_WHEEL_ROW + round(COLOR_WHEEL_RADIUS - sin(angle) * saturation * radius) // 2
    diameter = 2 * COLOR_WHEEL_RADIUS + 1
    for row in range(COLOR_WHEEL_ROW, COLOR_WHEEL_ROW + COLOR_WHEEL_RADIUS + 1):
        pixels = []
        for col in range(COLOR_WHEEL_COL, COLOR_WHEEL_COL + diameter):
            halves = []
            for half in (0, 1):
                sample_hue, sample_saturation = wheel_polar(col, row, half)
                halves.append(wheel_rgb((sample_hue, sample_saturation, 1)) if sample_saturation <= 1 else None)
            top, bottom = halves
            if (top or bottom) and (col, row) == (marker_col, marker_row):
                color = top or bottom
                pixels.append(rgback(*color) + shade_marker(color) + "●" + reset)
            elif top and bottom:
                pixels.append(rgb(*top) + rgback(*bottom) + "▀" + reset)
            elif top or bottom:
                pixels.append(rgb(*(top or bottom)) + ("▀" if top else "▄") + reset)
            else:
                pixels.append(" ")
        character_text(row, COLOR_WHEEL_COL, "".join(pixels), diameter)

    track_width = BRIGHTNESS_STEPS + 1
    draw_character_panel(WHEEL_PREVIEW_COL, WHEEL_PREVIEW_WIDTH, lambda _row: x7,
                         top=BRIGHTNESS_ROW - 5, footer=BRIGHTNESS_ROW - 2, bottom=BRIGHTNESS_ROW + 2)
    character_text(BRIGHTNESS_ROW - 4, WHEEL_PREVIEW_COL + 2, x7 + "Preview", 11)
    sample = rgback(*wheel_rgb(selection)) + " " * track_width
    for row in (BRIGHTNESS_ROW - 4, BRIGHTNESS_ROW - 3):
        character_text(row, BRIGHTNESS_COL, sample, track_width)

    bright = wheel_rgb((hue, saturation, 1))
    track = color_track((0, 0, 0), bright, track_width, brightness)
    track_edge = track.replace("●", "│")
    for offset, line in enumerate((track_edge, track, track_edge), start=-1):
        character_text(BRIGHTNESS_ROW + offset, BRIGHTNESS_COL, line, track_width)
    character_text(BRIGHTNESS_ROW, WHEEL_PREVIEW_COL + 2, rgb(*RGB_TAB_COLOR) + "Brightness", 11)
    character_text(BRIGHTNESS_ROW, BRIGHTNESS_COL + track_width, f"{xf}{round(brightness * 100):>3}% ", 5)


def draw_color_sliders(values, channel, *, updating=False):
    from Scripts.functions import reset, rgb, x7, xf

    channel_colors = ((245, 147, 153), (166, 225, 178), (139, 202, 248))
    rule = "─" * (RGB_SLIDER_WIDTH - 2)
    if not updating:
        bottom = RGB_SLIDER_ROW + 2 * RGB_SLIDER_STRIDE + RGB_TRACK_HEIGHT
        character_text(RGB_SLIDER_ROW - 1, RGB_SLIDER_COL, f"{x7}╭{rule}╮", RGB_SLIDER_WIDTH)
        character_text(bottom, RGB_SLIDER_COL, f"{x7}╰{rule}╯", RGB_SLIDER_WIDTH)
    for index, (name, value) in enumerate(zip(("Red", "Green", "Blue"), values)):
        ink = rgb(*channel_colors[index])
        row = RGB_SLIDER_ROW + index * RGB_SLIDER_STRIDE
        if index and not updating:
            character_text(row - 1, RGB_SLIDER_COL, f"{x7}├{rule}┤", RGB_SLIDER_WIDTH)
        focused = index == channel
        start, end = list(values), list(values)
        start[index], end[index] = 0, 255
        track = color_track(tuple(start), tuple(end), RGB_TRACK_WIDTH, value / 255)
        label = f"{'› ' if focused else '  '}{name:<6}"
        content = f"{ink}{label}{reset}{track} {xf}{value:>3} "
        track_edge = f"{' ' * len(label)}{track.replace('●', '│')}     "
        for offset, line in enumerate((track_edge, content, track_edge)):
            character_text(row + offset, RGB_SLIDER_COL, f"{x7}│ {line}{x7} │", RGB_SLIDER_WIDTH)


def draw_color_equip_button(draft, enabled, pointer):
    from Scripts.functions import bold, reset, rgb, x7

    label = "⏎ Equip gradient" if len(draft) > 1 else "⏎ Equip color"
    row, col, width = RGB_ACTION_ROW, RGB_EQUIP_COL, RGB_EQUIP_WIDTH
    if not enabled:
        draw_character_button(row, col, width, label, x7, enabled=False, centered=True)
        return

    inner = width - 2
    content = "".join(
        rgb(*values) + char if char != " " else char
        for values, char in zip(color_rows(tuple(draft), inner), label.center(inner))
    )
    borders = tuple(map(lighten_border, draft)) if pointer_in(pointer, row, col, width) else tuple(draft)
    rule = color_strip(borders, inner, "─")
    draw_character_card(row, col, width, rgb(*borders[0]), bold + content + reset,
                        rule=rule, end_edge=rgb(*borders[-1]), padding="")


def draw_rgb_editor(draft, stop, channel, tab, selection, accent, pointer, *, can_equip, updating=False):
    from Scripts.functions import bold, rgb, x7, xf

    if not updating:
        x, y = pointer
        hovered = tab_at(x - 1, y - 1, len(RGB_TABS), row=RGB_TAB_ROW, left=RGB_TAB_COL, width=RGB_TAB_WIDTH)
        draw_tab_bar(RGB_TABS, tab, (RGB_TAB_COLOR,) * len(RGB_TABS), row=RGB_TAB_ROW, left=RGB_TAB_COL,
                     width=RGB_TAB_WIDTH, hovered=hovered)
    if tab:
        draw_color_wheel(selection)
    else:
        draw_color_sliders(draft[stop], channel, updating=updating)

    is_gradient = len(draft) > 1
    if is_gradient:
        for index in (stop,) if updating else range(len(draft)):
            col = RGB_SLIDER_COL + index * GRADIENT_STOP_STRIDE
            hovered = pointer_in(pointer, GRADIENT_STOP_ROW, col, GRADIENT_STOP_WIDTH)
            swatch = rgb(*draft[index])
            if index == stop:
                edge = rgb(*lighten_border(draft[index])) if hovered else swatch
            else:
                edge = xf if hovered else x7
            style = bold if index == stop else ""
            content = f"{swatch}■ {style}{xf}Stop {index + 1}"
            draw_character_card(GRADIENT_STOP_ROW, col, GRADIENT_STOP_WIDTH, edge, content)
            if not tab:
                # The stop cards and the sliders meet on the same rule.
                left_join = "├" if index == 0 else "┴"
                rule = "─" * (GRADIENT_STOP_WIDTH - 2)
                character_text(RGB_SLIDER_ROW - 1, col, f"{x7}{left_join}{rule}┴", GRADIENT_STOP_WIDTH)

    draw_color_equip_button(draft, can_equip, pointer)
    if updating:
        return
    draw_character_button(RGB_ACTION_ROW, RGB_CANCEL_COL, RGB_CANCEL_WIDTH, "⎋ Cancel", character_back_ink(),
                          pointer=pointer, centered=True)
    if is_gradient:
        draw_character_button(GRADIENT_ACTION_ROW, GRADIENT_ADD_COL, GRADIENT_ADD_WIDTH,
                              "+ Add stop", accent, pointer=pointer,
                              enabled=len(draft) < MAX_GRADIENT_STOPS)
        draw_character_button(GRADIENT_ACTION_ROW, GRADIENT_DELETE_COL, GRADIENT_DELETE_WIDTH,
                              "− Del stop", character_back_ink(), pointer=pointer,
                              enabled=len(draft) > 2)


def draw_color_controls(row, entries, *, boxed=False):
    from Scripts.functions import bold, italic, reset, x7, xf, xlyellow
    from Scripts.Screens.terminal_frame import fit_text

    parts = []
    for key_label, action in entries:
        parts.append(f"{xlyellow}{bold}{key_label}{reset} {xf}{italic}{action}{reset}")
    content = f"{x7} · ".join(parts)
    if boxed:
        draw_character_card(row, 44, 80, xf, fit_text(content, 76))
    else:
        character_text(row, 44, content, 79)


def draw_color_edit_notice(can_equip, message):
    from Scripts.functions import x7

    if not can_equip:
        hint = " " * (RGB_EQUIP_COL - PALETTE_COL) + COLOR_TOO_DARK.center(RGB_EQUIP_WIDTH)
        content = x7 + hint
    else:
        content = character_back_ink() + message
    character_text(RGB_ACTION_ROW + 3, PALETTE_COL, content, RGB_SLIDER_WIDTH)


def draw_color_footer(selected, candidate, bind, *, editing, gradients, locked, message, rgb_tab, can_equip):
    from Scripts.functions import bold, reset, xf

    required, label = COLOR_OPTIONS[selected]
    if editing:
        controls = (("Tab", "View"), ("← →", "Hue"), ("↑ ↓", "Saturation"), ("[ ]", "Brightness")) if rgb_tab else (
            ("Tab", "View"), ("↑ ↓", "Switch channels"), ("← →", "Adjust ±5"), ("[ ]", "±1"),
        )
        if selected == CUSTOM_GRADIENT:
            controls += ((", .", "Choose stop"),)
        draw_color_edit_notice(can_equip, message)
        draw_color_controls(33, controls, boxed=True)
        return

    ink = preview_ink(candidate)
    character_text(32, 44, f"{ink}{bold}{label}{reset}", 79)
    if locked or message:
        notice = f"Unlocks at level {required}." if locked else message
        character_text(33, 44, f"{xf}{notice}{reset}", 79)

    confirm = getattr(bind, "confirm", "enter").upper()
    confirm_key = "Enter" if confirm == "ENTER" else f"Enter/{confirm}"
    back_key = "Esc" if bind.back.lower() == "esc" else f"{bind.back.upper()}/Esc"
    if selected == OPEN_GRADIENTS:
        action = "Open"
    elif selected in (CUSTOM_COLOR, CUSTOM_GRADIENT):
        action = "Edit"
    else:
        action = "Equip"
    exit_action = "Back to palette" if gradients else "Exit to house"
    draw_color_controls(34, (("↑ ↓ ← →", "Browse"), (confirm_key, action), (back_key, exit_action)))


def draw_personalization(selected, channel=0, *, draft=None, stop=0, gradients=False, message="",
                         rgb_tab=0, wheel=None, pointer=(0, 0), keyboard_selection=True,
                         shine_progress=None, shine_from=None, updating_drag=False):
    from Scripts.functions import bind, player, rgb, x7, xf
    from Scripts.Screens.terminal_frame import terminal_frame

    accent = rgb(186, 243, 219)
    active = equipped_choice(player)
    equipped = color_stops(player, active)
    candidate = tuple(draft) if draft is not None else (
        equipped if selected == OPEN_GRADIENTS else color_stops(player, selected)
    )
    can_equip = can_equip_color(candidate)
    with terminal_frame():
        if updating_drag:
            draw_character_portrait(color_rows(candidate, len(PORTRAIT)))
            draw_color_summary(active, equipped, selected, candidate, updating=True)
            draw_rgb_editor(draft, stop, channel, rgb_tab, wheel, accent, pointer, can_equip=can_equip, updating=True)
            draw_color_edit_notice(can_equip, message)
            return
        draw_character_title()
        draw_character_sidebar(4, color_rows(candidate, len(PORTRAIT)), pointer=pointer,
                               shine_progress=shine_progress, shine_from=shine_from)
        draw_color_summary(active, equipped, selected, candidate)
        editing = draft is not None
        draw_character_panel(42, 84, lambda _row: xf if editing else x7, footer=None if editing else 30)

        if editing:
            draw_rgb_editor(draft, stop, channel, rgb_tab, wheel, accent, pointer, can_equip=can_equip)
        else:
            draw_color_grid(player, selected, active, gradients, accent, pointer, keyboard_selection=keyboard_selection)
        draw_color_footer(selected, candidate, bind, editing=editing, gradients=gradients,
                          locked=player.level < COLOR_OPTIONS[selected][0], message=message, rgb_tab=rgb_tab,
                          can_equip=can_equip)


def equip_player_color(player, selected, draft=None):
    from Scripts.functions import rgb

    if not can_equip_color(draft if draft is not None else color_stops(player, selected)):
        return False
    fields = {"color_choice": selected}
    if draft is not None:
        if selected == CUSTOM_COLOR:
            fields["custom_color"] = pack_color(draft[0])
        else:
            fields["custom_gradient"] = tuple(map(pack_color, draft))
    defaults = {"color_choice": 0, "custom_color": DEFAULT_CUSTOM_COLOR, "custom_gradient": DEFAULT_GRADIENT}
    previous = {field: getattr(player, field, defaults[field]) for field in fields}
    for field, value in fields.items():
        setattr(player, field, value)
    try:
        player.save()
    except OSError:
        for field, value in previous.items():
            setattr(player, field, value)
        player.color = rgb(*color_values(player))
        return False
    return True


def rgb_editor_mouse_input(col, row, draft, stop, channel, tab, wheel, *, click=False, drag_target=None):
    pointer = col, row
    if click:
        if pointer_in(pointer, RGB_ACTION_ROW, RGB_EQUIP_COL, RGB_EQUIP_WIDTH):
            return "enter" if can_equip_color(draft) else None, stop, channel, wheel, None
        if pointer_in(pointer, RGB_ACTION_ROW, RGB_CANCEL_COL, RGB_CANCEL_WIDTH):
            return "esc", stop, channel, wheel, None
        if len(draft) > 1:
            if pointer_in(pointer, GRADIENT_ACTION_ROW, GRADIENT_ADD_COL, GRADIENT_ADD_WIDTH):
                return "+", stop, channel, wheel, None
            if pointer_in(pointer, GRADIENT_ACTION_ROW, GRADIENT_DELETE_COL, GRADIENT_DELETE_WIDTH):
                return "-", stop, channel, wheel, None
        target_tab = tab_at(col - 1, row - 1, len(RGB_TABS), row=RGB_TAB_ROW,
                            left=RGB_TAB_COL, width=RGB_TAB_WIDTH)
        if target_tab is not None and target_tab != tab:
            return ("tab" if target_tab > tab else "shift/tab"), stop, channel, wheel, None
        if len(draft) > 1 and row in range(GRADIENT_STOP_ROW, GRADIENT_STOP_ROW + 3):
            index, offset = divmod(col - RGB_SLIDER_COL, GRADIENT_STOP_STRIDE)
            if 0 <= index < len(draft) and offset < GRADIENT_STOP_WIDTH:
                return None, index, channel, wheel if index == stop else None, None

    if tab == 1:
        hue, saturation, brightness = wheel
        if drag_target == "brightness" or (
            drag_target is None and pointer_in(pointer, BRIGHTNESS_ROW - 1, BRIGHTNESS_COL, BRIGHTNESS_STEPS + 1)
        ):
            drag_target = "brightness"
            brightness = max(0, min(BRIGHTNESS_STEPS, col - BRIGHTNESS_COL)) / BRIGHTNESS_STEPS
        else:
            new_hue, new_saturation = min(
                (wheel_polar(col, row, half) for half in (0, 1)), key=lambda sample: sample[1])
            if new_saturation > 1:
                return None, stop, channel, wheel, drag_target
            drag_target = "wheel"
            hue, saturation = (new_hue if new_saturation else hue), new_saturation
        wheel = hue, saturation, brightness
        draft[stop] = wheel_rgb(wheel)
    else:
        if drag_target is None:
            index, offset = divmod(row - RGB_SLIDER_ROW, RGB_SLIDER_STRIDE)
            if (0 <= index < 3 and offset < RGB_TRACK_HEIGHT
                    and RGB_SLIDER_COL <= col < RGB_SLIDER_COL + RGB_SLIDER_WIDTH):
                if click:
                    channel = index
                if RGB_TRACK_COL <= col < RGB_TRACK_COL + RGB_TRACK_WIDTH:
                    drag_target = index
        if drag_target is not None:
            channel = drag_target
            position = max(0, min(RGB_TRACK_WIDTH - 1, col - RGB_TRACK_COL))
            values = list(draft[stop])
            values[channel] = round(255 * position / (RGB_TRACK_WIDTH - 1))
            draft[stop] = tuple(values)
    return None, stop, channel, wheel, drag_target


def adjust_color_wheel(selection, pressed):
    if pressed not in ("left", "right", "up", "down", "[", "]"):
        return selection
    hue, saturation, brightness = selection
    if pressed in ("left", "right"):
        hue = (hue + (-5 if pressed == "left" else 5) / 360) % 1
    elif pressed in ("up", "down"):
        saturation = min(1, max(0, saturation + (-0.05 if pressed == "down" else 0.05)))
    elif pressed in ("[", "]"):
        level = round(brightness * BRIGHTNESS_STEPS) + (-1 if pressed == "[" else 1)
        brightness = min(BRIGHTNESS_STEPS, max(0, level)) / BRIGHTNESS_STEPS
    return hue, saturation, brightness


def latest_slider_drag(event, *, mouse):
    # Absolute-position sliders only need the latest queued position.
    for _ in range(63):
        if event["event"] == "up":
            break
        queued = key(timeout=0, mouse=mouse, hover=True)
        if queued == "TIMEOUT":
            break
        if not isinstance(queued, dict) or queued.get("button") != "left" or queued.get("event") not in ("drag", "up"):
            return event, queued
        event = queued
    return event, None


@backed(character_room, page=4)
def personalization_screen():
    from Scripts.functions import animation_rate, bind, cls, menu_navigation_key, player, setting, sound
    from Scripts.Screens.terminal_frame import terminal_frame

    active = equipped_choice(player)
    selected = active if active < FIRST_GRADIENT else OPEN_GRADIENTS
    gradient_selection = active if active >= FIRST_GRADIENT else FIRST_BASIC_GRADIENT
    gradients = False
    stop, channel = 0, 0
    draft = None
    rgb_tab, wheel = 0, None
    drag_target = None
    last_slider_sound = float("-inf")
    pointer = (0, 0)
    message = ""
    keyboard_selection = False
    shine_started = None
    shine_from = None
    pending_event = None
    redraw = True

    def play_mouse_slider_step(previous, current, target):
        nonlocal last_slider_sound
        if target == "brightness":
            old_value, value = previous[1][2], current[1][2]
        elif isinstance(target, int):
            old_value, value = previous[0][target] / 255, current[0][target] / 255
        else:
            return
        if old_value == value:
            return
        slider_tick(value, 0, 1)
        now = time.monotonic()
        if now - last_slider_sound >= COLOR_SLIDER_SOUND_COOLDOWN:
            last_slider_sound = now
            octaves = value - 0.5
            pitch = 2 ** (octaves * 0.7 if octaves > 0 else octaves)
            sound(f"map_switch1 {pitch:.3f}")

    def edit_with_mouse(*, click=False, dragging=None):
        before = draft[stop], wheel
        result = rgb_editor_mouse_input(
            *pointer, draft, stop, channel, rgb_tab, wheel, click=click, drag_target=dragging)
        _, next_stop, _, next_wheel, next_target = result
        play_mouse_slider_step(before, (draft[next_stop], next_wheel), next_target)
        return result

    def apply_color(choice, draft=None, *, by_mouse):
        nonlocal shine_started, shine_from
        previous = color_stops(player)
        if not equip_player_color(player, choice, draft):
            return False
        saving_custom_color = choice == CUSTOM_COLOR and draft is not None
        if (saving_custom_color or color_stops(player) != previous) and character_navigation_shines():
            shine_from = color_rows(previous, len(PORTRAIT)) if by_mouse and not saving_custom_color else None
            shine_started = time.monotonic()
            refresh_portrait()
        sound(random.choice(COLOR_EQUIP_SOUNDS))
        return True

    def shine_progress():
        nonlocal shine_started
        if shine_started is not None:
            progress = (time.monotonic() - shine_started) * animation_rate() / PORTRAIT_SHINE_DURATION
            if progress < 1:
                return progress
            shine_started = None

    def refresh_portrait():
        with terminal_frame():
            draw_character_portrait(color_rows(color_stops(player), len(PORTRAIT)),
                                    shine_progress=shine_progress(), shine_from=shine_from)
        return shine_started is not None

    cls()
    while True:
        if draft is not None and rgb_tab and (wheel is None or wheel_rgb(wheel) != draft[stop]):
            wheel = rgb_to_hsv(*(value / 255 for value in draft[stop]))
        if shine_started is not None and (draft is not None or selected != equipped_choice(player)):
            shine_started = None
        if redraw:
            draw_personalization(selected, channel, draft=draft, stop=stop, gradients=gradients, message=message,
                                 rgb_tab=rgb_tab, wheel=wheel, pointer=pointer, keyboard_selection=keyboard_selection,
                                 shine_progress=shine_progress(), shine_from=shine_from)
        event = pending_event
        pending_event = None
        if event is None:
            event = read_character_key(4, on_idle=refresh_portrait if shine_started is not None else None)
        redraw = True
        if isinstance(event, dict):
            pointer = character_pointer(event)
            mouse_event = event.get("event")
            if drag_target is not None:
                redraw = False
                if event.get("button") == "left" and mouse_event in ("drag", "up"):
                    if drag_target != "wheel":
                        event, pending_event = latest_slider_drag(event, mouse=getattr(setting, "mouse_controls", False))
                        pointer = character_pointer(event)
                    before = draft[stop], wheel
                    _, stop, channel, wheel, drag_target = edit_with_mouse(dragging=drag_target)
                    if event["event"] == "up":
                        drag_target = None
                        redraw = True
                    elif (draft[stop], wheel) != before:
                        draw_personalization(selected, channel, draft=draft, stop=stop, message=message,
                                             rgb_tab=rgb_tab, wheel=wheel, pointer=pointer, updating_drag=True)
                continue
            if mouse_event == "move":
                continue
        elif drag_target is not None and event.lower() not in (bind.back.lower(), "esc"):
            redraw = False
            continue
        pressed = character_tab_input(event, 4)
        choices, columns, width, stride = color_grid(gradients, player.level)
        is_gradient = selected == CUSTOM_GRADIENT
        if isinstance(event, dict) and mouse_event in ("down", "double") and event.get("button") == "left":
            click = mouse_event == "down"
            if draft is not None and pressed is None:
                previous = (tuple(draft), stop, channel, wheel)
                equip_click = pointer_in(pointer, RGB_ACTION_ROW, RGB_EQUIP_COL, RGB_EQUIP_WIDTH)
                pressed, stop, channel, wheel, drag_target = edit_with_mouse(click=click or equip_click)
                current = (tuple(draft), stop, channel, wheel)
                if drag_target != "brightness" and not isinstance(drag_target, int) and click and current != previous:
                    sound("map_switch2" if current > previous else "map_switch3")
            elif draft is None and click:
                tile = color_tile_at(*pointer, choices, columns, width, stride, gradients)
                if tile is not None:
                    keyboard_selection = False
                    selected, pressed, message = tile, "enter", ""
                elif gradients and pointer_in(pointer, *PALETTE_BACK):
                    pressed = "esc"

        if pressed in (bind.back.lower(), "esc"):
            if draft is not None:
                draft, message = None, ""
                drag_target = None
                if isinstance(event, str):
                    sound("map_left")
                continue
            if gradients:
                keyboard_selection = isinstance(event, str)
                gradient_selection = selected
                gradients, selected, message = False, OPEN_GRADIENTS, ""
                if keyboard_selection:
                    sound("map_left")
                continue
        if navigate_character_tab(pressed, 4):
            return

        confirm = pressed in ("enter", bind.confirm.lower())
        if not confirm:
            pressed = menu_navigation_key(pressed)
        if draft is not None:
            if confirm:
                if apply_color(selected, draft, by_mouse=isinstance(event, dict)):
                    draft, message = None, ""
                elif not can_equip_color(draft):
                    sound("map_locked")
                else:
                    message = "Couldn't save. Press Enter to retry."
                    sound("error2")
            elif pressed in ("tab", "shift/tab"):
                rgb_tab = 1 - rgb_tab
                sound("map_switch2" if rgb_tab else "map_switch3")
            elif is_gradient and pressed in (",", "."):
                stop = (stop + (1 if pressed == "." else -1)) % len(draft)
                wheel = None
                sound("map_switch2" if pressed == "." else "map_switch3")
            elif is_gradient and pressed in ("+", "=") and len(draft) < MAX_GRADIENT_STOPS:
                before = min(stop, len(draft) - 2)
                middle = color_rows((draft[before], draft[before + 1]), 3)[1]
                stop = before + 1
                draft.insert(stop, middle)
                wheel = None
                sound("map_switch2" if isinstance(event, dict) else "pop_2")
            elif is_gradient and pressed == "-" and len(draft) > 2:
                draft.pop(stop)
                stop = min(stop, len(draft) - 1)
                wheel = None
                sound("salvage1")
            elif rgb_tab:
                adjusted = adjust_color_wheel(wheel, pressed)
                if adjusted != wheel:
                    if pressed in ("[", "]"):
                        slider_tick(adjusted[2], 0, 1)
                    wheel = adjusted
                    draft[stop] = wheel_rgb(wheel)
                    sound("map_switch2" if pressed in ("right", "up", "]") else "map_switch3")
            elif pressed in ("up", "down"):
                channel = (channel + (-1 if pressed == "up" else 1)) % 3
                sound("map_switch2" if pressed == "down" else "map_switch3")
            elif pressed in ("left", "right", "[", "]"):
                values = list(draft[stop])
                step = {"left": -5, "right": 5, "[": -1, "]": 1}[pressed]
                values[channel] = max(0, min(255, values[channel] + step))
                if tuple(values) != draft[stop]:
                    draft[stop] = tuple(values)
                    slider_tick(values[channel], 0, 255)
                    pitch = 0.75 + 0.5 * values[channel] / 255
                    sound(f"map_switch1 {pitch:.3f}")
            continue

        if pressed in ("up", "down", "left", "right"):
            keyboard_selection = True
            step = {"up": -columns, "down": columns, "left": -1, "right": 1}[pressed]
            target = max(0, min(len(choices) - 1, choices.index(selected) + step))
            if choices[target] != selected:
                selected, message = choices[target], ""
                sound("map_switch3" if step < 0 else "map_switch2")
        elif confirm:
            keyboard_selection = isinstance(event, str)
            if player.level < COLOR_OPTIONS[selected][0]:
                sound("map_locked")
            elif selected == OPEN_GRADIENTS:
                gradients, selected, message = True, gradient_selection, ""
                sound("map_right")
            elif selected in (CUSTOM_COLOR, CUSTOM_GRADIENT):
                draft = list(color_stops(player, selected))
                stop, channel, message = 0, 0, ""
                rgb_tab, wheel = 0, None
                sound("map_right")
            elif equipped_choice(player) != selected:
                if apply_color(selected, by_mouse=isinstance(event, dict)):
                    message = ""
                else:
                    message = "Couldn't save. Press Enter to retry."
                    sound("error2")


def draw_lifetime_stats():
    from Scripts.functions import bold, format_number, player, reset, rgb, x7, xf
    from Scripts.Screens.terminal_frame import fit_text, terminal_frame

    battles_color = rgb(255, 219, 187)
    gear_color = rgb(186, 243, 219)
    wins = getattr(player, "battles_won", 0)
    losses = getattr(player, "battles_lost", 0)
    battles = (
        ("Battles won", wins),
        ("Battles lost", losses),
        ("Win rate", f"{wins / (wins + losses):.0%}" if wins + losses else "—"),
        ("Battle XP earned", getattr(player, "battle_xp_earned", 0)),
        ("Battle gold secured", getattr(player, "battle_gold_earned", 0)),
    )
    gear = (
        ("Gear levels added", getattr(player, "gear_levels_added", 0)),
        ("Weapon refinements", getattr(player, "weapons_refined", 0)),
        ("Items salvaged", getattr(player, "gear_salvaged", 0)),
    )
    with terminal_frame():
        draw_character_title()
        draw_character_sidebar(5, color_rows(color_stops(player), len(PORTRAIT)))
        character_text(14, 20, f"{gear_color}Level {bold}{player.level}/{CHARACTER_MAX_LEVEL}{reset}", 19)
        character_text(16, 20, f"{x7}Current profile", 19)
        draw_character_panel(42, 84, lambda _row: x7, footer=30)
        card_width = 39
        for col, title, accent, records in (
            (44, "Battle record", battles_color, battles),
            (84, "Gear record", gear_color, gear),
        ):
            character_text(10, col, f"{accent}{bold}{title}{reset}", card_width)
            for index, (label, value) in enumerate(records):
                value = format_number(value) if isinstance(value, int) else value
                left = fit_text(f"{accent}■ {xf}{label}", card_width - len(value) - 5)
                content = f"{left} {accent}{bold}{value}{reset}"
                draw_character_card(12 + index * 3, col, card_width, x7, content)
        character_text(32, 44, f"{gear_color}→ {xf}Totals start when tracking was added.", 79)
        character_text(34, 44, f"{x7}Battle XP includes rewards earned at the level cap.", 79)


@backed(character_room, page=5)
def character5():
    from Scripts.functions import cls

    cls()
    draw_lifetime_stats()
    wait_for_character_tab(5)
