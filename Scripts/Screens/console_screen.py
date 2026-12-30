from Scripts.functions import VERSION_LABEL, CHARACTER_MAX_LEVEL
from Scripts.spoils import CHESTS
from Scripts.console_input import key
from Scripts.Screens.living import backed
from Scripts.Screens.workshop import den
from Scripts.Screens.terminal_frame import cell_width, fit_text
import ast
import difflib
from contextlib import contextmanager
import math
import random
import textwrap
import json
import shlex
import os
import re
import shutil
import sys
import time


COMMANDS = {
    "xp": ["Adjust experience points and character level.", "xp /s <amount> | /a <amount> | /d <amount> | /l <level> [/r] | /lu | /r | /g", "xp", 0, None],
    "level": ["Change character level and optionally reset XP.", "level /s <1-100> [/r] | /lu | /g", "level", 1, CHARACTER_MAX_LEVEL],
    "gold": ["View or adjust gold.", "gold /s <amount> | /a <amount> | /d <amount> | /r | /g", "money", 0, None],
    "gems": ["View or adjust gems.", "gems /s <amount> | /a <amount> | /d <amount> | /r | /g", "gems", 0, None],
    "dust": ["View or adjust magic dust.", "dust /s <amount> | /a <amount> | /d <amount> | /r | /g", "dust", 0, None],
    "potions": ["View or adjust healing potions.", "potions /s <amount> | /a <amount> | /d <amount> | /r | /g", "healing_potions", 0, None],
    "skill": ["View or adjust skill levels.", "skill /m|/k|/u|/t [/s|/a|/d <1-10> | /r | /g]", None, 1, 10],
    "player": ["Show player statistics.", "player", None, 0, None],
    "help": ["List commands or show help for one command.", "help [command]", None, 0, None],
    "history": ["Show recent commands.", "history", None, 0, None],
    "clear": ["Clear console output.", "clear", None, 0, None],
    "undo": ["Undo the latest console edit.", "undo", None, 0, None],
    "exit": ["Return to the main menu.", "exit", None, 0, None],
}
COMMAND_ALIASES = {
    "experience": "xp", "money": "gold", "gem": "gems", "potion": "potions",
    "healing_potions": "potions", "skills": "skill", "stats": "player",
    "commands": "help", "?": "help", "quit": "exit", "cls": "clear",
    "levelup": "xp", "/lu": "xp", "-lu": "xp",
}
FLAGS = {
    "/s": "Set the value.", "/a": "Add to the value.", "/d": "Deduct from the value.",
    "/g": "Show the current value.", "/r": "Reset the selected value.",
    "/l": "Set character level; keep XP unless /r is supplied.",
    "/lu": "Advance one level and clear XP.", "/?": "Show command help.",
    "/m": "Main attack level.", "/k": "Skill level.",
    "/u": "Ultimate level.", "/t": "Talent level.",
}
FLAG_ALIASES = {
    "set": "/s", "add": "/a", "deduct": "/d", "remove": "/d", "subtract": "/d",
    "get": "/g", "show": "/g", "reset": "/r", "level": "/l", "levelup": "/lu",
    "help": "/?", "?": "/?", "/help": "/?",
    "main": "/m", "skill": "/k", "ultimate": "/u", "ult": "/u", "talent": "/t",
}
SKILL_FIELDS = {"/m": "skill_main", "/k": "skill_skill", "/u": "skill_ult", "/t": "skill_talent"}
CONSOLE_VARIABLES = {
    "xp": "xp", "experience": "xp", "currentxp": "xp", "current_xp": "xp", "xpnow": "xp",
    "xpneeded": "xpneeded", "xp_needed": "xpneeded", "xpmax": "xpneeded", "maxxp": "xpneeded",
    "nextxp": "xpneeded", "next_xp": "xpneeded", "xpnext": "xpneeded", "xp_next": "xpneeded",
    "xp_required": "xpneeded", "requiredxp": "xpneeded", "xpfornextlevel": "xpneeded",
    "level": "level", "lvl": "level", "currentlevel": "level", "current_level": "level",
    "playerlevel": "level", "player_level": "level",
    "gold": "money", "coins": "money", "cash": "money", "money": "money", "gems": "gems", "gem": "gems",
    "dust": "dust", "magicdust": "dust", "magic_dust": "dust",
    "potions": "healing_potions", "potion": "healing_potions", "healthpotions": "healing_potions",
    "health_potions": "healing_potions", "healingpotions": "healing_potions", "healing_potions": "healing_potions",
    "main": "skill_main", "mainattack": "skill_main", "attack": "skill_main", "attacklevel": "skill_main", "skill_main": "skill_main",
    "skill": "skill_skill", "skilllevel": "skill_skill", "ability": "skill_skill", "abilitylevel": "skill_skill", "skill_skill": "skill_skill",
    "ult": "skill_ult", "ultimate": "skill_ult", "ultimatelevel": "skill_ult", "skill_ult": "skill_ult",
    "talent": "skill_talent", "talentlevel": "skill_talent", "skill_talent": "skill_talent",
    "name": "name", "player": "name", "playername": "name", "player_name": "name",
    "username": "name", "character": "name", "charactername": "name", "character_name": "name",
    "color_choice": "color_choice", "custom_color": "custom_color", "tryd": "tryd",
}
CONSOLE_VARIABLE_DESCRIPTIONS = {
    "xp": "Current XP", "xpneeded": "XP needed for the next level", "level": "Current level",
    "money": "Current gold", "gems": "Current gems", "dust": "Current magic dust",
    "healing_potions": "Current healing potions", "skill_main": "Main attack level",
    "skill_skill": "Skill level", "skill_ult": "Ultimate level", "skill_talent": "Talent level",
    "name": "Current player name", "color_choice": "Saved color choice",
    "custom_color": "Saved custom color", "tryd": "Saved try count",
}


TOOL_COMMANDS = {
    "name": ["View or change the player name.", 'name /s "Bence" | /g', None, 0, None],
    "equip": ["Equip or remove an item.", "equip /w|/h|/a|/b|/n|/i <id> | /r | /g", None, 0, None],
    "item": ["View or edit an equipped item.", "item /w|/h|/a|/b|/n|/i /s <field> <value> | /g", None, 0, None],
    "fragment": ["Add random fragments to inventory.", "fragment /a <1-999> | /g", None, 0, None],
    "setting": ["View or change a setting.", "setting /s <name> <value> | /r <name> | /g [name]", None, 0, None],
    "bind": ["View or change a keybind.", "bind /s <action> <key> | /r <action> | /g [action]", None, 0, None],
    "profile": ["List or switch save profiles.", "profile /l | /s <1-5>", None, 0, None],
    "chest": ["Choose the rarity of the next reward chest.", "chest <common|rare|special|legendary|divine|ultra-divine> | /r | /g", None, 0, None],
    "backup": ["Create or list manual backups.", 'backup /c ["name"] | /g', None, 0, None],
}
COMMANDS.update(TOOL_COMMANDS)
COMMAND_ALIASES.update({"rename": "name", "equipment": "equip", "items": "item", "fragments": "fragment",
                        "settings": "setting", "keybind": "bind", "keybinds": "bind", "profiles": "profile", "chests": "chest", "backups": "backup"})
GEAR_SLOTS = {
    "/w": ["Weapon", "Weapons", "active_weapon.txt", "item"],
    "/h": ["Helmet", "Helmets", "active_head.txt", "head"],
    "/a": ["Armor", "Bodywear", "active_body.txt", "armor"],
    "/b": ["Bracelet", "Fragments", "active_fragment_bracelet.txt", "fragment_bracelet"],
    "/n": ["Necklace", "Fragments", "active_fragment_necklace.txt", "fragment_necklace"],
    "/i": ["Ring", "Fragments", "active_fragment_ring.txt", "fragment_ring"],
}
TOOL_FLAGS = {
    "name": {"/s": "Set the player name.", "/g": "Show the player name."},
    "equip": {"/s": "Equip the chosen item ID.", "/r": "Unequip the selected slot.", "/g": "Show equipped items."},
    "item": {"/s": "Set a saved item field.", "/g": "Show equipped item fields."},
    "fragment": {"/a": "Add random fragments to inventory.", "/g": "Count saved fragments."},
    "setting": {"/s": "Change a setting.", "/r": "Restore a setting's default.", "/g": "Show editable settings."},
    "bind": {"/s": "Set a keybind.", "/r": "Restore a keybind's default.", "/g": "Show keybinds."},
    "profile": {"/l": "List the five save slots.", "/g": "List the five save slots.", "/s": "Switch to a saved profile."},
    "chest": {"/s": "Force the next chest.", "/r": "Back to a random chest.", "/g": "Show what comes next."},
    "backup": {"/c": "Create a manual backup.", "/g": "List manual backups."},
}
ITEM_FIELDS = {
    "Weapons": ["type_raw", "rarity", "name", "level", "atk", "atkcrit", "substat", "substat_value", "description", "level_power", "ability", "locked", "refine"],
    "Bodywear": ["type_raw", "rarity", "name", "level", "defense", "description", "ability", "locked", "level_power"],
    "Helmets": ["type_raw", "rarity", "name", "level", "defense", "description", "ability", "locked", "level_power"],
    "Fragments": ["name", "level", "main_stat", "main_stat_value", "set_name", "locked"],
}
ITEM_FIELD_DESCRIPTIONS = {
    "type_raw": "Saved item type code.",
    "rarity": "Rarity code, e.g. 08, 02, 03, 0d, 0e or 0f.",
    "name": "Display name; quote names containing spaces.",
    "level": "Item level, within this item's level limit.",
    "atk": "Base attack before level growth.",
    "atkcrit": "Critical-hit stat saved on this item.",
    "defense": "Base defense before level growth.",
    "substat": "Secondary stat name.",
    "substat_value": "Amount granted by the secondary stat.",
    "description": "Item description; quote text containing spaces.",
    "level_power": "Stat growth rate per item level.",
    "ability": "Saved item ability text.",
    "locked": "1 locks the item; 0 unlocks it.",
    "refine": "Weapon refinement rank.",
    "main_stat": "Fragment's main stat name.",
    "main_stat_value": "Amount granted by the fragment's main stat.",
    "set_name": "Fragment set used for set bonuses.",
}


TOOL_EXAMPLES = {
    "name": ['name /s "Bence"  Rename this player (2-15 printable characters).', 'name /g          Read the name. Quote names containing spaces.'],
    "equip": ["equip /w 12      Equip weapon 12; normal player-level requirements apply.", "equip /w /r      Unequip your weapon.", "equip /g         List all six slots.", "/w weapon · /h helmet · /a armor · /b bracelet · /n necklace · /i ring"],
    "item": ["item /w /g              Read equipped weapon fields.", "item /w /s atk 300      Set its base attack.", 'item /w /s name "Axe"   Rename it. Item delimiters and control characters are rejected.', "Only fields saved by that item format can be edited; use /g to see them."],
    "fragment": ["fragment /a 5    Spawn five random fragments with the game's generator.", "fragment /g      Count saved fragments. Spawn amounts are 1-999."],
    "setting": ["setting /g                    List editable settings and current values.", "setting /s ambient 5          Set ambient sounds to 50%.", "setting /s reduce_motion on   Enable Reduce motion.", 'setting /s profile_menu_theme "Night"', "setting /r ambient            Restore its default. Locked controls stay locked."],
    "bind": ["bind /g                 List actions and keys.", "bind /s attack space    Bind primary attack to Space.", "bind /r attack          Restore its default.", "Reserved keys and conflicts follow the same rules as Settings."],
    "profile": ["profile /l       List profiles; * marks the current one.", "profile /s 2     Switch to occupied slot 2, retaining the outgoing save.", "Player values and equipment reload immediately; the console stays open."],
    "chest": ["chest ultra-divine   The next won battle gives this chest, once.", "chest /r             Leave it to chance again.", "It is forgotten when you close the game."],
    "backup": ['backup /c                  Create a manual backup.', 'backup /c "Before edits"   Give the backup a label.', "backup /g                  List manual backup filenames."],
}


def matching_console_variables(prefix, numeric_only=False):
    prefix = prefix.lower()
    matches = []
    for name, field in CONSOLE_VARIABLES.items():
        if numeric_only and field == "name":
            continue
        if not prefix or name.startswith(prefix) or (len(prefix) >= 3 and prefix in name):
            matches.append(name)
    return matches


def console_variable_suggestions(text, start, end, prefix="", numeric_only=False):
    choices = []
    tail = text[end:]
    for name in matching_console_variables(prefix, numeric_only):
        replacement = f"%{name}%"
        separator = "" if tail.startswith(" ") else " "
        field = CONSOLE_VARIABLES[name]
        choices.append({"word": replacement,
                        "text": text[:start] + replacement + separator + tail,
                        "cursor": start + len(replacement) + len(separator),
                        "description": CONSOLE_VARIABLE_DESCRIPTIONS[field] + "."})
    return choices


class _IncompleteConsoleExpression(ValueError):
    pass


_CONSOLE_EXPRESSION_FIELDS = {
    "xp": "xp", "xpneeded": "xpneeded", "level": "level", "money": "money",
    "gold": "money", "gems": "gems", "dust": "dust", "healing_potions": "healing_potions",
    "skill_main": "skill_main", "skill_skill": "skill_skill", "skill_ult": "skill_ult",
    "skill_talent": "skill_talent", "color_choice": "color_choice", "custom_color": "custom_color",
    "tryd": "tryd",
}
_CONSOLE_EXPRESSION_FUNCTIONS = {
    "abs": abs, "min": min, "max": max, "round": round,
}
_CONSOLE_MATH_FUNCTIONS = {
    "ceil", "comb", "copysign", "fabs", "factorial", "floor", "fmod", "frexp",
    "gcd", "isqrt", "ldexp", "lcm", "modf", "perm", "prod", "remainder", "sqrt",
    "trunc", "acos", "asin", "atan", "atan2", "cos", "dist", "hypot", "sin", "tan",
    "degrees", "radians", "acosh", "asinh", "atanh", "cosh", "sinh", "tanh", "erf",
    "erfc", "gamma", "lgamma", "exp", "expm1", "log", "log1p", "log2", "log10",
    "pow", "sqrt",
}
_CONSOLE_MATH_CONSTANTS = {"pi", "e", "tau"}
_CONSOLE_EXPRESSION_OPERATORS = {
    ast.Add: lambda left, right: left + right,
    ast.Sub: lambda left, right: left - right,
    ast.Mult: lambda left, right: left * right,
    ast.Div: lambda left, right: left / right,
    ast.FloorDiv: lambda left, right: left // right,
    ast.Mod: lambda left, right: left % right,
    ast.Pow: lambda left, right: left ** right,
}


def _player_number(player, name):
    field = _CONSOLE_EXPRESSION_FIELDS.get(name.lower())
    if field is None:
        field = CONSOLE_VARIABLES.get(name.lower())
    if field is None or field == "name":
        raise ValueError(f"Unknown numeric variable: {name}.")
    if player is None or not hasattr(player, field):
        raise ValueError(f"Player variable is unavailable: {name}.")
    value = getattr(player, field)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Variable {name} is not numeric.")
    return value


def _console_expression_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expressions must evaluate to a number.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Expressions must evaluate to a finite number.")
    if isinstance(value, int) and value.bit_length() > 4096:
        raise ValueError("Expression result is too large.")
    return value


def _console_expression_group_end(source, start):
    depth = 0
    quote = None
    escaped = False
    for index in range(start, len(source)):
        char = source[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return index
    return None


def _console_expression_node(node, player):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Use numbers in evaluation expressions.")
        return _console_expression_number(node.value)
    if isinstance(node, ast.Name):
        name = node.id.lower()
        if name == "player":
            return player
        if name == "math":
            return math
        if name in _CONSOLE_MATH_CONSTANTS:
            return getattr(math, name)
        if name in _CONSOLE_EXPRESSION_FUNCTIONS or name in _CONSOLE_MATH_FUNCTIONS:
            raise ValueError("Math functions must be called with parentheses.")
        return _player_number(player, name)
    if isinstance(node, ast.Attribute):
        if isinstance(node.value, ast.Name) and node.value.id == "player":
            return _player_number(player, node.attr)
        if isinstance(node.value, ast.Name) and node.value.id == "math":
            name = node.attr.lower()
            if name in _CONSOLE_MATH_CONSTANTS:
                return getattr(math, name)
            if name in _CONSOLE_MATH_FUNCTIONS:
                return getattr(math, name)
        raise ValueError("Only player values and approved math names can be referenced.")
    if isinstance(node, ast.BinOp) and type(node.op) in _CONSOLE_EXPRESSION_OPERATORS:
        left = _console_expression_number(_console_expression_node(node.left, player))
        right = _console_expression_number(_console_expression_node(node.right, player))
        if isinstance(node.op, ast.Pow):
            if abs(right) > 256:
                raise ValueError("An exponent must be between -256 and 256.")
            if isinstance(left, int) and isinstance(right, int) and abs(left) > 1 and left.bit_length() * right > 4096:
                raise ValueError("Expression result is too large.")
        value = _CONSOLE_EXPRESSION_OPERATORS[type(node.op)](left, right)
        return _console_expression_number(value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _console_expression_number(_console_expression_node(node.operand, player))
        return _console_expression_number(value if isinstance(node.op, ast.UAdd) else -value)
    if isinstance(node, ast.Call) and not node.keywords:
        if isinstance(node.func, ast.Name) and node.func.id.lower() in _CONSOLE_EXPRESSION_FUNCTIONS:
            function = _CONSOLE_EXPRESSION_FUNCTIONS[node.func.id.lower()]
        elif (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
              and node.func.value.id == "math" and node.func.attr.lower() in _CONSOLE_MATH_FUNCTIONS):
            function = getattr(math, node.func.attr.lower())
        else:
            raise ValueError("That function is not available in evaluation expressions.")
        arguments = [_console_expression_number(_console_expression_node(arg, player)) for arg in node.args]
        if function is math.factorial and (
            len(arguments) != 1 or not isinstance(arguments[0], int) or arguments[0] < 0 or arguments[0] > 256
        ):
            raise ValueError("math.factorial is limited to whole numbers from 0 to 256.")
        if function in (math.comb, math.perm) and (
            len(arguments) != 2 or any(not isinstance(value, int) or value < 0 or value > 512 for value in arguments)
        ):
            raise ValueError("math.comb and math.perm accept whole numbers from 0 to 512.")
        return _console_expression_number(function(*arguments))
    raise ValueError("That syntax is not allowed in evaluation expressions.")


def _eval_expression(source, player, depth):
    if depth > 24:
        raise ValueError("Evaluation expressions may be nested at most 24 levels.")
    pieces = []
    index = 0
    while index < len(source):
        if source[index] == "[":
            end = _console_expression_group_end(source, index)
            if end is None:
                raise _IncompleteConsoleExpression("Close the evaluation expression with ].")
            nested = _eval_expression(source[index + 1:end], player, depth + 1)
            pieces.append("(" + str(nested) + ")")
            index = end + 1
            continue
        if source[index] == "]":
            raise ValueError("Unexpected ] in evaluation expression.")
        pieces.append(source[index])
        index += 1
    expression = "".join(pieces)

    def replace_placeholder(match):
        name = match.group(1).lower()
        field = CONSOLE_VARIABLES.get(name)
        if field is None:
            raise ValueError(f"Unknown variable: %{name}%.")
        return "player." + field

    if re.search(r"%[a-z_][a-z0-9_]*(?![a-z0-9_%])", expression, re.IGNORECASE):
        raise _IncompleteConsoleExpression("Finish the %variable% name or use Tab.")
    if re.search(r"%(?:\s*)$", expression):
        raise _IncompleteConsoleExpression("Finish the evaluation expression.")
    expression = re.sub(r"%([a-z_][a-z0-9_]*)%", replace_placeholder, expression, flags=re.IGNORECASE)
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, RecursionError) as error:
        if expression.rstrip().endswith(("+", "-", "*", "/", "//", "%", "**", "(")):
            raise _IncompleteConsoleExpression("Finish the evaluation expression.") from error
        raise ValueError("The evaluation expression is not valid math.") from error
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError("Evaluation expressions are limited to 100 parts.")
    return _console_expression_number(_console_expression_node(tree.body, player))


def evaluate_console_expression(source, player):
    """Evaluate a bracket expression using numeric player values and safe math."""
    return _eval_expression(source, player, 0)


def _format_number(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def normalize_command_name(name):
    name = name.lower()
    if name in COMMAND_ALIASES:
        return COMMAND_ALIASES[name]
    if name.startswith("/"):
        name = name[1:]
    return COMMAND_ALIASES.get(name, name)



def console_tokens(text, player=None):
    tokens = []
    index = 0
    while index < len(text):
        if text[index].isspace():
            index += 1
            continue
        start = index
        expression = text[index] == "["
        if expression:
            end = _console_expression_group_end(text, index)
            if end is None:
                index = len(text)
                raw = text[start:index]
                closed = False
            else:
                index = end + 1
                raw = text[start:index]
                closed = True
        elif text[index] in ("'", '"'):
            quote = text[index]
            index += 1
            escaped = False
            while index < len(text):
                char = text[index]
                index += 1
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == quote:
                    break
            raw = text[start:index]
        else:
            while index < len(text) and not text[index].isspace():
                index += 1
            raw = text[start:index]
            closed = True
        value = raw
        state = "valid"
        token = {"text": raw, "value": value, "start": start, "end": index, "state": state}
        if expression:
            token["expression"] = True
            if not closed:
                token["state"] = "incomplete"
                token["expression_incomplete"] = True
            elif player is not None:
                try:
                    resolved = evaluate_console_expression(raw[1:-1], player)
                    token["resolved_value"] = resolved
                    token["value"] = _format_number(resolved)
                except _IncompleteConsoleExpression as error:
                    token["state"] = "incomplete"
                    token["expression_incomplete"] = True
                    token["expression_message"] = str(error)
                except (ArithmeticError, OverflowError, TypeError, ValueError) as error:
                    token["state"] = "error"
                    token["expression_error"] = True
                    token["expression_message"] = str(error)
        elif raw.startswith(('"', "'")):
            try:
                value = shlex.split(raw)[0]
            except (ValueError, IndexError):
                value = raw[1:]
                state = "incomplete"
            token["value"] = value
            token["state"] = state
        else:
            placeholder = re.fullmatch(r"%([a-z_][a-z0-9_]*)%", raw, re.IGNORECASE)
            if placeholder:
                name = placeholder.group(1).lower()
                field = CONSOLE_VARIABLES.get(name)
                if field is None:
                    token["state"] = "error"
                    token["placeholder_error"] = True
                else:
                    token["placeholder"] = name
                    token["placeholder_field"] = field
                    if player is not None and hasattr(player, field):
                        token["resolved_value"] = getattr(player, field)
                        token["value"] = str(token["resolved_value"])
            elif raw.startswith("%") and raw.count("%") == 1:
                name = raw[1:].lower()
                if matching_console_variables(name):
                    token["state"] = "incomplete"
                    token["placeholder_incomplete"] = True
                else:
                    token["state"] = "error"
                    token["placeholder_error"] = True
            elif "%" in raw:
                token["state"] = "error"
                token["placeholder_error"] = True
        tokens.append(token)
    return tokens


def read_console_item(slot, item_id=None):
    # Read into a separate object so validation never replaces equipped gear.
    from Scripts import functions as api
    from types import SimpleNamespace
    label, category, active, _ = GEAR_SLOTS[slot]
    if item_id is None:
        path = api.PROJECT_ROOT / "Items" / active
        item_id = path.read_text(encoding="utf-8").strip() if path.exists() else "none"
    if str(item_id).lower() == "none":
        raise ValueError(f"No {label.lower()} equipped.")
    if not str(item_id).isdigit() or int(item_id) < 1:
        raise ValueError("Use an existing positive item ID.")
    path = api.PROJECT_ROOT / "Items" / category / f"item{int(item_id)}.txt"
    if not path.is_file():
        raise ValueError(f"{label} item {item_id} does not exist.")
    parts = api.read_item_record(path)[0].strip().split(";;")
    obj = SimpleNamespace()
    if category == "Weapons":
        if len(parts) < 11:
            raise ValueError("The weapon file is incomplete.")
        for index, field in enumerate(ITEM_FIELDS[category]):
            setattr(obj, field, parts[index] if index < len(parts) else "0")
        for field in ("level", "atk", "substat_value", "locked", "refine"):
            setattr(obj, field, int(getattr(obj, field) or 0))
        for field in ("atkcrit", "level_power"):
            setattr(obj, field, float(getattr(obj, field)))
    elif category == "Fragments":
        api.load_fragment_item_fields(obj, parts)
        if obj.slot != label:
            raise ValueError(f"This fragment belongs in the {obj.slot.lower()} slot.")
    else:
        api._load_armor_item_fields(obj, parts, category)
    if category == "Weapons":
        if not math.isfinite(obj.atkcrit):
            raise ValueError("Equipment stats must be finite numbers.")
        api.get_scaled_equipment_stat(obj, "atk")
    return int(item_id), obj


def analyze_tool_command(result, player):
    from Scripts import functions as api
    from Scripts.Settings.schema import SETTINGS_BY_ATTR
    from Scripts.Settings.editor import SettingEditor, RESERVED_KEYBINDS
    from Scripts.profiles import ProfileStore

    command = result["command"]
    tokens = result["tokens"]
    definitions = dict(TOOL_FLAGS[command])
    definitions["/?"] = "Show command help."
    if command in ("equip", "item"):
        for flag, slot in GEAR_SLOTS.items():
            definitions[flag] = "Select " + slot[0].lower() + "."
    result["allowed"] = list(definitions)
    result["descriptions"] = definitions
    result["args"] = []
    result["slot"] = None
    result["prepared"] = None
    result["expected"] = []
    result["message"] = "Ready when you are. Press Enter."
    flags = {}
    arguments = []
    errors = []
    pending = []
    word_flags = {"set": "/s", "get": "/g", "show": "/g", "reset": "/r", "list": "/l",
                  "add": "/a", "create": "/c", "help": "/?", "?": "/?", "/help": "/?"}
    if command in ("equip", "item"):
        for flag, slot in GEAR_SLOTS.items():
            word_flags[slot[0].lower()] = flag
        word_flags.update({"bodywear": "/a", "head": "/h", "weapon": "/w"})
    for token in tokens[1:]:
        if token["state"] == "incomplete":
            pending.append("Close the quoted value.")
            arguments.append(token)
            continue
        word = token["value"].lower()
        flag = word
        if word.startswith("-") and not re.fullmatch(r"-\d+(?:\.\d+)?", word):
            flag = "/" + word[1:]
        flag = word_flags.get(flag, flag)
        # Quoted text and placeholders are values, even if they look like flags.
        quoted = token["text"].startswith(('"', "'")) or bool(token.get("placeholder"))
        if flag in definitions and not quoted:
            if flag in flags:
                errors.append(f"{flag} is already supplied.")
                token["state"] = "error"
            flags[flag] = token
        elif word.startswith(("/", "-")) and not quoted and not re.fullmatch(r"-\d+(?:\.\d+)?", word):
            possible = any(name.startswith(flag) for name in definitions)
            if possible and token is tokens[-1] and not result["text"][-1].isspace():
                token["state"] = "incomplete"
                pending.append("Finish the flag or use Tab.")
            else:
                token["state"] = "error"
                errors.append(f"Unknown flag: {word}. Use {command} /?.")
        else:
            arguments.append(token)
    slots = []
    if command in ("equip", "item"):
        for flag in GEAR_SLOTS:
            if flag in flags:
                slots.append(flag)
        if len(slots) > 1:
            for flag in slots:
                flags[flag]["state"] = "error"
            errors.append("Choose one equipment slot.")
        if slots:
            result["slot"] = slots[0]
    actions = []
    for flag in TOOL_FLAGS[command]:
        if flag in flags:
            actions.append(flag)
    if len(actions) > 1:
        for flag in actions:
            flags[flag]["state"] = "error"
        errors.append("Choose one action flag.")
    action = actions[0] if actions else "/g"
    if not actions and arguments:
        if command in ("name", "equip", "profile", "chest") or (command in ("item", "setting", "bind") and len(arguments) >= 2):
            action = "/s"
    if command == "profile" and action == "/g":
        action = "/l"
    result["action"] = action
    result["args"] = [token["value"] for token in arguments]
    if "/?" in flags:
        result["action"] = "help"
        result["status"] = "error" if errors else "valid"
        result["message"] = errors[0] if errors else "Press Enter for the details."
        return result
    # Field names are checked as soon as they stop matching a valid prefix.
    if arguments and command in ("item", "setting", "bind"):
        names = []
        if command == "item" and result["slot"]:
            names = ITEM_FIELDS[GEAR_SLOTS[result["slot"]][1]]
        elif command in ("setting", "bind"):
            for attr, info in SETTINGS_BY_ATTR.items():
                if (info["type"] == "keybind") == (command == "bind") and info["type"] != "action" and info.get("persistent", True):
                    names += [attr, info["name"].casefold()]
        token = arguments[0]
        field_text = token["value"].casefold()
        if names and token["state"] == "valid" and field_text not in names:
            is_prefix = any(name.casefold().startswith(field_text) for name in names)
            if is_prefix and token is tokens[-1] and not result["text"][-1].isspace():
                token["state"] = "incomplete"
                pending.append("Finish the field name or use Tab.")
            else:
                token["state"] = "error"
                errors.append("Unknown field. Use " + command + " /g or Tab.")
    if errors or pending:
        result["status"] = "error" if errors else "incomplete"
        result["message"] = errors[0] if errors else pending[0]
        return result
    args = result["args"]
    bad_token = arguments[-1] if arguments else flags.get(action, tokens[0])
    wanted = 0
    if command == "name" and action == "/s":
        wanted = 1
    elif command == "equip" and action == "/s":
        wanted = 1
    elif command == "item" and action == "/s":
        wanted = 2
    elif command in ("setting", "bind"):
        wanted = 2 if action == "/s" else 1
        if action == "/g" and not args:
            wanted = 0
    elif command == "fragment" and action == "/a":
        wanted = 1
    elif command in ("profile", "chest") and action == "/s":
        wanted = 1
    elif command == "backup" and action == "/c":
        wanted = len(args) if len(args) <= 1 else 1
    if len(args) < wanted:
        result["status"] = "incomplete"
        result["message"] = "A value is missing. " + result["syntax"]
        return result
    if len(args) > wanted:
        arguments[wanted]["state"] = "error"
        result["status"] = "error"
        result["message"] = 'Too many values. Quote text containing spaces.'
        return result
    if command in ("item", "equip") and not result["slot"] and action != "/g":
        result["status"] = "incomplete"
        result["message"] = "Choose /w, /h, /a, /b, /n or /i."
        return result
    try:
        if command == "name" and action == "/s":
            result["prepared"] = ProfileStore._name(args[0])
        elif command in ("item", "equip") and result["slot"]:
            slot = result["slot"]
            if command == "equip" and action == "/r":
                result["prepared"] = "none"
            else:
                item_id = None
                if command == "equip" and action == "/s":
                    item_id = args[0]
                item_id, obj = read_console_item(slot, item_id)
                result["item_id"] = item_id
                result["item_object"] = obj
                category = GEAR_SLOTS[slot][1]
                if command == "equip" and action == "/s" and player is not None:
                    required = api.required_player_level_for_item(obj.level, category)
                    if player.level < required:
                        raise ValueError(f"This item needs player level {required}.")
                if command == "item" and action == "/s":
                    field = args[0].lower()
                    if field not in ITEM_FIELDS[category]:
                        bad_token = arguments[0]
                        raise ValueError("Unknown saved field. Use item " + slot + " /g.")
                    result["field"] = field
                    raw = args[1]
                    value = raw
                    limits = {"level": (1, api.get_item_max_level(category)), "locked": (0, 1), "refine": (0, api.WEAPON_REFINEMENT_MAX)}
                    integer_fields = {"level", "atk", "substat_value", "locked", "refine"}
                    float_fields = {"atkcrit", "defense", "level_power", "main_stat_value"}
                    if field in integer_fields:
                        if not re.fullmatch(r"\d+", raw):
                            raise ValueError("Use a non-negative whole number.")
                        value = int(raw)
                    elif field in float_fields:
                        value = float(raw)
                        if not math.isfinite(value) or value < 0:
                            raise ValueError("Use a finite non-negative number.")
                    elif not raw or ";;" in raw or any(not char.isprintable() for char in raw):
                        raise ValueError("Item text cannot be empty or contain ;; or control characters.")
                    if field in limits and not limits[field][0] <= value <= limits[field][1]:
                        raise ValueError(f"{field} must be {limits[field][0]}–{limits[field][1]}.")
                    if field == "rarity" and value not in ("08", "02", "03", "0d", "0e", "0f", "07", "0b", "0c"):
                        raise ValueError("Use a rarity code: 08, 02, 03, 0d, 0e or 0f.")
                    if field == "set_name" and value not in api.FRAGMENT_SETS:
                        raise ValueError("Unknown fragment set.")
                    if field == "main_stat" and value not in api.FRAGMENT_MAIN_STATS:
                        raise ValueError("Unknown fragment main stat.")
                    result["previous_value"] = getattr(obj, field)
                    setattr(obj, field, value)
                    if field in ("level", "atk", "defense", "level_power") and category != "Fragments":
                        base = getattr(obj, "atk", getattr(obj, "defense", 0))
                        scaled = base * (1 + obj.level_power) ** obj.level
                        if not math.isfinite(scaled):
                            raise ValueError("This growth would overflow the item's stat.")
                    result["prepared"] = value
        elif command == "fragment" and action == "/a":
            if not args[0].isdigit() or not 1 <= int(args[0]) <= 999:
                raise ValueError("Spawn between 1 and 999 fragments.")
            result["prepared"] = int(args[0])
        elif command in ("setting", "bind"):
            fields = {}
            for attr, info in SETTINGS_BY_ATTR.items():
                if (info["type"] == "keybind") == (command == "bind"):
                    if info["type"] != "action" and info.get("persistent", True):
                        fields[attr] = info
            result["fields"] = fields
            if args:
                field = args[0].lower()
                for attr, info in fields.items():
                    if info["name"].casefold() == args[0].casefold():
                        field = attr
                if field not in fields:
                    bad_token = arguments[0]
                    raise ValueError(f"Unknown {command} name. Use {command} /g or Tab.")
                result["field"] = field
                info = fields[field]
                owner = vars(api).get("setting")
                if owner is not None and action != "/g":
                    if owner.setting_is_locked(field):
                        raise ValueError(owner.setting_lock_message(field))
                    if info.get("disabled"):
                        raise ValueError("This setting is not available yet.")
                if action != "/g":
                    raw = args[1] if action == "/s" else str(info["default"])
                    if info["type"] == "bool":
                        choices = {"on": True, "true": True, "yes": True, "1": True, "off": False, "false": False, "no": False, "0": False}
                        if raw.lower() not in choices:
                            raise ValueError("Use on or off.")
                        value = choices[raw.lower()]
                    elif info["type"] == "slider":
                        value = float(raw)
                        if not math.isfinite(value) or not info["min"] <= value <= info["max"]:
                            raise ValueError(f"Use a number from {info['min']}–{info['max']}.")
                        steps = (value - info["min"]) / info.get("step", 1)
                        if abs(steps - round(steps)) > .000001:
                            raise ValueError(f"Use steps of {info.get('step', 1)}.")
                        if isinstance(info["default"], int):
                            value = int(value)
                    elif info["type"] == "choice":
                        matches = [choice for choice in info["choices"] if str(choice).casefold() == raw.casefold()]
                        if not matches:
                            raise ValueError("Choose: " + ", ".join(map(str, info["choices"])))
                        value = matches[0]
                    else:
                        value = raw.lower()
                        key_names = ("space", "tab", "shift/tab", "enter", "backspace", "delete", "home", "end", "pageup", "pagedown", "esc", "up", "down", "left", "right")
                        key_part = value[4:] if value.startswith("alt/") else value
                        if value.startswith("ctrl/"):
                            raise ValueError("That key is reserved.")
                        if not (len(key_part) == 1 and key_part.isprintable()) and key_part not in key_names:
                            raise ValueError("Use one key or a named key such as space.")
                        if info.get("allowed_keys") and value not in info["allowed_keys"]:
                            raise ValueError("Allowed keys: " + ", ".join(info["allowed_keys"]))
                        if value in RESERVED_KEYBINDS or value in info.get("reserved_keys", ()):
                            raise ValueError("That key is reserved.")
                        if owner is not None:
                            editor = SettingEditor()
                            editor.begin(info, owner)
                            conflict = editor._keybind_conflict(value)
                            if conflict:
                                raise ValueError(f"That key is already assigned to {conflict}.")
                    result["prepared"] = value
        elif command == "profile" and action == "/s":
            if not args[0].isdigit() or not 1 <= int(args[0]) <= 5:
                raise ValueError("Use a profile slot from 1–5.")
            slot = int(args[0])
            store = vars(api).get("profiles")
            if store is not None and slot != store.active:
                target = store.previews()[slot - 1]
                if not target["occupied"]:
                    raise ValueError("That profile slot is empty.")
                if target["error"]:
                    raise ValueError("That profile cannot be read: " + target["error"])
            result["prepared"] = slot
        elif command == "chest" and action == "/s":
            names = [chest.name.lower() for chest in CHESTS]
            wish = args[0].lower().replace("_", "-")
            wish = "ultra-divine" if wish == "ultra" else wish
            if wish not in names:
                raise ValueError("Choose " + ", ".join(names[:-1]) + " or " + names[-1] + ".")
            result["prepared"] = names.index(wish)
        elif command == "backup" and action == "/c":
            label = args[0] if args else ""
            if len(label) > 55 or any(not char.isprintable() for char in label):
                raise ValueError("Backup labels can contain up to 55 printable characters.")
            result["prepared"] = label
    except (OSError, ValueError, TypeError, IndexError, OverflowError) as error:
        bad_token["state"] = "error"
        result["status"] = "error"
        result["message"] = str(error)
        if not result["message"]:
            result["message"] = "The value is not valid. " + result["syntax"]
        return result
    result["status"] = "valid"
    return result


def execute_tool_command(analysis, player):
    from Scripts import functions as api
    from Scripts.save_backups import backup_transaction, create_backup
    from copy import deepcopy

    command, action = analysis["command"], analysis["action"]
    result = {"ok": False, "lines": [], "exit": False, "clear": False}
    created_paths = []
    objects = []
    for name in ("setting", "bind", "item", "armor", "head", "fragment", "fragment_bracelet", "fragment_necklace", "fragment_ring"):
        obj = vars(api).get(name)
        if obj is not None:
            objects.append((obj, deepcopy(vars(obj)) if name != "bind" else vars(obj).copy()))
    old_player = vars(player).copy()
    saved = False
    try:
        with backup_transaction(api.PROJECT_ROOT):
            if command == "name":
                if action == "/s":
                    api.profiles.rename(api.profiles.active, analysis["prepared"])
                    player.name = analysis["prepared"]
                    result["lines"] = [f"Your name is now {player.name}."]
                else:
                    result["lines"] = [f"Your name is {getattr(player, 'name', 'Player')}."]
            elif command == "equip":
                slot = analysis["slot"]
                if action != "/g":
                    active = GEAR_SLOTS[slot][2]
                    value = "none" if action == "/r" else str(analysis["item_id"])
                    api.write_file(api.PROJECT_ROOT / "Items" / active, value)
                    saved = True
                    api.refresh_player_core_stats()
                    slot_name = GEAR_SLOTS[slot][0].lower()
                    if action == "/r":
                        result["lines"].append(f"Your {slot_name} is now unequipped.")
                    else:
                        item_name = analysis["item_object"].name
                        result["lines"].append(f"Your {slot_name} {item_name} is now equipped.")
                slots = [slot] if slot else list(GEAR_SLOTS)
                for selected in slots:
                    path = api.PROJECT_ROOT / "Items" / GEAR_SLOTS[selected][2]
                    value = path.read_text().strip() if path.exists() else "none"
                    result["lines"].append(f"{selected} {GEAR_SLOTS[selected][0]}: {value}")
            elif command == "item":
                slot = analysis["slot"]
                if slot is None:
                    result["lines"] = [flag + " " + info[0] for flag, info in GEAR_SLOTS.items()]
                else:
                    category = GEAR_SLOTS[slot][1]
                    obj = analysis["item_object"]
                    if action == "/s":
                        target_name = GEAR_SLOTS[slot][3]
                        if category == "Fragments":
                            target_name = "fragment"
                        api._reset_object(getattr(api, target_name), vars(obj))
                        api.save_item(analysis["item_id"], category)
                        saved = True
                        api.refresh_player_core_stats()
                        slot_name = GEAR_SLOTS[slot][0].lower()
                        field_name = analysis["field"].replace("_", " ")
                        result["lines"].append(f"Your equipped {slot_name} {field_name} is now {analysis['prepared']}.")
                    for field in ITEM_FIELDS[category]:
                        result["lines"].append(f"{field}: {getattr(obj, field, '')}")
            elif command == "fragment":
                if action == "/a":
                    first_id = None
                    for _ in range(analysis["prepared"]):
                        new_id = api.spawn_fragment(api.create_fragment())
                        created_paths.append(api.PROJECT_ROOT / "Items" / "Fragments" / f"item{new_id}.txt")
                        if first_id is None:
                            first_id = new_id
                    amount = len(created_paths)
                    fragment_word = "fragment" if amount == 1 else "fragments"
                    result["lines"] = [f"Your inventory now includes {amount} new {fragment_word} (IDs {first_id}–{new_id})."]
                else:
                    count = 0
                    for path in (api.PROJECT_ROOT / "Items" / "Fragments").glob("item*.txt"):
                        if re.fullmatch(r"item\d+\.txt", path.name) and path.is_file():
                            count += 1
                    result["lines"] = [f"Fragments: {count}"]
            elif command in ("setting", "bind"):
                owner = api.setting
                field = analysis["field"]
                if action != "/g":
                    setattr(owner, field, analysis["prepared"])
                    owner.save()
                    saved = True
                    if command == "bind":
                        api.load_binds()
                    if command == "setting":
                        api.sound("REFRESH_AUDIO")
                    label = analysis["fields"][field]["name"]
                    value = getattr(owner, field)
                    if command == "setting":
                        result["lines"].append(f"Your {label} setting is now {value}.")
                    else:
                        result["lines"].append(f"Your {label} keybind is now {value}.")
                fields = [field] if field else list(analysis["fields"])
                for name in fields:
                    result["lines"].append(f"{name}: {getattr(owner, name)}")
            elif command == "profile":
                store = api.profiles
                if action == "/s":
                    store.activate(analysis["prepared"])
                    saved = True
                    player.load()
                    player.name = api.read_text("General/playername", default="Player")
                    api.setting.inventory_last_selections.clear()
                    api.game.expedition = None
                    api.refresh_player_core_stats()
                    result["lines"].append(f"Your active profile is now {player.name} (slot {analysis['prepared']}).")
                for profile in store.previews():
                    marker = "*" if profile["slot"] == store.active else " "
                    label = profile["name"]
                    if profile["slot"] == store.active:
                        label = getattr(player, "name", label)
                    result["lines"].append(f"{marker} {profile['slot']}  {label}")
            elif command == "chest":
                # Only kept in memory, and used up by the next victory.
                if action != "/g":
                    api.game.next_chest = analysis["prepared"]
                rarity = getattr(api.game, "next_chest", None)
                result["lines"] = [f"Your next chest is {'random' if rarity is None else CHESTS[rarity].name}."]
            elif command == "backup":
                if action == "/c":
                    path = create_backup(api.PROJECT_ROOT, name=analysis["prepared"], manual=True)
                    result["lines"] = [f"Your manual backup was saved as {path.name}."]
                else:
                    result["lines"] = [path.name for path in sorted((api.PROJECT_ROOT / "Settings" / "Backups").glob("manual-*.zip"))]
                    if not result["lines"]:
                        result["lines"] = ["No manual backups yet."]
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError) as error:
        if not saved:
            for obj, values in objects:
                vars(obj).clear()
                vars(obj).update(values)
            vars(player).clear()
            vars(player).update(old_player)
            for path in created_paths:
                path.unlink(missing_ok=True)
            result["lines"] = ["Could not complete command: " + str(error)]
            return result
        result["lines"] = ["Saved, but runtime refresh failed: " + str(error), "Return to the main menu to reload the changed data."]
    result["ok"] = True
    if action not in ("/g", "/l") and result["lines"]:
        result["lines"][0] = "Saved · " + result["lines"][0]
    return result


def tool_command_suggestions(text, cursor):
    from Scripts import functions as api
    from Scripts.Settings.schema import SETTINGS_BY_ATTR

    tokens = console_tokens(text)
    start = cursor
    end = cursor
    for token in tokens:
        if token["start"] <= cursor <= token["end"]:
            start, end = token["start"], token["end"]
            break
    fragment = text[start:cursor]
    if fragment.startswith(('"', "'")):
        fragment = fragment[1:]
    before = console_tokens(text[:start])
    command = normalize_command_name(before[0]["value"])
    definitions = dict(TOOL_FLAGS[command])
    definitions["/?"] = "Show command help."
    aliases = {"set": "/s", "get": "/g", "show": "/g", "reset": "/r", "list": "/l", "add": "/a", "create": "/c", "help": "/?"}
    if command in ("equip", "item"):
        for flag, info in GEAR_SLOTS.items():
            definitions[flag] = "Select " + info[0].lower() + "."
            aliases[info[0].lower()] = flag
        aliases.update({"head": "/h", "bodywear": "/a"})
    used = set()
    args = []
    slot = None
    for token in before[1:]:
        word = token["value"].lower()
        normalized = "/" + word[1:] if word.startswith("-") else word
        normalized = aliases.get(normalized, normalized)
        if normalized in definitions and not token["text"].startswith(('"', "'")):
            used.add(normalized)
            if command in ("equip", "item") and normalized in GEAR_SLOTS:
                slot = normalized
        else:
            args.append(token["value"])
    options = {}
    actions = set(TOOL_FLAGS[command])
    for flag, description in definitions.items():
        if flag in used:
            continue
        if flag in actions and used & actions:
            continue
        if command in ("equip", "item") and flag in GEAR_SLOTS and slot:
            continue
        options[flag] = description
    value_options = {}
    if command in ("setting", "bind"):
        fields = {}
        for field, info in SETTINGS_BY_ATTR.items():
            if (info["type"] == "keybind") == (command == "bind") and info["type"] != "action" and info.get("persistent", True):
                fields[field] = info
        if len(args) == 0:
            for field, info in fields.items():
                value_options[field] = info["name"]
        elif len(args) == 1 and "/g" not in used and "/r" not in used:
            field = args[0].lower()
            for attr, info in fields.items():
                if info["name"].casefold() == field.casefold():
                    field = attr
            if field in fields:
                info = fields[field]
                values = []
                if info["type"] == "bool":
                    values = ["on", "off"]
                elif info["type"] == "choice":
                    values = list(info["choices"])
                elif info["type"] == "slider":
                    values = [info["default"], info["min"], info["max"]]
                else:
                    values = [info["default"], "space", "enter", "tab"]
                owner = vars(api).get("setting")
                if owner is not None and info["type"] != "bool":
                    values.insert(0, getattr(owner, field))
                for value in values:
                    value_options[str(value)] = "Value for " + field
    elif command == "item" and slot:
        category = GEAR_SLOTS[slot][1]
        if len(args) == 0 and "/g" not in used:
            for field in ITEM_FIELDS[category]:
                if getattr(vars(api).get("setting"), "console_field_descriptions", True):
                    value_options[field] = ITEM_FIELD_DESCRIPTIONS[field]
                else:
                    value_options[field] = "Saved item field"
        elif len(args) == 1:
            try:
                _, obj = read_console_item(slot)
                field = args[0].lower()
                value_options[str(getattr(obj, field))] = "Current value"
                if field == "rarity":
                    for value in ("08", "02", "03", "0d", "0e", "0f"):
                        value_options[value] = "Rarity code"
                elif field == "set_name":
                    for name in api.FRAGMENT_SETS:
                        value_options[name] = "Fragment set"
                elif field == "main_stat":
                    for name in api.FRAGMENT_MAIN_STATS:
                        value_options[name] = "Main stat"
            except (OSError, ValueError, AttributeError, TypeError, IndexError):
                pass
    elif command == "equip" and slot and not args and not used & {"/r", "/g"}:
        category = GEAR_SLOTS[slot][1]
        for path in sorted((api.PROJECT_ROOT / "Items" / category).glob("item*.txt")):
            match = re.fullmatch(r"item(\d+)\.txt", path.name)
            if match:
                try:
                    item_id, obj = read_console_item(slot, match[1])
                    owner = vars(api).get("player")
                    if owner is not None and owner.level < api.required_player_level_for_item(obj.level, category):
                        continue
                    value_options[str(item_id)] = str(obj.name)
                except (OSError, ValueError, TypeError, IndexError):
                    continue
    elif command == "profile" and "/s" in used and not args:
        store = vars(api).get("profiles")
        if store is not None:
            for profile in store.previews():
                if (profile["occupied"] and not profile["error"]) or profile["slot"] == store.active:
                    value_options[str(profile["slot"])] = profile["name"]
    elif command == "chest" and not args and not used & {"/r", "/g"}:
        value_options = {chest.name.lower(): "Next reward chest" for chest in CHESTS}
    elif command == "fragment" and "/a" in used and not args:
        value_options = {"1": "One random fragment", "5": "Five random fragments", "10": "Ten random fragments"}
    elif command == "name" and "/s" in used and not args:
        owner = vars(api).get("player")
        if owner is not None:
            value_options[str(owner.name)] = "Current name"
    options.update(value_options)
    if len(before) > 1:
        options.pop("/?", None)
    normalized = "/" + fragment[1:] if fragment.startswith("-") else fragment
    candidates = []
    for value in options:
        matches = value.casefold().startswith(normalized.casefold())
        for alias, flag in aliases.items():
            if value == flag and alias.startswith(normalized.lower()):
                matches = True
        if matches:
            candidates.append(value)
    if not candidates and fragment and command in ("setting", "bind", "item") and not args:
        candidates = difflib.get_close_matches(fragment, value_options, n=3, cutoff=.6)
    choices = []
    for value in candidates:
        inserted = value
        if any(char.isspace() for char in value) or any(char in value for char in ('"', "'")):
            inserted = '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'
        tail = text[end:]
        separator = "" if tail.startswith(" ") else " "
        choices.append({"word": value, "text": text[:start] + inserted + separator + tail,
                        "cursor": start + len(inserted) + len(separator), "description": options[value]})
    return choices


def analyze_command(text, player=None):
    # Parse once for execution, live colors, help and completion.
    tokens = console_tokens(text, player)
    result = {"command": "", "action": "/g", "value": None, "reset": False,
              "field": None, "tokens": tokens, "status": "incomplete", "message": "Type a command or use Tab for ideas.",
              "syntax": "help [command]", "allowed": [], "updates": {}, "text": text}
    if not tokens:
        return result
    first = tokens[0]["text"].lower()
    command = normalize_command_name(first)
    command_fragment = first[1:] if first.startswith("/") else first
    if command not in COMMANDS:
        possible = False
        for name in list(COMMANDS) + list(COMMAND_ALIASES):
            searchable = name[1:] if name.startswith("/") else name
            if searchable.startswith(command_fragment):
                possible = True
        if possible and len(tokens) == 1 and not text[-1].isspace():
            tokens[0]["state"] = "incomplete"
            result["message"] = "Tab completes the command."
        else:
            tokens[0]["state"] = "error"
            result["status"] = "error"
            matches = difflib.get_close_matches(command_fragment, list(COMMANDS) + list(COMMAND_ALIASES), n=1, cutoff=.55)
            result["message"] = "Command not found. Use help to list commands."
            if matches:
                name = normalize_command_name(matches[0])
                result["message"] = f"Command not found. Did you mean {name}?"
        return result
    result["command"] = command
    result["syntax"] = COMMANDS[command][1]
    result["field"] = COMMANDS[command][2]
    for token in tokens[1:]:
        if token.get("expression_error"):
            result["status"] = "error"
            result["message"] = token.get("expression_message", "Could not evaluate the expression.")
            return result
        if token.get("expression_incomplete"):
            result["status"] = "incomplete"
            result["message"] = token.get("expression_message", "Close the evaluation expression with ].")
            return result
        if token.get("placeholder_error"):
            token["state"] = "error"
            result["status"] = "error"
            result["message"] = "Unknown placeholder. Try %xp%, %xpneeded%, %level% or %gold%."
            return result
        if token.get("placeholder_incomplete"):
            if token is tokens[-1] and not text[-1].isspace():
                result["status"] = "incomplete"
                result["message"] = "Finish the %placeholder% name or use Tab."
            else:
                token["state"] = "error"
                result["status"] = "error"
                result["message"] = "Close the %placeholder% before continuing."
            return result
    if command in TOOL_COMMANDS:
        return analyze_tool_command(result, player)
    allowed = ["/s", "/a", "/d", "/g", "/r", "/?"]
    if command == "xp":
        allowed += ["/l", "/lu"]
    elif command == "level":
        allowed = ["/s", "/l", "/lu", "/r", "/g", "/?"]
    elif command == "skill":
        allowed += list(SKILL_FIELDS)
    elif command in ("player", "history", "clear", "undo", "exit", "help"):
        allowed = ["/?"]
    result["allowed"] = allowed
    errors = []
    incomplete = []
    flags = {}
    values = []
    help_target = None
    command_word = first[1:] if first.startswith("/") else first
    if first in ("/lu", "-lu") or command_word == "levelup":
        flags["/lu"] = tokens[0]
    for index in range(1, len(tokens)):
        token = tokens[index]
        word = token["value"].lower()
        if token.get("expression"):
            resolved = token.get("resolved_value")
            if resolved is None:
                values.append((0, token))
            elif isinstance(resolved, bool) or not isinstance(resolved, (int, float)):
                token["state"] = "error"
                errors.append("Evaluation expressions must produce a number.")
            elif isinstance(resolved, float) and not resolved.is_integer():
                token["state"] = "error"
                errors.append("This command needs a whole number.")
            else:
                values.append((int(resolved), token))
            continue
        if token.get("placeholder"):
            resolved = token.get("resolved_value")
            if resolved is None:
                values.append((0, token))
                continue
            if isinstance(resolved, int) and not isinstance(resolved, bool):
                values.append((resolved, token))
                continue
            if isinstance(resolved, str) and re.fullmatch(r"[+-]?\d+", resolved):
                values.append((int(resolved), token))
                continue
            token["state"] = "error"
            errors.append("This command needs a numeric player value.")
            continue
        if command == "help":
            target = normalize_command_name(word)
            if target in COMMANDS and help_target is None:
                help_target = target
                continue
        normalized = word
        if word.startswith("-") and not re.fullmatch(r"-\d+", word):
            normalized = "/" + word[1:]
        flag = FLAG_ALIASES.get(normalized, normalized)
        if flag in allowed:
            if flag in flags:
                token["state"] = "error"
                errors.append(f"{flag} is already supplied.")
            else:
                flags[flag] = token
        elif re.fullmatch(r"[+-]?\d+", word) and command not in ("help", "player", "history", "clear", "undo", "exit"):
            values.append((int(word), token))
        else:
            matches = []
            if command == "help":
                matches = list(COMMANDS) + list(COMMAND_ALIASES)
            else:
                matches = allowed.copy()
                for alias, canonical in FLAG_ALIASES.items():
                    if canonical in allowed:
                        matches.append(alias)
            possible = False
            for candidate in matches:
                if candidate.startswith(normalized):
                    possible = True
            if possible and index == len(tokens) - 1 and not text[-1].isspace():
                token["state"] = "incomplete"
                incomplete.append("Finish the word, or let Tab do the work.")
            else:
                token["state"] = "error"
                errors.append(f"Unknown argument: {token['text']}. Use {command} /?.")
    result["help_target"] = help_target
    result["reset"] = "/r" in flags
    actions = []
    for flag in ("/s", "/a", "/d", "/g", "/l", "/lu"):
        if flag in flags:
            actions.append(flag)
    if len(actions) > 1:
        for flag in actions:
            flags[flag]["state"] = "error"
        errors.append("Choose one action flag.")
    if actions:
        result["action"] = actions[0]
    elif values:
        result["action"] = "/s"
    elif "/r" in flags:
        result["action"] = "/r"
    if command == "level" and result["action"] == "/s":
        result["action"] = "/l"
    selectors = []
    for flag in SKILL_FIELDS:
        if flag in flags:
            selectors.append(flag)
    if len(selectors) > 1:
        for flag in selectors:
            flags[flag]["state"] = "error"
        errors.append("Choose one skill: /m, /k, /u or /t.")
    if selectors:
        result["field"] = SKILL_FIELDS[selectors[0]]
    if len(values) > 1:
        for _, token in values[1:]:
            token["state"] = "error"
        errors.append("Use one number.")
    if values:
        result["value"] = values[0][0]
    if "/?" in flags or command == "help":
        result["action"] = "help"
        result["message"] = "Press Enter for the details."
    elif command in ("player", "history", "clear", "undo", "exit"):
        result["action"] = command
        result["message"] = COMMANDS[command][0]
    else:
        action = result["action"]
        if command == "xp" and action == "/l":
            result["field"] = "level"
        if action == "/lu":
            result["field"] = "level"
        if result["reset"] and action not in ("/l", "/r"):
            flags["/r"]["state"] = "error"
            errors.append("Use /r alone, or with /l to clear XP at the chosen level.")
        if command == "skill" and not selectors and action != "/g":
            incomplete.append("Choose a skill: /m, /k, /u or /t.")
        if action in ("/s", "/a", "/d", "/l") and not values:
            incomplete.append("Enter a whole number.")
        if action in ("/g", "/lu", "/r") and values:
            values[0][1]["state"] = "error"
            errors.append(f"{action} does not take a number.")
        if values and action in ("/s", "/a", "/d", "/l"):
            minimum, maximum = COMMANDS[command][3:5]
            if result["field"] == "level":
                minimum, maximum = 1, CHARACTER_MAX_LEVEL
            value = result["value"]
            # Added/deducted amounts may be zero; validate the resulting value below.
            input_minimum = minimum
            if action in ("/a", "/d"):
                input_minimum = 0
            if value < input_minimum or (maximum is not None and action not in ("/a", "/d") and value > maximum):
                values[0][1]["state"] = "error"
                limit = f"{input_minimum} or more"
                if maximum is not None:
                    limit = f"{input_minimum}–{maximum}"
                errors.append(f"Use a whole number from {limit}.")
        if action == "/l":
            result["syntax"] = f"{command} /l <1-{CHARACTER_MAX_LEVEL}> [/r] · /r clears XP; omitted keeps XP."
        elif action == "/lu":
            result["syntax"] = f"{command} /lu · Advance one level and clear XP."
        elif action in ("/s", "/a", "/d"):
            selector = ""
            if selectors:
                selector = selectors[0] + " "
            value_hint = "<1-10>" if command == "skill" else "<amount>"
            result["syntax"] = f"{command} {selector}{action} {value_hint} · {FLAGS[action]}"
        result["message"] = "Ready when you are. Press Enter."
        if player is not None and not errors and not incomplete:
            field = result["field"]
            if action == "/lu":
                if player.level >= CHARACTER_MAX_LEVEL:
                    flags["/lu"]["state"] = "error"
                    errors.append(f"Already at level {CHARACTER_MAX_LEVEL}.")
                else:
                    result["updates"] = {"level": player.level + 1, "xp": 0}
            elif action != "/g" and field:
                value = result["value"]
                current = getattr(player, field)
                if action == "/a":
                    value = current + value
                elif action == "/d":
                    value = current - value
                elif action == "/r":
                    value = COMMANDS[command][3]
                minimum, maximum = COMMANDS[command][3:5]
                if field == "level":
                    minimum, maximum = 1, CHARACTER_MAX_LEVEL
                if value < minimum or (maximum is not None and value > maximum):
                    bad_token = flags.get(action, tokens[-1])
                    if values:
                        bad_token = values[0][1]
                    bad_token["state"] = "error"
                    errors.append(f"That would put {command} outside its allowed range.")
                else:
                    result["updates"][field] = value
                    if field == "level" and result["reset"]:
                        result["updates"]["xp"] = 0
    if errors:
        result["status"] = "error"
        result["message"] = errors[0]
    elif incomplete:
        result["status"] = "incomplete"
        result["message"] = incomplete[0]
    else:
        result["status"] = "valid"
    return result


def _console_suggestions(text, cursor=None):
    if cursor is None:
        cursor = len(text)
    expression_open = _console_expression_open_at(text, cursor)
    if expression_open is not None:
        return _console_expression_suggestions(text, cursor, expression_open)
    start = cursor
    end = cursor
    while start > 0 and not text[start - 1].isspace():
        start -= 1
    while end < len(text) and not text[end].isspace():
        end += 1
    fragment = text[start:cursor].lower()
    if fragment.startswith("%"):
        raw_token = text[start:end]
        if re.fullmatch(r"%[a-z_][a-z0-9_]*%", raw_token, re.IGNORECASE):
            return []
        if raw_token.count("%") == 1:
            return console_variable_suggestions(text, start, end, fragment[1:])
    first = text.split(maxsplit=1)[0].lower() if text.strip() else ""
    command = normalize_command_name(first)
    if command in TOOL_COMMANDS and cursor > len(text) - len(text.lstrip()) + len(first):
        return tool_command_suggestions(text, cursor)
    previous = text[:start].split()
    candidates = []
    used = set()
    if not previous:
        leading_slash = fragment.startswith("/")
        command_fragment = fragment[1:] if leading_slash else fragment
        for name in list(COMMANDS) + list(COMMAND_ALIASES):
            searchable = name[1:] if name.startswith("/") else name
            if searchable.startswith(command_fragment):
                canonical = COMMAND_ALIASES.get(name, name)
                if name in ("levelup", "/lu", "-lu"):
                    canonical = "/levelup" if leading_slash else "xp /lu"
                if leading_slash and not canonical.startswith("/"):
                    canonical = "/" + canonical
                if canonical not in candidates:
                    candidates.append(canonical)
    else:
        first = previous[0].lower()
        command = normalize_command_name(first)
        if command == "help":
            if len(previous) == 1:
                leading_slash = fragment.startswith("/")
                command_fragment = fragment[1:] if leading_slash else fragment
                for name in list(COMMANDS) + list(COMMAND_ALIASES):
                    searchable = name[1:] if name.startswith("/") else name
                    if searchable.startswith(command_fragment):
                        canonical = COMMAND_ALIASES.get(name, name)
                        if leading_slash and name in ("levelup", "/lu", "-lu"):
                            canonical = "/levelup"
                        if leading_slash and not canonical.startswith("/"):
                            canonical = "/" + canonical
                        if canonical not in candidates:
                            candidates.append(canonical)
        elif command in COMMANDS:
            analysis = analyze_command(text)
            used = set()
            for word in previous[1:]:
                normalized = word.lower()
                if normalized.startswith("-"):
                    normalized = "/" + normalized[1:]
                used.add(FLAG_ALIASES.get(normalized, normalized))
            normalized = fragment
            if fragment.startswith("-"):
                normalized = "/" + fragment[1:]
            for flag in analysis["allowed"]:
                if flag in used:
                    continue
                matches = flag.startswith(normalized)
                for alias, canonical in FLAG_ALIASES.items():
                    if canonical == flag and alias.startswith(normalized):
                        matches = True
                if matches:
                    # Help is an option before a subcommand, not its value.
                    if flag == "/?" and len(previous) > 1:
                        continue
                    if flag in ("/s", "/a", "/d", "/g", "/l", "/lu") and used & {"/s", "/a", "/d", "/g", "/l", "/lu"}:
                        continue
                    if flag in SKILL_FIELDS and used & set(SKILL_FIELDS):
                        continue
                    candidates.append(flag)
    # A typo still gets a usable Tab correction, alongside the red error.
    if not candidates and fragment:
        names = []
        if not previous or (len(previous) == 1 and normalize_command_name(previous[0]) == "help"):
            names = list(COMMANDS) + list(COMMAND_ALIASES)
            search_fragment = fragment[1:] if fragment.startswith("/") else fragment
            for name in difflib.get_close_matches(search_fragment, names, n=3, cutoff=.6):
                canonical = COMMAND_ALIASES.get(name, name)
                if not previous and name in ("levelup", "/lu", "-lu"):
                    canonical = "/levelup" if fragment.startswith("/") else "xp /lu"
                if not previous and fragment.startswith("/") and not canonical.startswith("/"):
                    canonical = "/" + canonical
                if canonical not in candidates:
                    candidates.append(canonical)
        elif command in COMMANDS and command != "help" and not re.fullmatch(r"[+-]?\d+", fragment):
            names = analysis["allowed"].copy()
            if len(previous) > 1:
                names = [name for name in names if name != "/?"]
            for alias, flag in FLAG_ALIASES.items():
                if flag in analysis["allowed"] and not (flag == "/?" and len(previous) > 1):
                    names.append(alias)
            for name in difflib.get_close_matches(normalized, names, n=3, cutoff=.6):
                flag = FLAG_ALIASES.get(name, name)
                if flag not in used and flag not in candidates:
                    candidates.append(flag)
    suggestions = []
    for candidate in candidates:
        # Hide completions that would make otherwise accepted flags conflict.
        if previous and normalize_command_name(previous[0]) != "help":
            if candidate == "/r" and used & {"/s", "/a", "/d", "/g", "/lu"}:
                continue
            if candidate in ("/s", "/a", "/d", "/g", "/lu") and "/r" in used:
                continue
        tail = text[end:]
        separator = " "
        if tail.startswith(" "):
            separator = ""
        completed = text[:start] + candidate + separator + tail
        description = FLAGS.get(candidate)
        candidate_command = normalize_command_name(candidate)
        if candidate.lstrip("/") in ("xp /lu", "levelup"):
            description = FLAGS["/lu"]
        elif candidate_command in COMMANDS:
            description = COMMANDS[candidate_command][0]
        suggestions.append({"word": candidate, "text": completed,
                            "cursor": start + len(candidate) + len(separator), "description": description})
    return suggestions


def completion_word(flag, command):
    words = {"/s": "set", "/a": "add", "/d": "deduct", "/g": "get", "/r": "reset",
             "/l": "level", "/lu": "levelup", "/?": "help", "/c": "create",
             "/m": "main", "/k": "skill", "/u": "ultimate", "/t": "talent"}
    if command in ("equip", "item"):
        for key, slot in GEAR_SLOTS.items():
            words[key] = slot[0].lower()
    elif command == "profile":
        words["/l"] = "list"
    return words.get(flag, flag)


def _console_expression_open_at(text, cursor):
    stack = []
    quote = None
    escaped = False
    for index, char in enumerate(text[:cursor]):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "[":
            stack.append(index)
        elif char == "]" and stack:
            stack.pop()
    return stack[-1] if stack else None


def _console_expression_suggestions(text, cursor, opening):
    start = cursor
    end = cursor
    allowed = lambda char: char.isalnum() or char in "_%."
    while start > opening + 1 and allowed(text[start - 1]):
        start -= 1
    while end < len(text) and allowed(text[end]):
        end += 1
    fragment = text[start:cursor]
    raw = text[start:end]
    if fragment.startswith("%"):
        prefix = fragment[1:]
        if prefix and (not (prefix[0].isalpha() or prefix[0] == "_") or not re.fullmatch(r"[a-z_][a-z0-9_]*", prefix, re.IGNORECASE)):
            return []
        complete = re.fullmatch(r"%([a-z_][a-z0-9_]*)%", raw, re.IGNORECASE)
        if complete and complete.group(1).lower() in CONSOLE_VARIABLES and cursor == end:
            return []
        if raw.count("%") > 1:
            return []
        choices = []
        tail = text[end:]
        for name in matching_console_variables(prefix, numeric_only=True):
            replacement = f"%{name}%"
            choices.append({
                "word": replacement,
                "text": text[:start] + replacement + tail,
                "cursor": start + len(replacement),
                "description": CONSOLE_VARIABLE_DESCRIPTIONS[CONSOLE_VARIABLES[name]] + ".",
            })
        return choices
    prefix = fragment.lower()
    if not prefix.startswith("player.") or prefix == "player.":
        return []
    current = prefix[len("player."):]
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", current, re.IGNORECASE):
        return []
    choices = []
    tail = text[end:]
    for name, field in _CONSOLE_EXPRESSION_FIELDS.items():
        candidate = "player." + name
        if name.startswith(current) and candidate != raw:
            choices.append({
                "word": candidate,
                "text": text[:start] + candidate + tail,
                "cursor": start + len(candidate),
                "description": CONSOLE_VARIABLE_DESCRIPTIONS.get(field, field.replace("_", " ").title()) + ".",
            })
    return choices


def console_suggestions(text, cursor=None):
    from Scripts import functions as api
    if cursor is None:
        cursor = len(text)
    suggestions = _console_suggestions(text, cursor)
    if _console_expression_open_at(text, cursor) is not None:
        return suggestions
    settings = vars(api).get("setting")
    if getattr(settings, "console_autocomplete_type", "Slashes") != "Words":
        return suggestions
    start = cursor
    end = cursor
    for token in console_tokens(text):
        if token["start"] <= cursor <= token["end"]:
            start, end = token["start"], token["end"]
            break
    fragment = text[start:cursor]
    if fragment.startswith(("/", "-")):
        return suggestions
    prefix = text[:start].split()
    command = normalize_command_name(prefix[0]) if prefix else ""
    for suggestion in suggestions:
        word = suggestion["word"]
        if word == "xp /lu" and not prefix:
            word = "levelup"
        elif word.startswith("/"):
            word = completion_word(word, command)
        elif word.startswith("%"):
            continue
        else:
            continue
        tail = text[end:]
        separator = "" if tail.startswith(" ") else " "
        suggestion["word"] = word
        suggestion["text"] = text[:start] + word + separator + tail
        suggestion["cursor"] = start + len(word) + len(separator)
    return suggestions


def _console_help_words(lines, command):
    from Scripts import functions as api

    setting = vars(api).get("setting")
    if getattr(setting, "console_autocomplete_type", "Slashes") == "Words":
        lines = [re.sub(r"(?<![\w/])(/[a-z?]+)(?![\w/])",
                        lambda match: completion_word(match.group(), command), line)
                 for line in lines]
    if not getattr(setting, "console_wrap_help", True):
        return lines
    width = max(10, shutil.get_terminal_size(fallback=(126, 36)).columns - 9)
    wrapped = lines[:1]
    for line in lines[1:]:
        wrapped.extend(textwrap.wrap(line, width=width, subsequent_indent="    ",
                                     replace_whitespace=False, break_on_hyphens=False) or [""])
    return wrapped


def console_help(command=None):
    lines = []
    if command is None or command == "help":
        lines.append("Commands · Use help <command> or <command> /? for details.")
        lines.append("Wrap math in [] to evaluate it, e.g. [player.level*2] or [%level%*2].")
        for name, info in COMMANDS.items():
            lines.append(f"  {name:<9} {info[0]}")
        return _console_help_words(lines, command)
    info = COMMANDS[command]
    lines = [f"{command} · {info[0]}", "Syntax: " + info[1], ""]
    if command in TOOL_EXAMPLES:
        lines += TOOL_EXAMPLES[command]
    elif command == "xp":
        lines += ["xp /s 500       Set current XP to 500; xp 500 also works.",
                  "xp /a 50        Add 50 XP. /d deducts without going below zero.",
                  "xp /l 100       Set level 100 and keep the current XP amount.",
                  "xp /l /r 100    Set level 100 and clear XP. Flag order does not matter.",
                  "xp /lu          Advance exactly one level; XP becomes zero.",
                  "xp /r           Clear XP at the current level.",
                  "xp /g           Show XP, level and the next-level requirement.",
                  "Setting XP does not spend it here; normal progression runs when you leave."]
    elif command == "level":
        lines += ["level /s 50     Set level 50 and keep XP.", "level /s /r 50  Set level 50 and clear XP.",
                  "level /lu       Advance one level and clear XP.", "Level changes recalculate the existing XP requirement curve."]
    elif command == "skill":
        lines += ["skill /m /s 5   Set main attack level to 5.", "skill /k /s 5   Set skill level to 5.",
                  "skill /u /s 5   Set ultimate level to 5.", "skill /t /s 5   Set talent level to 5.",
                  "skill /m /a 1   Add one level. All skill levels stay between 1 and 10.",
                  "skill /m /r     Reset main attack to level 1.", "skill           Show all four skill levels."]
    elif info[2] is not None:
        lines += [f"{command} /s 100   Set to 100; {command} 100 also works.",
                  f"{command} /a 10    Add 10.", f"{command} /d 10    Deduct 10; the result cannot be negative.",
                  f"{command} /r       Reset to zero.", f"{command} /g       Show the current value."]
    return _console_help_words(lines, command)


def execute_console_command(text, player, history=(), *, analysis=None):
    if analysis is None:
        analysis = analyze_command(text, player)
    result = {"ok": False, "lines": [], "exit": False, "clear": False}
    if analysis["status"] != "valid":
        if analysis["command"]:
            result["lines"] = [analysis["message"], "Syntax: " + analysis["syntax"]]
        elif analysis["tokens"]:
            result["lines"] = ["Command not found. Use help to list commands."]
        else:
            result["lines"] = [analysis["message"]]
        return result
    command, action = analysis["command"], analysis["action"]
    if command in TOOL_COMMANDS and action != "help":
        return execute_tool_command(analysis, player)
    if action == "help":
        target = command
        if command == "help":
            target = analysis["help_target"]
        result["lines"] = console_help(target)
    elif action == "exit":
        result["exit"] = True
    elif action == "clear":
        result["clear"] = True
    elif action == "undo":
        result["lines"] = ["Use undo from the console to restore the latest edit."]
    elif action == "history":
        for number, line in enumerate(history[-30:], max(1, len(history) - 29)):
            result["lines"].append(f"{number:>3}  {line}")
        if not result["lines"]:
            result["lines"] = ["No commands in history."]
    elif action == "player":
        for name in ("level", "xp", "gold", "gems", "dust", "potions"):
            result["lines"].append(f"{name:<9} {getattr(player, COMMANDS[name][2])}")
        for flag, field in SKILL_FIELDS.items():
            result["lines"].append(f"skill {flag}  {getattr(player, field)}")
    elif command == "skill" and action == "/g" and analysis["field"] is None:
        for flag, field in SKILL_FIELDS.items():
            result["lines"].append(f"skill {flag}  {getattr(player, field)}")
    else:
        updates = analysis["updates"]
        if updates:
            if "level" in updates:
                needed = 25
                for previous_level in range(2, min(updates["level"] + 1, CHARACTER_MAX_LEVEL)):
                    needed = round(needed + 15 + previous_level / 4)
                updates["xpneeded"] = needed
            before = vars(player).copy()
            try:
                for field, value in updates.items():
                    setattr(player, field, value)
                player.save()
            except (OSError, ValueError) as error:
                vars(player).clear()
                vars(player).update(before)
                result["lines"] = [f"Could not save player data: {error}. No in-memory changes kept."]
                return result
        if command == "xp":
            if action == "/l":
                sentence = f"Your level is now {player.level}. Your EXP is {player.xp}/{player.xpneeded}."
            elif action == "/lu":
                sentence = f"You advanced to level {player.level}. Your EXP is now 0."
            else:
                sentence = f"Your EXP now sits at {player.xp}/{player.xpneeded} at level {player.level}."
        elif command == "level":
            if action == "/lu":
                sentence = f"You advanced to level {player.level}. Your EXP is now 0."
            elif analysis["reset"]:
                sentence = f"Your level is now {player.level}. Your EXP has been reset to 0."
            else:
                sentence = f"Your level is now {player.level}."
        elif command == "skill":
            skill_names = {"skill_main": "main attack", "skill_skill": "skill",
                           "skill_ult": "ultimate", "skill_talent": "talent"}
            field = analysis["field"]
            sentence = f"Your {skill_names[field]} level is now {getattr(player, field)}."
        else:
            field = analysis["field"]
            labels = {"money": "gold", "dust": "magic dust"}
            value = getattr(player, field)
            if field == "gems":
                sentence = f"Your gems are now {value}."
            elif field == "healing_potions":
                sentence = f"Your healing potion count is now {value}."
            else:
                sentence = f"Your {labels.get(field, command)} is now {value}."
        result["lines"] = [sentence]
        if updates:
            result["lines"][0] = "Saved · " + result["lines"][0]
    result["ok"] = True
    return result



def _console_file_scope(analysis):
    from Scripts import functions as api
    command = analysis["command"]
    if command not in TOOL_COMMANDS:
        return ("Player",)
    if command == "name":
        return ("General/playername.txt", f"Profiles/slot-{api.profiles.active}.zip")
    if command in ("equip", "item"):
        return ("Items",)
    if command == "fragment":
        return ("Items/Fragments",)
    if command in ("setting", "bind"):
        return ("Settings",)
    if command == "backup":
        return ("Settings/Backups",)
    # Profile switching can replace the complete working save and slot archives.
    return None


def console_files(player, include_backups=False, *, scope=None, reuse=None, stamps=None):
    from Scripts import functions as api
    from pathlib import Path
    player_path = getattr(player, "_path", None)
    if not isinstance(player_path, (str, Path)):
        return {}
    root = api.PROJECT_ROOT.resolve()
    if Path(player_path).resolve() != root / "Player" / "data.txt":
        return {}
    files = {}
    paths = []
    for relative in scope if scope is not None else ("Player", "Items", "Settings", "Profiles", "General/playername.txt"):
        path = root / relative
        if path.is_symlink():
            continue
        if path.is_file():
            paths.append(path)
        elif path.is_dir():
            for directory, folders, names in os.walk(path, followlinks=False):
                folders[:] = [name for name in folders if not (Path(directory) / name).is_symlink()
                              and name != "Deleted" and (name != "Backups" or include_backups)]
                paths.extend(Path(directory) / name for name in names)
    for path in paths:
        relative = path.relative_to(root)
        if path.is_symlink() or not path.is_file() or path.suffix not in (".txt", ".json", ".zip"):
            continue
        if "Backups" in relative.parts and (not include_backups or not path.name.startswith("manual-")):
            continue
        stat = path.stat()
        stamp = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_mode)
        if reuse is not None and relative in reuse and stamps is not None and stamps.get(relative) == stamp:
            files[relative] = reuse[relative]
        else:
            files[relative] = (path.read_bytes(), stat.st_mode & 0o777)
        if stamps is not None:
            stamps[relative] = stamp
    return files


def _console_restore_file(path, content):
    """Restore one undo entry atomically, including its original permissions."""
    import tempfile
    from pathlib import Path
    if content is None:
        path.unlink(missing_ok=True)
        return
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content[0])
        os.chmod(temporary, content[1])
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _console_runtime_snapshot(player):
    from copy import deepcopy
    from Scripts import functions as api
    snapshots = [(player, deepcopy(vars(player)))]
    seen = {id(player)}
    for name in ("setting", "bind", "profiles", "game", "item", "armor", "head", "fragment",
                 "fragment_bracelet", "fragment_necklace", "fragment_ring"):
        obj = vars(api).get(name)
        if obj is not None and id(obj) not in seen:
            seen.add(id(obj))
            # Keep references to the settings owner and current expedition intact.
            values = vars(obj).copy() if name in ("bind", "game") else deepcopy(vars(obj))
            snapshots.append((obj, values))
    return snapshots


def run_console_edit(command, player, history, undo_stack):
    from Scripts import functions as api
    from pathlib import Path
    analysis = analyze_command(command, player)
    if analysis["status"] == "valid" and analysis["action"] == "undo":
        if not undo_stack:
            return {"ok": False, "lines": ["There is no console edit to undo."], "exit": False, "clear": False}
        previous, current, old_player, session = undo_stack[-1]
        root = api.PROJECT_ROOT.resolve()
        try:
            for relative, expected in current.items():
                path = root / relative
                if path.is_symlink():
                    return {"ok": False, "lines": [f"Cannot undo: {relative} is a symlink."], "exit": False, "clear": False}
                actual = (path.read_bytes(), path.stat().st_mode & 0o777) if path.is_file() else None
                if actual != expected:
                    return {"ok": False, "lines": [f"Cannot undo: {relative} changed since the command."], "exit": False, "clear": False}
        except OSError as error:
            return {"ok": False, "lines": [f"Cannot verify undo files: {error}"], "exit": False, "clear": False}
        runtime = _console_runtime_snapshot(player)
        restored = []
        try:
            for relative, content in previous.items():
                _console_restore_file(root / relative, content)
                restored.append(relative)
            if getattr(player, "_path", None):
                player.load()
                name = root / "General" / "playername.txt"
                if name.exists():
                    player.name = name.read_text().strip()
                owner = vars(api).get("setting")
                if owner is not None:
                    owner.load()
                    api.load_binds()
                store = vars(api).get("profiles")
                if store is not None and store.manifest.exists():
                    store.active = store._slot(json.loads(store.manifest.read_text())["active"])
                api.refresh_player_core_stats()
                if session is not None:
                    owner.inventory_last_selections = session["inventory_selections"]
                    api.game.expedition = session["expedition"]
                api.sound("REFRESH_AUDIO")
            else:
                for name, value in old_player.items():
                    setattr(player, name, value)
                player.save()
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
            rollback_errors = []
            for relative in restored:
                try:
                    _console_restore_file(root / relative, current[relative])
                except OSError as rollback_error:
                    rollback_errors.append(f"{relative}: {rollback_error}")
            for obj, values in runtime:
                vars(obj).clear()
                vars(obj).update(values)
            details = "; rollback incomplete: " + "; ".join(rollback_errors) if rollback_errors else ""
            return {"ok": False, "lines": [f"Undo failed: {error}{details}"], "exit": False, "clear": False}
        undo_stack.pop()
        return {"ok": True, "lines": ["Undid the latest edit."], "exit": False, "clear": False}
    # A chosen chest changes no file, so there is nothing to undo.
    mutating = analysis["status"] == "valid" and analysis["command"] != "chest" and (bool(analysis.get("updates")) or
        analysis["command"] in TOOL_COMMANDS and analysis["action"] in ("/s", "/r", "/a", "/c"))
    try:
        include_backups = analysis["command"] == "backup"
        scope = _console_file_scope(analysis) if mutating else None
        stamps = {}
        before = console_files(player, include_backups, scope=scope, stamps=stamps) if mutating else {}
    except OSError as error:
        return {"ok": False, "lines": [f"Cannot prepare undo: {error}"], "exit": False, "clear": False}
    fields = getattr(player, "_persistent_fields", {})
    if not fields:
        fields = {name: None for name in ("level", "xp", "xpneeded", "money", "gems", "dust", "healing_potions", "skill_main", "skill_skill", "skill_ult", "skill_talent")}
    old_player = {name: getattr(player, name) for name in fields if hasattr(player, name)}
    session = None
    if mutating and analysis["command"] == "profile":
        owner = vars(api).get("setting")
        game = vars(api).get("game")
        if owner is not None and game is not None:
            session = {"inventory_selections": dict(owner.inventory_last_selections),
                       "expedition": getattr(game, "expedition", None)}
    result = execute_console_command(command, player, history, analysis=analysis)
    if mutating and result["ok"]:
        try:
            after = console_files(player, include_backups, scope=scope, reuse=before, stamps=stamps)
        except OSError as error:
            undo_stack.clear()
            result["lines"].append(f"Saved, but undo is unavailable: {error}")
            return result
        changed = set(before) | set(after)
        changed = {path for path in changed if before.get(path) != after.get(path)}
        old_values = {path: before.get(path) for path in changed}
        new_values = {path: after.get(path) for path in changed}
        if changed or any(getattr(player, name, None) != value for name, value in old_player.items()):
            undo_stack.append((old_values, new_values, old_player, session))
            del undo_stack[:-20]
    return result




def format_console_result(command, result):
    from Scripts.functions import bold, reset, xb, xf, xlred, xlorange, xlyellow, xc

    if result["ok"]:
        accent = xb
        heading = "Ran "
    else:
        accent = xlred
        heading = "Error running "
    lines = ["", f"{accent}{bold}· {reset}{xf}{bold}{heading}{accent}{command}{reset}"]
    tokens = console_tokens(command)
    first = tokens[0]["value"].lower() if tokens else ""
    is_help = normalize_command_name(first) == "help"
    if not is_help:
        for token in tokens[1:]:
            if not token["text"].startswith(('"', "'")) and token["value"].lower() in ("/?", "-?", "/help", "-help", "help", "?"):
                is_help = True
                break

    if is_help and result["ok"]:
        body = list(result["lines"])
        first_line = body.pop(0) if body else ""
        if first_line.startswith("Commands ·"):
            title = "[?] Available commands:"
            detail = first_line.partition("·")[2].strip()
            general_help = True
        elif " · " in first_line:
            target, detail = first_line.split(" · ", 1)
            title = f"[?] Command help for {target}:"
            general_help = False
        else:
            title = "[?] Command help:"
            detail = first_line
            general_help = False
        lines.append(f"{xlorange}{bold}{title}{reset}")
        if detail:
            from Scripts import functions as api
            setting = vars(api).get("setting")
            width = max(10, shutil.get_terminal_size(fallback=(126, 36)).columns - 5)
            details = textwrap.wrap(detail, width=width, break_on_hyphens=False) if getattr(setting, "console_wrap_help", True) else [detail]
            lines.extend(f"{xf}    {part}{reset}" for part in details)
        for line in body:
            if not line:
                continue
            match = re.match(r"^(\s*)([a-z_]+)(?=\s|$)", line)
            if match and match.group(2) in COMMANDS:
                line = match.group(1) + xlyellow + match.group(2) + xf + line[match.end():]
            line = re.sub(r"(?<![\w/])(/[a-z?]+)", lambda match: xlyellow + match.group(1) + xf, line)
            if line.startswith("Syntax:"):
                lines.append(f"{xf}    {xlyellow}Syntax:{xf}{line[len('Syntax:'):]}")
            elif general_help:
                lines.append(f"{xf}    {line}{reset}")
            else:
                lines.append(f"{xf}    -> {line}{reset}")
        return lines

    body = list(result["lines"])
    if result["ok"]:
        if body and body[0].startswith("Saved, but runtime refresh failed:"):
            lines.append(f"{xc}{bold}[^>] Warning!{reset}")
            for line in body:
                lines.append(f"{xlred}    -> {line}{reset}")
        elif body and body[0].startswith("Saved · "):
            body[0] = body[0][len("Saved · "):]
            detail = re.sub(r"\d+", lambda match: xb + bold + match.group() + reset + xf, body[0])
            lines.append(f"{xb}{bold}[*]{reset}{xf} Success! {detail}{reset}")
            for line in body[1:]:
                detail = re.sub(r"\d+", lambda match: xb + bold + match.group() + reset + xf, line)
                lines.append(f"{xf}    {detail}{reset}")
        elif command == "player":
            lines.append(f"{xb}{bold}[*]{reset}{xf} Player statistics:{reset}")
            for line in body:
                detail = re.sub(r"\d+", lambda match: xb + bold + match.group() + reset + xf, line)
                lines.append(f"{xf}    {detail}{reset}")
        elif body:
            detail = re.sub(r"\d+", lambda match: xb + bold + match.group() + reset + xf, body[0])
            lines.append(f"{xb}{bold}[*]{reset}{xf} {detail}{reset}")
            for line in body[1:]:
                detail = re.sub(r"\d+", lambda match: xb + bold + match.group() + reset + xf, line)
                lines.append(f"{xf}    {detail}{reset}")
    elif body:
        detail = re.sub(r"\d+", lambda match: xlred + bold + match.group() + reset + xf, body[0])
        lines.append(f"{xlred}{bold}[×]{reset}{xf} {detail}{reset}")
        for line in body[1:]:
            if line.startswith("Syntax:"):
                lines.append(f"{xf}    -> Please refer to {first} /? for more information.{reset}")
                detail = re.sub(r"\d+", lambda match: xlred + bold + match.group() + reset + xf, line)
                lines.append(f"{xf}       {detail}{reset}")
            else:
                detail = re.sub(r"\d+", lambda match: xlred + bold + match.group() + reset + xf, line)
                lines.append(f"{xf}    -> {detail}{reset}")
    return lines


@contextmanager
def console_undo_keys():
    # Let Ctrl+Z reach the console without changing Ctrl+C behavior.
    if os.name == "nt" or not getattr(sys.stdin, "isatty", lambda: False)():
        yield
        return
    import termios
    from Scripts import console_input
    try:
        descriptor = sys.stdin.fileno()
        console_input._ensure_raw_mode(descriptor)
        attributes = termios.tcgetattr(descriptor)
        previous = attributes[6][termios.VSUSP]
        attributes[6][termios.VSUSP] = b"\x00"
        termios.tcsetattr(descriptor, termios.TCSANOW, attributes)
    except (OSError, ValueError, AttributeError, termios.error):
        yield
        return
    try:
        yield
    finally:
        try:
            attributes = termios.tcgetattr(descriptor)
            attributes[6][termios.VSUSP] = previous
            termios.tcsetattr(descriptor, termios.TCSANOW, attributes)
        except (OSError, ValueError, termios.error):
            pass


@contextmanager
def console_terminal_cursor():
    from Scripts.functions import cursor
    visible = getattr(sys.stdout, "isatty", lambda: False)()
    if visible:
        cursor(True)
    try:
        yield
    finally:
        if visible:
            cursor(False)


def console_result_sound(result):
    from Scripts import functions as api

    if not getattr(vars(api).get("setting"), "console_feedback_sounds", False):
        return
    api.sound(random.choice(("equip_1", "equip_2", "equip_3")) if result["ok"] else "error2")


def console_edit_preview(analysis, player):
    from Scripts import functions as api

    if analysis["status"] != "valid":
        return []
    changes = [(field, getattr(player, field), value)
               for field, value in analysis.get("updates", {}).items()]
    command, action = analysis["command"], analysis["action"]
    field = analysis.get("field")
    if command == "name" and action == "/s":
        changes.append(("name", getattr(player, "name", "Player"), analysis["prepared"]))
    elif command in ("setting", "bind") and action in ("/s", "/r") and field:
        owner = vars(api).get("setting")
        if owner is not None:
            changes.append((field, getattr(owner, field), analysis["prepared"]))
    elif command == "item" and action == "/s":
        changes.append((field, analysis["previous_value"], analysis["prepared"]))
    elif command == "equip" and action in ("/s", "/r") and analysis.get("slot"):
        slot = analysis["slot"]
        path = api.PROJECT_ROOT / "Items" / GEAR_SLOTS[slot][2]
        try:
            current = path.read_text(encoding="utf-8").strip() if path.exists() else "none"
            proposed = analysis["item_id"] if action == "/s" else "none"
            changes.append((GEAR_SLOTS[slot][0].lower(), current, proposed))
        except OSError:
            pass
    elif command == "profile" and action == "/s":
        store = vars(api).get("profiles")
        if store is not None:
            changes.append(("profile slot", store.active, analysis["prepared"]))
    elif command == "fragment" and action == "/a":
        count = sum(1 for _ in (api.PROJECT_ROOT / "Items" / "Fragments").glob("item*.txt"))
        changes.append(("fragments", count, count + analysis["prepared"]))
    elif command == "backup" and action == "/c":
        changes.append(("manual backup", "—", analysis["prepared"] or "new backup"))
    return changes


def console_history_matches(history, query):
    return [command for command in dict.fromkeys(reversed(history))
            if query.casefold() in command.casefold()]


@contextmanager
def console_history_keys():
    from Scripts import console_input

    previous = console_input._posix_ctrl_h_enabled
    console_input._posix_ctrl_h_enabled = True
    try:
        yield
    finally:
        console_input._posix_ctrl_h_enabled = previous


def _console_syntax_hint(analysis, command_input, suggestions, setting):
    hint = analysis["syntax"].split(" · ", 1)[0]
    command_name = analysis["command"]
    typed_flags = []
    for token in analysis["tokens"][1:]:
        word = token["value"].lower()
        if word.startswith("-"):
            word = "/" + word[1:]
        typed_flags.append(FLAG_ALIASES.get(word, word))
    if not command_name:
        hint = ""
        if suggestions and suggestions[0]["text"].startswith(command_input):
            completed_command = normalize_command_name(suggestions[0]["word"].split()[0])
            if completed_command in COMMANDS:
                hint = COMMANDS[completed_command][1].split(" · ", 1)[0]
                if hint.startswith(completed_command):
                    hint = hint[len(completed_command):].lstrip()
    else:
        hint_parts = hint.split()
        if hint_parts and COMMAND_ALIASES.get(hint_parts[0].lower(), hint_parts[0].lower()) == command_name:
            hint_parts.pop(0)
        for flag in typed_flags:
            for index, part in enumerate(hint_parts):
                expected = part.strip("[]").lower()
                expected = FLAG_ALIASES.get(expected, expected)
                if flag == expected:
                    hint_parts.pop(index)
                    break
        hint = " ".join(hint_parts)
    action = analysis["action"]
    if command_name == "skill":
        selected_skill = any(flag in SKILL_FIELDS for flag in typed_flags)
        selected_action = next((flag for flag in typed_flags if flag in ("/s", "/a", "/d", "/g", "/r", "/lu")), None)
        if selected_skill and selected_action is None:
            hint = "/s|/a|/d|/r|/g"
        elif selected_skill and selected_action in ("/s", "/a", "/d") and analysis.get("value") is None:
            hint = "<1-10>"
        elif selected_skill and selected_action is not None:
            hint = ""
    if analysis.get("value") is not None:
        hint = ""
    if command_name == "help" and len(analysis["tokens"]) > 1:
        hint = ""
    if command_name in TOOL_COMMANDS:
        arguments = analysis.get("args", [])
        slot = analysis.get("slot")
        hint = ""
        if command_name in ("equip", "item") and not slot:
            hint = "</w|/h|/a|/b|/n|/i>"
        elif command_name == "equip" and action == "/s" and not arguments:
            hint = "<item id>"
        elif command_name == "item" and action == "/s":
            hint = "<field> <value>" if not arguments else "<value>" if len(arguments) == 1 else ""
        elif command_name in ("setting", "bind") and action == "/s":
            hint = "<name> <value>" if not arguments else "<value>" if len(arguments) == 1 else ""
        elif command_name == "name" and action == "/s" and not arguments:
            hint = "<name>"
        elif command_name == "fragment" and action == "/a" and not arguments:
            hint = "<1–999>"
        elif command_name == "profile" and action == "/s" and not arguments:
            hint = "<1–5>"
        elif command_name == "backup" and action == "/c" and not arguments:
            hint = '["name"]'
    if getattr(setting, "console_autocomplete_type", "Slashes") == "Words":
        hint = re.sub(r"/[a-z?]+", lambda match: completion_word(match.group(), command_name), hint)
    return hint


@console_undo_keys()
@console_terminal_cursor()
@console_history_keys()
@backed(den, pace=1 / 6)
def internal_modify_beta():
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.functions import bold, cls, game, player, reset, rgback, setting, shine, unbold, visible_len, x7, xa, xb, xb8, xe, xf, xlred, xlyellow

    # Keep the existing 31 output rows, prompt at 34 and status at 36.
    output = []
    rendered = [None] * 36
    command_input = ""
    cursor = 0
    scroll = 0
    history = list(getattr(game, "console_history", []))[-100:]
    history_position = len(history)
    undo_stack = getattr(game, "console_undo", [])
    game.console_undo = undo_stack
    draft = ""
    tab_choices = []
    tab_position = -1
    notice = ""
    history_search = None
    history_selection = 0
    analysis = analyze_command(command_input, player)
    suggestions = console_suggestions(command_input, cursor) if getattr(setting, "console_autocomplete", True) else []
    colors = {"valid": xa, "incomplete": xlyellow, "error": xlred}
    cls()
    while True:
        width = max(20, shutil.get_terminal_size(fallback=(126, 36)).columns)
        status_icon = f"{xb}●{reset} "
        default_status = f"{xe}Battles of Bench {xf}· {x7}{VERSION_LABEL}{xf}"
        if not command_input:
            player_name = getattr(player, "name", "Player")
            level = getattr(player, "level", 0)
            xp = getattr(player, "xp", 0)
            xp_needed = getattr(player, "xpneeded", 0)
            gold = getattr(player, "money", 0)
            default_status += f" · {xf}{player_name}{x7} · {x7}Lv {xf}{level}{x7} · {x7}XP {xf}{xp}/{xp_needed}{x7} · {x7}Gold {xf}{gold}{xf}"
        default_status += f" · {xb}{os.getcwd()}{reset}"
        rows = [""] * 36
        end = len(output) - scroll
        visible_output = output[max(0, end - 31):end]
        first_row = 31 - len(visible_output)
        for index, line in enumerate(visible_output, first_row):
            rows[index] = line
        choices = suggestions
        if tab_choices:
            choices = tab_choices
        if command_input and choices and scroll == 0:
            choice_start = 0
            if tab_position >= 10:
                choice_start = tab_position - 9
            visible_choices = choices[choice_start:choice_start + 10]
            choice_label_width = max(10, max((sum(cell_width(char) for char in choice["word"]) for choice in choices), default=10))
            suggestion_start = 32 - len(visible_choices)
            rows[suggestion_start - 1] = ""
            for index, choice in enumerate(visible_choices):
                marker = "·"
                if tab_choices and choice_start + index == tab_position:
                    marker = "▶"
                shade = round(18 + 76 * (index + 1) / (len(visible_choices) + 1))
                background = rgback(shade, shade, shade)
                label = choice["word"]
                padding = " " * (choice_label_width - sum(cell_width(char) for char in label) + 2)
                rows[suggestion_start + index] = f"{background}{xe}{marker} {bold}{label}{unbold}{xf}{background}{padding}{choice['description']}{reset}"
        # Scroll long input horizontally while keeping the insertion cursor visible.
        start = 0
        used = sum(cell_width(char) for char in command_input[:cursor])
        preview_widths = {}
        for token in analysis["tokens"]:
            if (token.get("placeholder") or token.get("expression")) and "resolved_value" in token:
                preview = _format_number(token["resolved_value"])
                preview_widths[token["start"]] = sum(cell_width(char) for char in "=" + preview)
                if token["end"] < cursor:
                    used += preview_widths[token["start"]]
        available = max(4, width - 5)
        while used > available and start < cursor:
            used -= cell_width(command_input[start])
            start += 1
            for token in analysis["tokens"]:
                if (token.get("placeholder") or token.get("expression")) and token["start"] < start and token["end"] < cursor:
                    preview_width = preview_widths.get(token["start"], 0)
                    if preview_width:
                        used -= preview_width
                        preview_widths[token["start"]] = 0
        styled = []
        for index in range(start, len(command_input)):
            color = xf
            active_token = None
            for token in analysis["tokens"]:
                if token["start"] <= index < token["end"]:
                    active_token = token
                    if token["state"] != "valid":
                        color = colors[token["state"]]
                    elif token.get("placeholder") or token.get("expression"):
                        color = xe
                    elif token is analysis["tokens"][0]:
                        color = xlyellow
                    elif re.fullmatch(r"[+-]?\d+", token["text"]):
                        color = xa
                    else:
                        color = xb
                    break
            styled.append(color + xb8 + command_input[index])
            if (active_token and index + 1 == active_token["end"]
                    and (active_token.get("placeholder") or active_token.get("expression"))
                    and "resolved_value" in active_token and active_token["start"] >= start):
                preview = _format_number(active_token["resolved_value"])
                styled.append(x7 + xb8 + "=" + xlyellow + bold + preview + unbold)
        if command_input:
            hint = _console_syntax_hint(analysis, command_input, suggestions, setting)
            completion = ""
            if cursor == len(command_input) and suggestions:
                candidate = suggestions[0]["text"]
                if candidate.startswith(command_input):
                    completion = candidate[len(command_input):].rstrip()
            if completion:
                completed = suggestions[0]["text"]
                completed_analysis = analyze_command(completed, player)
                hint = _console_syntax_hint(completed_analysis, completed, [], setting)
            shine_offset = 0 if getattr(setting, "reduce_motion", False) else time.monotonic() / 4
            separator = "" if (completion or command_input).endswith(" ") else " "
            ghost_text = completion + (separator + hint if hint else "")
            ghost = shine(ghost_text, offset=shine_offset, color=(255, 255, 255), start_color=(148, 148, 148), italics=False) if ghost_text else ""
            rows[33] = xb8 + colors[analysis["status"]] + "› " + "".join(styled) + ghost + reset
        else:
            shine_offset = 0 if getattr(setting, "reduce_motion", False) else time.monotonic() / 4
            hint = shine("type a command...", offset=shine_offset, color=(255, 255, 255), start_color=(148, 148, 148), italics=False)
            rows[33] = xb8 + xlyellow + "› " + hint + reset
        if getattr(setting, "console_edit_preview", True):
            changes = console_edit_preview(analysis, player)
            if changes:
                preview = " · ".join(f"{field}: {before} → {after}" for field, before, after in changes)
                rows[32] = x7 + "Preview · " + xe + preview + reset
        history_matches = []
        history_query_display = ""
        if history_search is not None:
            choices = []
            rows[32] = ""
            history_matches = console_history_matches(history, history_search)
            history_selection = min(history_selection, max(0, len(history_matches) - 1))
            rows[:31] = [""] * 31
            rows[0] = xe + bold + "Command history" + reset
            history_query_display = history_search[-max(1, width - 10):]
            rows[2] = xf + "Search: " + xe + history_query_display + reset
            rows[4] = x7 + "↑/↓ select · Enter loads · Esc returns to your draft · Ctrl+U clears search" + reset
            first_match = max(0, history_selection - 23)
            for index, command in enumerate(history_matches[first_match:first_match + 24]):
                selected = first_match + index == history_selection
                rows[6 + index] = (xe + "› " if selected else x7 + "  ") + command + reset
            if not history_matches:
                rows[6] = x7 + "No matching commands." + reset
            rows[30] = x7 + f"{len(history_matches)} matches · newest first" + reset
        prefix = ""
        if notice:
            prefix = notice + " · "
        elif command_input and analysis["status"] == "error":
            prefix = xlred + "! " + analysis["message"] + reset + " · "
        elif command_input and analysis["status"] == "valid" and analysis["command"]:
            prefix = colors["valid"] + COMMANDS[analysis["command"]][0] + reset + " · "
        elif scroll:
            prefix = xlyellow + f"Output history: {scroll} lines above latest" + reset + " · "
        if prefix:
            prefix = fit_text(prefix, width - 1 - visible_len(status_icon)).rstrip() + " "
        rows[35] = status_icon + prefix + default_status
        frame = []
        for index, text in enumerate(rows):
            background = ""
            if index in (32, 33, 34):
                background = xb8
            elif command_input and choices and scroll == 0 and 32 - min(10, len(choices)) <= index < 32:
                shade = round(18 + 76 * (index - (32 - min(10, len(choices))) + 1) / (min(10, len(choices)) + 1))
                background = rgback(shade, shade, shade)
            line = fit_text(text, width - 1)
            if background:
                line = background + line.replace(reset, reset + background) + reset
            if line != rendered[index]:
                frame.append(f"\x1b[{index + 1};1H\x1b[2K" + line)
                rendered[index] = line
        if history_search is not None:
            query_width = sum(cell_width(char) for char in history_query_display)
            frame.append(f"\x1b[3;{min(width - 1, 9 + query_width)}H")
        else:
            frame.append(f"\x1b[34;{3 + used}H")
        sys.stdout.write("".join(frame))
        sys.stdout.flush()
        pressed = key(timeout=.08, mouse=False)
        if not isinstance(pressed, str):
            continue
        event = pressed.lower()
        if event == "timeout":
            continue
        notice = ""
        if history_search is not None:
            if event in ("esc", "escape", "ctrl/c", "ctrl/h"):
                history_search = None
            elif event == "enter":
                if history_matches:
                    command_input = history_matches[history_selection]
                    cursor = len(command_input)
                    history_position = len(history)
                    scroll = 0
                    tab_choices = []
                    tab_position = -1
                history_search = None
            elif event in ("up", "ctrl/p"):
                history_selection = max(0, history_selection - 1)
            elif event in ("down", "ctrl/n"):
                history_selection = min(max(0, len(history_matches) - 1), history_selection + 1)
            elif event == "backspace":
                history_search = history_search[:-1]
                history_selection = 0
            elif event == "ctrl/u":
                history_search = ""
                history_selection = 0
            elif event == "space" or pressed == " ":
                history_search += " "
                history_selection = 0
            elif len(pressed) == 1 and pressed.isprintable() and len(history_search) < 512:
                history_search += pressed
                history_selection = 0
            analysis = analyze_command(command_input, player)
            suggestions = console_suggestions(command_input, cursor) if getattr(setting, "console_autocomplete", True) else []
            continue
        if event == "ctrl/h":
            history_search = ""
            history_selection = 0
            continue
        if event == "ctrl/z":
            result = run_console_edit("undo", player, history, undo_stack)
            console_result_sound(result)
            output += format_console_result("undo", result)
            output = output[-500:]
            scroll = 0
        elif event in ("tab", "ctrl/i", "shift/tab"):
            if not tab_choices:
                tab_choices = suggestions
                if event == "shift/tab":
                    tab_position = 0
                else:
                    tab_position = -1
            if tab_choices:
                step = 1
                if event == "shift/tab":
                    step = -1
                tab_position = (tab_position + step) % len(tab_choices)
                choice = tab_choices[tab_position]
                command_input = choice["text"]
                cursor = choice["cursor"]
            else:
                notice = x7 + "No match here. Even Tab needs a clue. " + analysis["message"] + reset
        else:
            tab_choices = []
            tab_position = -1
            if event in ("up", "down", "ctrl/p", "ctrl/n"):
                if history_position == len(history):
                    draft = command_input
                if event in ("up", "ctrl/p"):
                    history_position = max(0, history_position - 1)
                else:
                    history_position = min(len(history), history_position + 1)
                if history_position == len(history):
                    command_input = draft
                elif history:
                    command_input = history[history_position]
                cursor = len(command_input)
            elif event in ("left", "ctrl/b"):
                cursor = max(0, cursor - 1)
            elif event in ("right", "ctrl/f"):
                cursor = min(len(command_input), cursor + 1)
            elif event in ("home", "ctrl/a"):
                cursor = 0
            elif event in ("end", "ctrl/e"):
                cursor = len(command_input)
            elif event in ("pageup", "pagedown"):
                step = 20
                if event == "pagedown":
                    step = -20
                scroll = max(0, min(max(0, len(output) - 31), scroll + step))
            elif event == "backspace":
                if cursor:
                    command_input = command_input[:cursor - 1] + command_input[cursor:]
                    cursor -= 1
            elif event == "delete":
                command_input = command_input[:cursor] + command_input[cursor + 1:]
            elif event == "ctrl/w":
                start = cursor
                while start > 0 and command_input[start - 1].isspace():
                    start -= 1
                while start > 0 and not command_input[start - 1].isspace():
                    start -= 1
                command_input = command_input[:start] + command_input[cursor:]
                cursor = start
            elif event == "ctrl/u":
                command_input = command_input[cursor:]
                cursor = 0
            elif event == "ctrl/k":
                command_input = command_input[:cursor]
            elif event == "ctrl/l":
                output = []
                scroll = 0
            elif event in ("ctrl/c", "esc", "escape"):
                if event in ("esc", "escape") and not command_input:
                    game.console_history = history
                    game.goto = mainmenu
                    return
                command_input = ""
                cursor = 0
                history_position = len(history)
                draft = ""
                if event in ("esc", "escape"):
                    notice = xlyellow + "Input cleared · Esc again exits" + reset
            elif event == "enter":
                if command_input.strip():
                    submitted = command_input.strip()
                    if not history or history[-1] != submitted:
                        history.append(submitted)
                        history = history[-100:]
                    result = run_console_edit(submitted, player, history, undo_stack)
                    console_result_sound(result)
                    if result["exit"]:
                        game.console_history = history
                        game.goto = mainmenu
                        return
                    if result["clear"]:
                        output = []
                    else:
                        output += format_console_result(submitted, result)
                        output = output[-500:]
                command_input = ""
                cursor = 0
                scroll = 0
                draft = ""
                history_position = len(history)
            elif event == "space" or pressed == " ":
                if len(command_input) < 512:
                    if cursor > 0 and command_input[cursor - 1].isspace():
                        if cursor < len(command_input) and command_input[cursor].isspace():
                            cursor += 1
                    else:
                        command_input = command_input[:cursor] + " " + command_input[cursor:]
                        cursor += 1
            elif len(pressed) == 1 and pressed.isprintable():
                if len(command_input) < 512:
                    command_input = command_input[:cursor] + pressed + command_input[cursor:]
                    cursor += 1
            else:
                continue
        analysis = analyze_command(command_input, player)
        suggestions = console_suggestions(command_input, cursor) if getattr(setting, "console_autocomplete", True) else []
