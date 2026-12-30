"""Shared game functions, data containers, and runtime globals.

UI implementations remain in Screens, Settings.screen, and Tools. Import this
module without loading saves; call initialize() once before running the game.
"""
from pathlib import Path
import ast
import operator as op
import re
from Scripts.save_backups import backup_before_write
from Scripts.save_backups import backup_transaction
import os
import tempfile
from functools import lru_cache, wraps
import json
from Scripts.Settings.schema import FIXED_SETTINGS
from Scripts.Settings.schema import KEYBIND_DEFAULTS
from Scripts.Settings.schema import PERSISTENT_DEFAULTS
from Scripts.Settings.schema import SETTINGS_BY_ATTR
import math
from Scripts.save_backups import trim_backups
from typing import Literal
from Scripts.Settings.editor import format_setting_value
from Scripts import achievements as awards
from Scripts.Classes.companions import gift_of
from Scripts import console_input
from Scripts.console_input import key
import shutil
import subprocess
import sys
import time
import random
import ctypes
from Scripts.potions import POTIONS, validate_brews
from Scripts.profiles import ProfileStore
from Scripts.player_colors import (
    DEFAULT_CUSTOM_COLOR, DEFAULT_GRADIENT, LAST_COLOR_CHOICE, color_values, validate_gradient,
)
from Scripts.Settings.editor import SettingEditor
from Scripts.audio_controls import MUSIC, wake_audio_queue

# Gameplay constants and data paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]

RGB="[38;2;"

version=1

subversion=2

subberversion=0

VERSION_LABEL = f"v{version}.{subversion}" + (f".{subberversion}" if subberversion else "")

CHARACTER_MAX_LEVEL = 100

HEALING_POTION_HEAL_PERCENT = 24

WEAPON_MAX_LEVEL = 25

ARMOR_MAX_LEVEL = 20

HEADWEAR_MAX_LEVEL = 20

FRAGMENT_MAX_LEVEL = 15

WEAPON_REFINEMENT_MAX = 5

WEAPON_REFINEMENT_CRIT_DAMAGE = 7.5

WEAPON_REFINEMENT_ATK_RATE = 0.10

WEAPON_REFINEMENT_DUST_BASE_COST = 50

LOADOUT_SLOT_COUNT = 5

FRAGMENT_SLOTS = ("Bracelet", "Necklace", "Ring")

FRAGMENT_MAIN_STATS = {
    "ATK": ((12, 25), 4),
    "ATK %": ((3, 6), 0.8),
    "HP": ((80, 160), 30),
    "HP %": ((4, 7), 1),
    "DEF": ((5, 10), 2),
    "Speed": ((2, 4), 0.5),
    "Crit Rate": ((2, 4), 0.6),
    "Crit Damage": ((5, 10), 1.5),
}

FRAGMENT_SUBSTAT_RANGES = {
    "ATK": (5, 15),
    "ATK %": (1, 4),
    "HP": (25, 80),
    "HP %": (1, 5),
    "DEF": (2, 8),
    "Speed": (1, 3),
    "Crit Rate": (1, 4),
    "Crit Damage": (2, 8),
}

FRAGMENT_PERCENT_STATS = {
    "ATK %",
    "HP %",
    "Crit Rate",
    "Crit Damage",
}

FRAGMENT_OFFENSIVE_SCALE = 0.5

FRAGMENT_BONUS_SCALES = {
    "atk_flat": FRAGMENT_OFFENSIVE_SCALE,
    "atk_percent": FRAGMENT_OFFENSIVE_SCALE,
    "hp_flat": 0.5,
    "hp_percent": 0.75,
    "def_flat": 0.5,
    "def_percent": 0.5,
    "speed": 1.0,
    "crit_rate": FRAGMENT_OFFENSIVE_SCALE,
    "crit_damage": FRAGMENT_OFFENSIVE_SCALE,
}

FRAGMENT_SETS = {
    "Warrior": {
        2: {"atk_percent": 12},
        3: {"speed": 8},
    },
    "Guardian": {
        2: {"def_percent": 15},
        3: {"damage_taken_percent": -8},
    },
    "Assassin": {
        2: {"crit_rate": 10},
        3: {"crit_damage": 25},
    },
    "Titan": {
        2: {"hp_percent": 20},
        3: {"healing_received_percent": 8},
    },
}

ARMOR_LEVEL_POWER_DEFAULTS = {
    "02": 0.035,
    "03": 0.04,
    "07": 0.042,
    "0b": 0.035,
    "0c": 0.037,
    "0d": 0.045,
    "0e": 0.05,
}

_ALLOWED_OPS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.FloorDiv: op.floordiv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
    ast.USub: op.neg
}

ANSI_PATTERN = re.compile(r'\x1b\[[0-9;?]*[A-Za-z]')

_SGR_PATTERN = re.compile(r"\x1b\[([0-9;]*)m")

INVENTORY_COMPARISON_CATEGORIES = {"Weapons", "Bodywear", "Helmets"}

ITEM_RARITY_VALUES = {
    "08": (100, 50, 1),
    "02": (150, 200, 3),
    "03": (250, 350, 5),
    "0d": (350, 450, 12),
    "0e": (750, 500, 24),
    "0f": (1000, 650, 36),
}

ITEM_UPGRADE_BASE_COSTS = {
    "08": 25,
    "02": 40,
    "03": 60,
    "0d": 85,
    "0e": 120,
    "0f": 160,
}


# ANSI color constructors
def rgb(r, g, b):
    return f"[38;2;{r};{g};{b}m"



def rgback(r, g, b):
    return f"[48;2;{r};{g};{b}m"


# Shared runtime globals and palette
_initialized = False

x0 = rgb(12, 12, 12)
x1 = rgb(0, 74, 171)
x2 = rgb(15, 138, 12)
x3 = rgb(59, 149, 219)
x4 = rgb(255, 56, 59)
x5 = rgb(207, 92, 230)
x6 = rgb(207, 154, 72)
x7 = rgb(148, 148, 148)
x8 = rgb(94, 94, 94)
x9 = rgb(81, 96, 224)
xa = rgb(70, 198, 107)
xb = rgb(122, 195, 230)
xc = rgb(255, 102, 105)
xd = rgb(214, 138, 230)
xe = rgb(240, 232, 158)
xf = rgb(242, 242, 242)
xlred = rgb(255, 143, 116)
xlorange = rgb(255, 222, 167)
xlgold = rgb(255, 222, 159)
xlbrown = rgb(213, 126, 65)
xbrown = rgb(137, 81, 42)
xg = rgb(137, 81, 42)
xh = rgb(137, 81, 42)
xlyellow = rgb(255, 202, 102)
xb0 = rgback(12, 12, 12)
xb1 = rgback(0, 74, 171)
xb2 = rgback(15, 138, 12)
xb3 = rgback(59, 149, 219)
xb4 = rgback(255, 56, 59)
xb5 = rgback(207, 92, 230)
xb6 = rgback(207, 154, 72)
xb7 = rgback(148, 148, 148)
xb8 = rgback(94, 94, 94)
xb9 = rgback(81, 96, 224)
xba = rgback(70, 198, 107)
xbb = rgback(122, 195, 230)
xbc = rgback(255, 102, 105)
xbd = rgback(214, 138, 230)
xbe = rgback(240, 232, 158)
xbf = rgback(242, 242, 242)
xblred = rgback(255, 143, 116)
xblorange = rgback(255, 222, 167)
xblyellow = rgback(255, 202, 102)
reset = "[0m"
ESC = "\x1b["
reset = ESC + "0m"
bold = ESC + "1m"
unbold = ESC + "22m"
dim = ESC + "2m"
undim = ESC + "22m"
italic = ESC + "3m"
unitalic = ESC + "23m"
underline = ESC + "4m"
nounderline = ESC + "24m"
strikethrough = ESC + "9m"
unstrike = ESC + "29m"
uncolor = ESC + "39m"
unbg = ESC + "49m"
_DEFAULT_READABILITY_PALETTE = {name: globals()[name] for name in ("x0", "x1", "x2", "x7", "x8", "x9")}
_terminal_clear_cache_key = None
_terminal_clear_payload_cache = None


# Save operations and atomic file writes
def save_operation(action):
    # one backup for the whole action
    @wraps(action)
    def wrapped(*args, **kwargs):
        with backup_transaction(PROJECT_ROOT):
            return action(*args, **kwargs)
    return wrapped


def write_file(path, value):
    path = Path(path)
    content = str(value).encode("utf-8")
    try:
        if path.read_bytes() == content:
            return False
    except FileNotFoundError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    owner = globals().get("setting")
    backup_before_write(PROJECT_ROOT, path, value, getattr(owner, "backup_count", 3), check_unchanged=False)
    temp_path = None
    try:
        # Write the bytes compared above without platform newline translation.
        with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as f:
            temp_path = Path(f.name)
            f.write(content)
        os.replace(temp_path, path)
        return True
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def update(path, value):
    # Normalize path
    full_path = PROJECT_ROOT / (path + ".txt")
    write_file(full_path, value)


def read_text(path, default=None):
    """Read textual game data without numeric type inference."""
    try:
        return (PROJECT_ROOT / (path + ".txt")).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return default


def read(path, default=None):
    full_path = PROJECT_ROOT / (path + ".txt")
    if not os.path.exists(full_path):
        return default
    with open(full_path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    # --- Auto type detection ---
    try:
        if "." in content:
            value = float(content)
            if value.is_integer():
                return int(value)
            return value
        return int(content)
    except Exception:
        return content


# Game data containers
class GeneralVariables:
    pass


LIFETIME_COUNTERS = (
    "battles_won", "battles_lost", "battles_withdrawn", "battle_xp_earned", "battle_gold_earned",
    "gear_levels_added", "weapons_refined", "gear_salvaged",
)


def record_lifetime(player, **increments):
    for counter, amount in increments.items():
        setattr(player, counter, getattr(player, counter, 0) + amount)


class PlayerData:
    def __init__(self, filename="data.txt"):
        # ───────────── PATH SETUP ─────────────
        base_dir = str(PROJECT_ROOT)
        player_dir = os.path.join(base_dir, "Player")
        os.makedirs(player_dir, exist_ok=True)

        self._path = os.path.join(player_dir, filename)

        # ───────────── PERSISTENT SCHEMA ─────────────
        # Only keys here will be saved to file
        self._persistent_fields = {
            "color_choice": 0,
            "custom_color": DEFAULT_CUSTOM_COLOR,
            "custom_gradient": DEFAULT_GRADIENT,
            "dust": 0,
            "gems": 0,
            "healing_potions": 1,
            # The other potions, and the one the heal key drinks.
            "brews": {},
            "potion_choice": "heal",
            "level": 1,
            "loadouts": (None,) * LOADOUT_SLOT_COUNT,
            "money": 0,
            "player_class": "warrior",
            "class_talents": {},
            "skill_main": 1,
            "skill_skill": 1,
            "skill_ult": 1,
            "skill_talent": 1,
            "xp": 0,
            "xpneeded": 25,
            "tryd": 0,
            **dict.fromkeys(LIFETIME_COUNTERS, 0),
            # Achievements already earned or paid, and the extra counts behind them.
            "achievements": {},
            "feats": {},
        }

        self.name = read_text("General/playername") or "Player"

        self.load()

    # ───────────── LOAD ─────────────
    def load(self):
        if not os.path.exists(self._path):
            # create the player file if it is missing
            write_file(self._path, json.dumps(self._persistent_fields, indent=4))

        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError, UnicodeError):
            data = {}
        if not isinstance(data, dict):
            data = {}

        # Load persistent stats only
        for key, default in self._persistent_fields.items():
            setattr(self, key, self._validated_value(key, data.get(key, default), default))
        self.color = rgb(*color_values(self))

    def _validated_value(self, key, value, default):
        if key == "custom_gradient":
            return validate_gradient(value)
        if key == "loadouts":
            from Scripts.character_equipment import validate_loadouts

            return validate_loadouts(value)
        if key == "player_class":
            from Scripts.Classes.roster import CLASSES

            return value if isinstance(value, str) and value in CLASSES else default
        if key == "brews":
            return validate_brews(value)
        if key == "potion_choice":
            return value if isinstance(value, str) and value in POTIONS else default
        if key == "class_talents":
            from Scripts.Classes.roster import validate_talents

            return validate_talents(value)
        if key == "achievements":
            return awards.validate_state(value)
        if key == "feats":
            return awards.validate_feats(value)
        if not isinstance(value, int) or isinstance(value, bool):
            return default
        minimum = 1 if key == "level" or key == "xpneeded" or key.startswith("skill_") else 0
        if value < minimum:
            return default
        if key == "color_choice":
            return min(value, LAST_COLOR_CHOICE)
        if key == "custom_color":
            return min(value, 0xffffff)
        if key == "level":
            return min(value, CHARACTER_MAX_LEVEL)
        if key.startswith("skill_"):
            return min(value, 10)
        return value

    # ───────────── SAVE ─────────────
    def save(self):


        for key, default in self._persistent_fields.items():
            setattr(self, key, self._validated_value(key, getattr(self, key, default), default))
        earned = awards.check(self)
        data = {
            key: getattr(self, key)
            for key in self._persistent_fields.keys()
        }
        self.color = rgb(*color_values(self))
        write_file(self._path, json.dumps(data, indent=4))
        # Only a real save announces anything, never a failed one.
        awards.popups.extend(earned)

    # ───────────── RESET ─────────────
    def reset(self):
        for key, default in self._persistent_fields.items():
            setattr(self, key, default)
        self.save()

    # ───────────── CREATE DEFAULT FILE ─────────────


class EnemyData:
    def __init__(self, **stats):
        for name, value in stats.items():
            setattr(self, name, value)


class ItemData:
    pass


class FragmentData:
    pass


class ArmorData:
    pass


class HeadwearData:
    pass


class SystemData:
    pass


# Settings and keybind persistence
class SettingsData:
    _REDUCE_MOTION_OVERRIDES = {
        "animation_speed": 1.0,
        "menu_transitions": False,
        "victory_celebration": 0,
    }
    _REDUCE_MOTION_LOCKED_FIELDS = set(_REDUCE_MOTION_OVERRIDES)

    def __init__(self):
        base_dir = str(PROJECT_ROOT)
        settings_dir = os.path.join(base_dir, "Settings")
        os.makedirs(settings_dir, exist_ok=True)

        self._path = os.path.join(settings_dir, "settings.txt")
        self._legacy_keybind_path = os.path.join(settings_dir, "keybinds.txt")
        self._settings_by_attr = SETTINGS_BY_ATTR
        self._keybind_fields = tuple(KEYBIND_DEFAULTS)

        # keep old values, use the settings pages for editable defaults
        legacy_defaults = {
            "difficulty": 0,
            "datatype": 1,
            "sorting": 0,
            "levelup_mode": 0,
            "pronouns": "they/them/their",
            "skipboot": False,
            "skiplevelanim": False,
            "soon": False,
            "_animation_slider_reversed": True,
            "_animation_speed_multiplier": True,
        }
        self._persistent_fields = {
            **legacy_defaults,
            **PERSISTENT_DEFAULTS,
        }

        self.inventory_last_selections = {}
        self.load()

    @staticmethod
    def _read_json(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError, UnicodeError):
            return {}
        return loaded if isinstance(loaded, dict) else {}

    def _validated_value(self, key, value, default):
        item = self._settings_by_attr.get(key)
        setting_type = item.get("type") if item else None

        # convert the old animation choices
        if key == "animation_speed" and isinstance(value, str):
            value = {
                "instant": 2.0,
                "fast": 1.5,
                "normal": 1.0,
            }.get(value.casefold(), value)

        if key == "battle_difficulty" and isinstance(value, str):
            value = {
                "very easy": 0,
                "easy": 0,
                "normal": 1,
                "hard": 2,
                "very hard": 2,
                "extreme": 3,
            }.get(value.casefold(), value)

        # convert the old hp display names
        if key == "battle_health_display" and isinstance(value, str):
            value = {
                "hp": "Number",
                "both": "Both number and bar",
                "both bar and hp": "Both number and bar",
            }.get(value.casefold(), value)

        if setting_type == "bool":
            return value if isinstance(value, bool) else default
        if setting_type == "keybind":
            if not isinstance(value, str) or not value.strip():
                return default
            value = value.strip().lower()
            allowed_keys = item.get("allowed_keys")
            return value if not allowed_keys or value in allowed_keys else default
        if setting_type == "choice":
            if value in item.get("choices", ()):
                return value
            if isinstance(value, str):
                for choice in item.get("choices", ()):
                    if value.casefold() == choice.casefold():
                        return choice
            return default
        if setting_type == "slider":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                return default
            if not math.isfinite(value):
                return default
            value = max(item["min"], min(item["max"], value))
            step = item.get("step", 1)
            value = item["min"] + round((value - item["min"]) / step) * step
            value = round(value, 6)
            if isinstance(default, int):
                return int(round(value))
            return float(value)

        # check older settings too
        if isinstance(default, bool):
            return value if isinstance(value, bool) else default
        if isinstance(default, int):
            return value if isinstance(value, int) and not isinstance(value, bool) else default
        if isinstance(default, float):
            return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default
        if isinstance(default, str):
            return value if isinstance(value, str) else default
        return value

    def load(self):
        data = self._read_json(self._path)
        migrated_confirmation = "double_tap_confirmation" in data
        if migrated_confirmation:
            old_confirmation = data.pop("double_tap_confirmation")
            data.setdefault("confirmation_method", "Double-tap" if old_confirmation is True else "Hold")
        if (
            data.get("inventory_sorting") == "Off"
            and "sort_items_automatically" not in data
        ):
            data["sort_items_automatically"] = False
            data["inventory_sorting"] = "Name"
        # old speed used a 0-10 slider; now we save the actual multiplier
        speed_migrated = not data.get("_animation_speed_multiplier", False)
        if speed_migrated:
            old_speed = data.get("animation_speed")
            if isinstance(old_speed, (int, float)) and not isinstance(old_speed, bool):
                if "_animation_slider_reversed" not in data:
                    old_speed = 10 - old_speed
                data["animation_speed"] = max(0.5, min(2.0, 1 + old_speed / 10))
        data["_animation_speed_multiplier"] = True
        # remembered bag positions belong to this run, not the save file
        data.pop("inventory_last_selections", None)
        legacy_keybinds = self._read_json(self._legacy_keybind_path)
        needs_sync = migrated_confirmation or speed_migrated or set(self._persistent_fields) - set(data)
        needs_sync = needs_sync or any(key in data for key in (
            "battle_preview_outcomes", "show_detailed_action_value", "enable_character_color_page",
        ))
        needs_sync = needs_sync or any(attr in data for attr in FIXED_SETTINGS)

        for key, default in self._persistent_fields.items():
            if key in data:
                value = data[key]
            elif key in self._keybind_fields:
                value = legacy_keybinds.get(key, default)
            else:
                value = default
            value = self._validated_value(key, value, default)
            setattr(self, key, value)

        for attr, value in FIXED_SETTINGS.items():
            setattr(self, attr, value)
        # save old binds and any new settings
        if needs_sync or not os.path.exists(self._path):
            self.save()

    def save(self):
        for attr, value in FIXED_SETTINGS.items():
            setattr(self, attr, value)
        for key, default in self._persistent_fields.items():
            value = getattr(self, key, default)
            setattr(self, key, self._validated_value(key, value, default))
        data = {}
        for key, default in self._persistent_fields.items():
            data[key] = getattr(self, key, default)

        changed = write_file(self._path, json.dumps(data, indent=4))
        if changed:
            trim_backups(PROJECT_ROOT, self.backup_count)
        # Initial migration can save before bootstrap assigns setting.
        if globals().get("setting") is self:
            apply_display_preferences()

    def reset(self):
        for key, default in self._persistent_fields.items():
            setattr(self, key, default)
        self.save()

    def reset_fields(self, fields):
        for key in fields:
            if key in self._persistent_fields:
                setattr(self, key, self._persistent_fields[key])
        self.save()

    def setting_is_locked(self, attr):
        reduce_motion_lock = (
            bool(getattr(self, "reduce_motion", False))
            and attr in self._REDUCE_MOTION_LOCKED_FIELDS
        )
        sorting_lock = (
            attr in {"inventory_sorting", "inventory_sort_order"}
            and not getattr(self, "sort_items_automatically", True)
        )
        audio_lock = (
            attr in {"master", "sound", "ambient", "sfx", "dialogue", "music"}
            and getattr(self, "disable_audio_completely", False)
        )
        return reduce_motion_lock or sorting_lock or audio_lock

    def setting_lock_reason(self, attr):
        if (
            attr in {"master", "sound", "ambient", "sfx", "dialogue", "music"}
            and getattr(self, "disable_audio_completely", False)
        ):
            return "audio disabled"
        if (
            attr in {"inventory_sorting", "inventory_sort_order"}
            and not getattr(self, "sort_items_automatically", True)
        ):
            return "sorting disabled"
        if (
            bool(getattr(self, "reduce_motion", False))
            and attr in self._REDUCE_MOTION_LOCKED_FIELDS
        ):
            return "reduce motion"
        return ""

    def setting_lock_message(self, attr):
        if self.setting_lock_reason(attr) == "audio disabled":
            return "Turn Mute all audio off to edit this setting."
        if self.setting_lock_reason(attr) == "sorting disabled":
            return "Turn Sort items automatically on to edit this setting."
        return "Turn Reduce motion off to edit this setting."

    def effective_setting(self, attr):
        # use the override here, keep the saved choice
        if (
            attr in {"master", "sound", "ambient", "sfx", "dialogue", "music"}
            and getattr(self, "disable_audio_completely", False)
        ):
            return 0
        if (
            bool(getattr(self, "reduce_motion", False))
            and attr in self._REDUCE_MOTION_OVERRIDES
        ):
            return self._REDUCE_MOTION_OVERRIDES[attr]
        return getattr(self, attr)


class KeyBinds:
    # binds are saved with settings now

    def __init__(self, owner):
        object.__setattr__(self, "_owner", owner)
        object.__setattr__(self, "_path", owner._path)
        object.__setattr__(self, "_persistent_fields", dict(KEYBIND_DEFAULTS))

    def __getattr__(self, name):
        if name in self._persistent_fields:
            return getattr(self._owner, name)
        raise AttributeError(name)

    def __setattr__(self, name, value):
        fields = self.__dict__.get("_persistent_fields", {})
        if name in fields:
            value = self._owner._validated_value(name, value, fields[name])
            setattr(self._owner, name, value)
            return
        object.__setattr__(self, name, value)

    def load(self):
        self._owner.load()

    def save(self):
        self._owner.save()

    def reset(self):
        self._owner.reset_fields(self._persistent_fields)


def load_binds():
    bind.load()

    actions = [
        "attack",
        "heal",
        "skill",
        "ult",
        "forfeit",
        "confirm",
        "back",
        "deny",
        "custom1",
        "custom2",
    ]

    display_map = {
        "space": "␣",
        "enter": "↵",
        "esc": "⎋",
        "backspace": "⌫",
    }

    for action in actions:
        raw = str(getattr(bind, action, "")).strip()
        setattr(bind, action, raw)

        display = display_map.get(raw.lower(), raw.upper())
        setattr(bind, f"{action}_display", display)


# Terminal drawing and input helpers
def safe_eval(expr):
    def _eval(node):
        if isinstance(node, ast.Constant):  # modern number node
            if isinstance(node.value, (int, float)):
                return node.value
            raise TypeError("Invalid constant")

        elif isinstance(node, ast.BinOp):
            if type(node.op) not in _ALLOWED_OPS:
                raise TypeError("Operator not allowed")
            return _ALLOWED_OPS[type(node.op)](
                _eval(node.left),
                _eval(node.right)
            )

        elif isinstance(node, ast.UnaryOp):
            if type(node.op) not in _ALLOWED_OPS:
                raise TypeError("Operator not allowed")
            return _ALLOWED_OPS[type(node.op)](
                _eval(node.operand)
            )

        else:
            raise TypeError("Unsupported expression")

    parsed = ast.parse(expr, mode='eval')
    value = _eval(parsed.body)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("Invalid number")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Invalid number")
    return value


def char_round(value):
    return format_number(value)


def cursor(x):
    print("\x1b[?25h" if x else "\x1b[?25l", end="", flush=True)


def move(row, col):
    print(f"[{row};{col}H", end="")


def flash_prompt(row, col, prompt):
    cursor(False)
    move(row, col)
    print(f"{xlred}{bold}{prompt}{reset}", end="", flush=True)
    animation_sleep(0.12)
    move(row, col)
    print(prompt, end="", flush=True)
    cursor(True)


def visible_len(text):
    return len(ANSI_PATTERN.sub('', text))


def pad_visible(text, width, fill=" "):
    # pad using the visible width, ansi colors do not count
    return text + fill * max(0, width - visible_len(text))


def read_terminal_input(
    row, # where the input starts (row)
    col, # same as row but col.
    prompt="", # the prompt, if any, that appears before the input
    max_len=None, # maximum length of input. None for unlimited.
    expect=None, # wanna force a data type? "int", "float", or None for any string.
    min_val=None, # for numbers, set a minimum accepted value. None for no minimum.
    max_val=None, # same with min, but max. Wow!
    allow_none=False, # if True, allows empty input (returns None). If False, empty input is invalid.
    highlight_prefix=None, # if set, this string is prefixed to the input for styling when the input is valid. E.g. set highlight_prefix=x2 to make valid input green.
    highlight_suffix=None, # exactly the same as highlight_prefix but AFTER the thing. Mostly used for resetting color with reset.
    highlight_keywords=None, # dictionary of keywords to highlight in the input. Format: {"keyword": (prefix, suffix), ...}. E.g. {"*": (x4, reset)} would make all asterisks red regardless of validity.
    timeout=None, # optional input timeout
    initial="",
    cancelable=False,
    *,
    empty_value=None,
):
    # prepare input
    if expect == "key":
        return key(timeout=timeout)

    cursor(True)

    # measure input with the shared visible width helper

    try:
        # read and check input
        while True:
            buffer = initial
            last_render_len = 0

            move(row, col)
            print(prompt, end="", flush=True)
            start_col = col + visible_len(prompt)

            while True:

                is_valid = False
                preview_result = None
                is_expression = False

                try:
                    if buffer and expect in ("int", "float"):
                        if any(op in buffer for op in "+-*/%()"):
                            is_expression = True
                            preview_result = safe_eval(buffer)

                            if isinstance(preview_result, float) and preview_result.is_integer():
                                preview_result = int(preview_result)

                            if expect == "int":
                                preview_result = int(preview_result)
                            elif expect == "float":
                                preview_result = float(preview_result)

                            if (min_val is None or preview_result >= min_val) and \
                               (max_val is None or preview_result <= max_val):
                                is_valid = True
                        else:
                            val = float(buffer) if expect == "float" or "." in buffer else int(buffer)
                            if isinstance(val, float) and not math.isfinite(val):
                                raise ValueError("Invalid number")
                            if isinstance(val, float) and val.is_integer():
                                val = int(val)
                            if (min_val is None or val >= min_val) and \
                               (max_val is None or val <= max_val):
                                is_valid = True
                except Exception:
                    pass

                # ----- BUILD DISPLAY -----
                raw_display = buffer

                if highlight_keywords:
                    for word, (pre, post) in highlight_keywords.items():
                        pattern = r'\b' + re.escape(word) + r'\b'
                        raw_display = re.sub(pattern, f"{pre}{word}{post}", raw_display)

                preview_text = ""
                if is_expression and preview_result is not None:
                    if isinstance(preview_result, float):
                    # Covers 3.0, 3., 3.000 etc.
                        if preview_result.is_integer():
                            preview_result = int(preview_result)
                    if is_valid:
                        preview_text = f" {x7}= {round(preview_result,2)}{reset}"
                    else:
                        preview_text = f" {xlred}= {round(preview_result,2)}{reset}"

                if is_valid and highlight_prefix:
                    styled_buffer = f"{highlight_prefix}{raw_display}{highlight_suffix or ''}"
                else:
                    styled_buffer = raw_display

                display = styled_buffer + preview_text

                # ----- CLEAR PREVIOUS -----
                move(row, start_col)
                clear_width = max(last_render_len, max_len or 50)
                print(" " * clear_width, end="", flush=True)

                # ----- PRINT -----
                move(row, start_col)
                print(display, end="", flush=True)

                last_render_len = visible_len(display)

                # ----- CARET FIX -----
                if preview_text:
                    back = visible_len(preview_text)
                    print(f"\x1b[{back}D", end="", flush=True)

                ch = key()

                if ch == "esc" and cancelable:
                    return None
                if ch == "enter":
                    break

                if ch == "backspace":
                    buffer = buffer[:-1]
                    continue

                if ch == "space":
                    ch = " "

                if not isinstance(ch, str) or len(ch) != 1 or not ch.isprintable():
                    continue

                if max_len and len(buffer) >= max_len:
                    continue

                buffer += ch

            # ----- FINAL VALIDATION -----

            if buffer == "":
                if allow_none:
                    move(row + 1, 1)
                    cursor(False)
                    print()
                    return empty_value
                flash_prompt(row, col, prompt)
                continue

            try:
                if expect in ("int", "float"):
                    if any(op in buffer for op in "+-*/%()"):
                        value = safe_eval(buffer)
                    else:
                        value = float(buffer) if expect == "float" or "." in buffer else int(buffer)

                    if isinstance(value, float) and not math.isfinite(value):
                        raise ValueError("Invalid number")
                    if isinstance(value, float) and value.is_integer():
                        value = int(value)

                    if expect == "int":
                        value = int(value)
                    elif expect == "float":
                        value = float(value)

                    if (min_val is not None and value < min_val) or \
                       (max_val is not None and value > max_val):
                        flash_prompt(row, col, prompt)
                        continue
                else:
                    value = buffer
            except Exception:
                flash_prompt(row, col, prompt)
                continue
            move(row + 1, 1)
            cursor(False)
            print()
            if isinstance(value, float):
            # Covers 3.0, 3., 3.000 etc.
                if value.is_integer():
                    value = int(value)
            return value
    finally:
        cursor(False)






def apply_display_preferences():
    from Scripts.console_input import set_scroll_sensitivity

    set_scroll_sensitivity(getattr(setting, "scroll_sensitivity", 1.0))
    globals().update(_DEFAULT_READABILITY_PALETTE)
    if setting.high_contrast_colors:
        globals().update(x0=rgb(180, 180, 180), x1=rgb(110, 185, 255),
                         x2=rgb(100, 230, 130), x7=rgb(242, 242, 242),
                         x8=rgb(195, 195, 195), x9=rgb(150, 170, 255))


def _terminal_command_output(command, *arguments):
    # run the terminal command and get its output
    try:
        result = subprocess.run(
            [command, *arguments],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except (OSError, ValueError):
        return b""

    if result.returncode != 0:
        return b""
    output = result.stdout or b""
    if isinstance(output, str):
        return output.encode("utf-8", errors="replace")
    return bytes(output)


def _safe_terminal_fragment(output):
    # skip clear commands that would add new lines
    if not output:
        return b""
    # keep escape codes, reject other control characters that could add rows
    if any(byte < 0x20 and byte != 0x1B for byte in output):
        return b""
    return output


def _get_terminal_clear_payload():
    # prepare the commands to clear the screen and scrollback
    # Shared assignments live in 

    global _terminal_clear_cache_key, _terminal_clear_payload_cache

    cache_key = (
        sys.platform,
        os.environ.get("TERM", ""),
        os.environ.get("TERM_PROGRAM", ""),
        shutil.get_terminal_size(fallback=(126, 36)).lines,
    )
    if (
        cache_key == _terminal_clear_cache_key
        and _terminal_clear_payload_cache is not None
    ):
        return _terminal_clear_payload_cache

    parts = []

    # use the terminal's clear command first, it may only clear the screen
    clear = shutil.which("clear")
    if clear:
        parts.append(_safe_terminal_fragment(_terminal_command_output(clear)))

    # E3 clears saved lines on terminals that support it
    tput = shutil.which("tput")
    if tput:
        parts.append(_safe_terminal_fragment(_terminal_command_output(tput, "E3")))

    # clear the screen, clear scrollback, move back to top left
    parts.append(b"\x1b[2J\x1b[3J\x1b[1;1H")

    # iTerm2 has its own scrollback command too
    if os.environ.get("TERM_PROGRAM") == "iTerm.app":
        parts.append(b"\x1b]1337;ClearScrollback\x1b\\")

    rows = shutil.get_terminal_size(fallback=(126, 36)).lines
    parts.append("".join(f"\033[{row};1H\033#5" for row in range(1, rows + 1)).encode())
    parts.append(b"\033[1;1H")
    _terminal_clear_cache_key = cache_key
    _terminal_clear_payload_cache = b"".join(part for part in parts if part)
    return _terminal_clear_payload_cache


def _write_terminal_bytes(payload):
    # write terminal commands without adding a newline
    if not payload:
        return

    try:
        sys.stdout.flush()
    except (AttributeError, OSError, ValueError):
        pass

    if getattr(sys.stdout, "records_terminal_bytes", False):
        sys.stdout.write(payload.decode("utf-8", errors="replace"))
        sys.stdout.flush()
        return

    remaining = memoryview(payload)
    try:
        descriptor = sys.stdout.fileno()
        while remaining:
            written = os.write(descriptor, remaining)
            if written <= 0:
                raise OSError("terminal write made no progress")
            remaining = remaining[written:]
        return
    except (AttributeError, OSError, TypeError, ValueError):
        # if direct terminal output fails, try normal stdout
        try:
            sys.stdout.write(payload.decode("utf-8", errors="replace"))
            sys.stdout.flush()
        except (AttributeError, OSError, ValueError):
            pass


def cls():
    _write_terminal_bytes(_get_terminal_clear_payload())


def animation_speed_name():
    return format_setting_value(
        SETTINGS_BY_ATTR["animation_speed"],
        setting.effective_setting("animation_speed"),
    )


def animation_rate():
    return setting.effective_setting("animation_speed")


def animations_enabled():
    return not getattr(setting, "reduce_motion", False)


def animation_sleep(seconds):
    if not animations_enabled():
        return
    time.sleep(max(0.0, seconds) / animation_rate())


def screen_wipe(mode, delay_ms):
    transitions_enabled = setting.effective_setting("menu_transitions")
    if (
        getattr(setting, "reduce_motion", False)
        or not transitions_enabled
        or not animations_enabled()
    ):
        cls()
        return

    wipe_path = PROJECT_ROOT / "Scripts" / "wipe.py"
    subprocess.run([sys.executable, str(wipe_path), mode, str(delay_ms)])


def compact_number(value):
    value = round(float(value), 2)
    return int(value) if value.is_integer() else value


def format_number(value):
    # format the displayed number, keep the actual value unchanged
    numeric = float(value)
    if getattr(globals().get("setting"), "number_format", "Full") == "Compact":
        for scale, suffix in ((1_000_000_000, "b"), (1_000_000, "m"), (1_000, "k")):
            if abs(numeric) >= scale:
                # 999.95k rounds to 1m
                scaled = round(numeric / scale, 1)
                if abs(scaled) >= 1000 and scale < 1_000_000_000:
                    larger = {1_000: (1_000_000, "m"), 1_000_000: (1_000_000_000, "b")}
                    scale, suffix = larger[scale]
                    scaled = round(numeric / scale, 1)
                return f"{scaled:g}{suffix}"
    if numeric.is_integer():
        return f"{int(numeric):,}"
    return f"{numeric:,.2f}".rstrip("0").rstrip(".")


def clock_uses_12_hours():
    return getattr(globals().get("setting"), "clock_format", "24-hour") == "12-hour"


def menu_navigation_key(pressed):
    # turn custom movement keys into up/down/left/right
    if not isinstance(pressed, str):
        return pressed
    lowered = pressed.lower()
    if lowered in {"up", "down", "left", "right"}:
        return lowered
    for direction in ("up", "down", "left", "right"):
        if lowered == getattr(setting, "menu_" + direction):
            return direction
    return lowered


def draw_text(x, y, text):
    print(f"\x1b[{y};{x}H{text}\x1b[0m", end="",flush=True)


def blank(y1, x1, y2, x2):
    if y2 < y1 or x2 < x1:
        return

    width = x2 - x1 + 1
    spaces = " " * width

    for y in range(y1, y2 + 1):
        # Reset style BEFORE drawing spaces
        print(f"\x1b[0m\x1b[{y};{x1}H{spaces}", end="", flush=True)


def draw_box_border(
    y1: int,
    x1: int,
    y2: int,
    x2: int,
    text: str = "",
    bold: bool = False,
    text_color: str = "",
    border_color: str = x7,
    align: Literal["left", "center", "right"] = "left"
):

    width  = x2 - x1 + 1
    height = y2 - y1 + 1

    if width < 2 or height < 2:
        return

    inner_width = width - 2

    TL = "╭"
    TR = "╮"
    BL = "╰"
    BR = "╯"
    H  = "─"
    V  = "│"

    # Draw full top border
    draw_text(x1, y1, border_color + TL + H*(width-2) + TR)

    # Draw vertical borders
    for y in range(y1+1, y2):
        draw_text(x1, y, border_color + V)
        draw_text(x2, y, border_color + V)

    # Bottom border
    draw_text(x1, y2, border_color + BL + H*(width-2) + BR)

    if not text:
        return

    # Add breathing room
    padded_text = f" {text} "
    text_len = visible_len(padded_text)

    # Clamp if too wide
    if text_len > inner_width - 2:
        padded_text = padded_text[:inner_width - 2]
        text_len = visible_len(padded_text)

    # Alignment
    if align == "left":
        text_x = x1 + 2

    elif align == "center":
        text_x = x1 + 1 + (inner_width - text_len)//2

    elif align == "right":
        text_x = x2 - text_len - 1

    else:
        text_x = x1 + 2

    left_connector_x  = text_x - 1
    right_connector_x = text_x + text_len

    # Safety clamp
    if left_connector_x <= x1:
        left_connector_x = x1 + 1
    if right_connector_x >= x2:
        right_connector_x = x2 - 1

    # Draw connectors
    draw_text(left_connector_x, y1, border_color + "┤")
    draw_text(right_connector_x, y1, border_color + "├")

    # Draw text
    style = text_color
    if bold:
        style += "\x1b[1m"

    draw_text(text_x, y1, style + padded_text)


def draw_box_text(text: str, y1: int, x1: int, y2: int, x2: int):

    width = x2 - x1 + 1
    height = y2 - y1 + 1

    if width <= 0 or height <= 0:
        return []

    # split into tokens of whitespace and non-whitespace so we can wrap by words
    tokens = re.split(r'(\s+)', text)

    def split_token_chunks(tok, maxw):
        # split a token (which may contain ANSI sequences) into raw chunks
        # each with at most maxw visible characters
        chunks = []
        cur_raw = ''
        cur_vis = 0
        i = 0
        L = len(tok)
        while i < L:
            m = ANSI_PATTERN.match(tok, i)
            if m:
                seq = m.group()
                cur_raw += seq
                i = m.end()
                continue
            # normal char
            cur_raw += tok[i]
            i += 1
            cur_vis += 1
            if cur_vis >= maxw:
                chunks.append(cur_raw)
                cur_raw = ''
                cur_vis = 0
        if cur_raw != '':
            chunks.append(cur_raw)
        return chunks

    lines = []
    cur_raw = ''
    cur_vis = 0

    def flush():
        nonlocal cur_raw, cur_vis
        lines.append(cur_raw)
        cur_raw = ''
        cur_vis = 0

    for tok in tokens:
        if tok == '':
            continue
        tok_vis = visible_len(tok)

        # treat whitespace tokens as a single space when wrapping, but preserve surrounding ANSI
        if tok.isspace():
            space_raw = ' '
            # collapse to one visible space
            space_vis = 1
            if cur_vis == 0:
                # skip leading space at line start
                continue
            if cur_vis + space_vis <= width:
                cur_raw += space_raw
                cur_vis += space_vis
            else:
                flush()
            if len(lines) >= height:
                break
            continue

        # non-space token (a word)
        if tok_vis <= (width - cur_vis):
            cur_raw += tok
            cur_vis += tok_vis
        else:
            # doesn't fit as-is
            if tok_vis > width:
                # token itself must be split
                first_chunk_space = width - cur_vis
                if first_chunk_space > 0:
                    chunks = split_token_chunks(tok, first_chunk_space)
                    # append first chunk to current line
                    cur_raw += chunks[0]
                    flush()
                    # append remaining chunks as full lines
                    remaining = ''.join(chunks[1:])
                    for c in split_token_chunks(remaining, width):
                        if len(lines) >= height:
                            break
                        lines.append(c)
                    cur_raw = ''
                    cur_vis = 0
                else:
                    # start fresh lines with token chunks
                    chunks = split_token_chunks(tok, width)
                    for c in chunks:
                        if len(lines) >= height:
                            break
                        lines.append(c)
                    cur_raw = ''
                    cur_vis = 0
            else:
                # move word to next line
                flush()
                if len(lines) >= height:
                    break
                cur_raw += tok
                cur_vis += tok_vis

        if len(lines) >= height:
            break

    if len(lines) < height and cur_raw != '':
        lines.append(cur_raw)

    overflow = False
    # Check if original text (visible) fits into produced lines
    visible_total = len(re.sub(r'\s+', '', ANSI_PATTERN.sub('', text)))
    produced_vis = sum(len(re.sub(r'\s+', '', ANSI_PATTERN.sub('', l))) for l in lines)
    if produced_vis < visible_total or len(lines) > height:
        overflow = True

    # Truncate/pad to height
    if len(lines) > height:
        lines = lines[:height]
        overflow = True

    if overflow and height > 0:
        last_idx = min(height, len(lines)) - 1
        last = lines[last_idx]
        # compute allowed visible space for ellipsis
        if width <= 3:
            ell = '.' * width
            lines[last_idx] = ell
        else:
            allowed = width - 3
            # strip ANSI for measuring, but keep raw prefixes/suffixes
            # build a truncated raw string up to allowed visible chars
            raw = last
            cur = ''
            cur_vis = 0
            i = 0
            L = len(raw)
            while i < L and cur_vis < allowed:
                m = ANSI_PATTERN.match(raw, i)
                if m:
                    seq = m.group()
                    cur += seq
                    i = m.end()
                    continue
                cur += raw[i]
                i += 1
                cur_vis += 1
            cur = cur.rstrip()
            lines[last_idx] = cur + '...'

    # pad with empty lines if necessary
    while len(lines) < height:
        lines.append('')

    # print lines at given coordinates (do not start at column 1)
    for idx, raw_line in enumerate(lines):
        row = y1 + idx
        draw_text(x1, row, raw_line)

    return lines


def center(text, row):
    cols = shutil.get_terminal_size(fallback=(128, 36)).columns
    text_len = visible_len(text)
    col = max(1, (cols - text_len) // 2 + 1)
    draw_text(col, row, text)


def rainbow(text, offset=0, bold=False, italic=False, preview=False, speed=None):
    if not preview and not getattr(setting, "rainbow_text", True):
        style = ("\033[1m" if bold else "") + ("\033[3m" if italic else "")
        return f"\033[38;2;255;255;255m{style}{text}\033[0m"
    rate = animation_rate() if speed is None else speed
    offset = offset * rate if animations_enabled() else 0
    colors = [
        (255, 100, 100),
        (255, 180, 100),
        (255, 255, 120),
        (120, 255, 120),
        (120, 180, 255),
        (180, 120, 255),
        (255, 100, 100),
    ]

    style = ("\033[1m" if bold else "") + ("\033[3m" if italic else "")
    result = style
    length = max(len(text), 1)

    for i, char in enumerate(text):
        t = (i / (length - 1) if length > 1 else 0)
        t = (t + offset) % 1.0

        idx = int(t * (len(colors) - 1))
        t_local = (t * (len(colors) - 1)) - idx

        r1, g1, b1 = colors[idx]
        r2, g2, b2 = colors[idx + 1]

        r = int(r1 + (r2 - r1) * t_local)
        g = int(g1 + (g2 - g1) * t_local)
        b = int(b1 + (b2 - b1) * t_local)

        result += f"\033[38;2;{r};{g};{b}m{char}"

    return result + "\033[0m"


def shine(text, offset=0, color=(255, 255, 0), bold=False, start_color=None, italics=False, underline=False,
          fade_out=False, preview=False, speed=None, *, smooth=False):
    style = ("\033[1m" if bold else "") + ("\033[3m" if italics else "") + ("\033[4m" if underline else "")
    if start_color is None:
        start_color = (255, 255, 255)
    if not animations_enabled() or (not preview and not getattr(setting, "text_shine", True)):
        r, g, b = color
        return f"\033[38;2;{r};{g};{b}m{style}{text}\033[0m"

    rate = animation_rate() if speed is None else speed
    offset *= rate if not fade_out else 1
    result = ""
    length = max(len(text), 1)

    # 🔁 cycle
    cycle = max(0, min(1, offset)) if fade_out else offset % 1.0

    # ⚙️ tuning
    active_window = 0.75   # how long shine is active
    width = 0.6           # how wide the shine is
    intensity = 1 / width if smooth else 3
    center = -width + cycle / active_window * (1 + 2 * width)
    quantize = round if smooth else int

    for i, char in enumerate(text):
        t = i / (length - 1) if length > 1 else 0

        if fade_out:
            strength = max(0, min(1, (cycle * (1 + width) - t) / width))
        elif cycle > active_window:
            strength = 0
        else:
            strength = max(0, 1 - abs(t - center) * intensity)
        if smooth:
            strength = strength * strength * (3 - 2 * strength)

        r = quantize(start_color[0] * (1 - strength) + color[0] * strength)
        g = quantize(start_color[1] * (1 - strength) + color[1] * strength)
        b = quantize(start_color[2] * (1 - strength) + color[2] * strength)
        result += f"\033[38;2;{r};{g};{b}m{style}{char}"
    return result + "\033[0m"


def flipboard(text, offset=0, color=(255, 255, 0), bold=False, italics=False, underline=False, start_text=None, quick=False, preview=False):
    style = ("\033[1m" if bold else "") + ("\033[3m" if italics else "") + ("\033[4m" if underline else "")
    if isinstance(color, str):
        text_color = color
    else:
        r, g, b = color
        text_color = f"\033[38;2;{r};{g};{b}m"
    if not animations_enabled() or (not preview and not getattr(setting, "flipboard_animations", False)) or offset >= 1:
        return f"{text_color}{style}{text}\033[0m"
    if offset <= 0:
        if start_text is not None:
            return f"{text_color}{style}{start_text[:len(text)].ljust(len(text))}\033[0m"
        return " " * len(text)

    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    if start_text is not None:
        start_text = start_text[:len(text)].ljust(len(text))
        result = ""
        for i, char in enumerate(text):
            start = alphabet.find(start_text[i].lower())
            if start < 0:
                start = (i * 11 + 7) % len(alphabet)
            target = alphabet.find(char.lower())
            progress = min(1, offset / (0.65 + (i % 4) * 0.08))
            if progress >= 1 or start_text[i] == char:
                result += char
            elif quick:
                source = start_text[i]
                if source.isascii() and source.isdigit() and char.isascii() and char.isdigit():
                    distance = (int(char) - int(source)) % 10
                    if distance > 5:
                        distance -= 10
                    result += str((int(source) + round(progress * distance)) % 10)
                else:
                    letters = source + char
                    result += letters[1 if progress >= 0.5 else 0]
            else:
                distance = (target - start) % len(alphabet)
                step = int(progress * (len(alphabet) * 2 + distance))
                if step == 0:
                    result += start_text[i]
                else:
                    letter = alphabet[(start + step) % len(alphabet)]
                    result += letter.upper() if char.isupper() else letter
        return f"{text_color}{style}{result}\033[0m"
    step = min(len(alphabet) - 1, int(offset * len(alphabet)))
    result = ""
    for char in text:
        if char.isspace():
            result += char
            continue
        target = alphabet.find(char.lower())
        if target < 0:
            result += alphabet[step]
        else:
            letter = alphabet[min(step, target)]
            result += letter.upper() if char.isupper() else letter
    return f"{text_color}{style}{result}\033[0m"


def background_blocks(text, default_background=None):
    # use colored spaces instead of blocks; keep the text color as the background
    if not text or "█" not in text:
        return text

    result = []
    foreground = None
    cursor = 0

    def append_cells(chunk):
        for char in chunk:
            if char != "█":
                result.append(char)
                continue
            if foreground is None:
                if default_background is None:
                    result.append(" ")
                else:
                    result.extend((default_background, " ", unbg))
            else:
                result.extend((rgback(*foreground), " ", unbg))

    for match in _SGR_PATTERN.finditer(text):
        append_cells(text[cursor:match.start()])
        sequence = match.group(0)
        params = match.group(1)
        values = [part for part in params.split(";") if part]
        if params in ("0", "39") or "39" in values:
            foreground = None
        elif (
            len(values) >= 5
            and values[0] == "38"
            and values[1] == "2"
        ):
            try:
                foreground = tuple(int(value) for value in values[2:5])
            except ValueError:
                foreground = None
        result.append(sequence)
        cursor = match.end()

    append_cells(text[cursor:])
    return "".join(result)


def bignumber_db(digit):
    art = {
        '0': [
            "  ████  ",
            "██    ██",
            "██    ██",
            "██    ██",
            "  ████  "
        ],
        '1': [
            "  ██  ",
            "████  ",
            "  ██  ",
            "  ██  ",
            "██████"
        ],
        '2': [
            "  ████  ",
            "██    ██",
            "    ██  ",
            "  ██    ",
            "████████"
        ],
        '3': [
            "  ████  ",
            "██    ██",
            "   ███  ",
            "██    ██",
            "  ████  "
        ],
        '4': [
            "██    ██",
            "██    ██",
            "████████",
            "      ██",
            "      ██"
        ],
        '5': [
            "████████",
            "██      ",
            "██████  ",
            "      ██",
            "██████  "
        ],
        '6': [
            "  █████ ",
            "██      ",
            "██████  ",
            "██    ██",
            "  ████  "
        ],
        '7': [
            "████████",
            "      ██",
            "    ██  ",
            "  ██    ",
            "  ██    "
        ],
        '8': [
            "  ████  ",
            "██    ██",
            "  ████  ",
            "██    ██",
            "  ████  "
        ],
        '9': [
            "  ████  ",
            "██    ██",
            "  ██████",
            "      ██",
            " █████  "
        ]
    }
    return art.get(digit, ["        "] * 5)


def bignumber(number_str, display=False, background=None):
    if not number_str.isdigit() or len(number_str) < 1 or len(number_str) > 3:
        return None

    # white by default, other screens can choose their own background
    if background is None:
        background = globals().get(
            "xbf",
            "\x1b[48;2;242;242;242m",
        )

    digit_arts = [bignumber_db(digit) for digit in number_str]
    
    result_lines = []
    for line_idx in range(5):
        line_parts = [art[line_idx] for art in digit_arts]
        line = "  ".join(line_parts)
        result_lines.append(background_blocks(line, background))

    if display:
        print("\n".join(result_lines))
    
    return result_lines


# Inventory and fragment mechanics
def excess_xp_gold(xp):
    """Original House rate: 4x for 5k XP, 2x for the next 10k, then 1x."""
    xp = max(0, int(xp))
    return min(xp, 5000) * 4 + min(max(0, xp - 5000), 10000) * 2 + max(0, xp - 15000)


@save_operation
def convert_excess_xp():
    """Convert stored XP at the character cap with one atomic player save."""
    player.load()
    if player.level < CHARACTER_MAX_LEVEL or player.xp <= 0:
        return 0, 0
    xp = player.xp
    gold = excess_xp_gold(xp)
    previous = vars(player).copy()
    try:
        player.xp = 0
        player.money += gold
        player.save()
    except Exception:
        vars(player).clear()
        vars(player).update(previous)
        raise
    return xp, gold


def get_item_max_level(category):
    return {
        "Weapons": WEAPON_MAX_LEVEL,
        "Bodywear": ARMOR_MAX_LEVEL,
        "Helmets": HEADWEAR_MAX_LEVEL,
        "Fragments": FRAGMENT_MAX_LEVEL,
    }.get(category)


def clamp_item_level(level, category):
    try:
        parsed = int(level)
    except Exception:
        parsed = 0

    max_level = get_item_max_level(category)
    if max_level is None:
        return max(0, parsed)
    return max(0, min(parsed, max_level))


def required_player_level_for_item(item_level, category):
    level = clamp_item_level(item_level, category)
    if level <= 1:
        return 0
    if category == "Weapons":
        return level * 4
    if category in ("Bodywear", "Helmets"):
        return level * 5
    if category == "Fragments":
        if level <= 3:
            return 0
        if level <= 6:
            return 20
        if level <= 9:
            return 40
        if level <= 12:
            return 60
        return 80
    return level


def _clear_object(obj):
    for attr in list(vars(obj).keys()):
        delattr(obj, attr)


def _reset_object(obj, defaults):
    _clear_object(obj)
    for key, value in defaults.items():
        setattr(obj, key, value)


def _load_armor_item_fields(target, parts, category):
    from types import SimpleNamespace
    destination, target = target, SimpleNamespace()
    target.type_raw = parts[0] if len(parts) > 0 else None
    target.rarity = parts[1] if len(parts) > 1 else None
    target.name = parts[2] if len(parts) > 2 else None
    raw_level = int(parts[3]) if len(parts) > 3 and parts[3] else 0
    target.level = clamp_item_level(raw_level, category)
    stored_defense = float(parts[4]) if len(parts) > 4 and parts[4] else 0.0
    target.description = parts[5] if len(parts) > 5 else ""
    target.ability = parts[6] if len(parts) > 6 else ""
    target.locked = int(parts[7]) if len(parts) > 7 and parts[7] != "" else 0

    if len(parts) > 8 and parts[8] != "":
        target.defense = stored_defense
        target.level_power = float(parts[8])
    else:
        # old armor files stored scaled defense in field five
        target.level_power = ARMOR_LEVEL_POWER_DEFAULTS.get(target.rarity, 0.035)
        target.defense = get_base_equipment_stat(
            stored_defense,
            target.level,
            target.level_power,
        )
    get_scaled_equipment_stat(target, "defense")
    _clear_object(destination)
    vars(destination).update(vars(target))
    return destination


def _armor_item_parts(target, category):
    target.level = clamp_item_level(getattr(target, "level", 0), category)
    return [
        str(getattr(target, "type_raw", "") or ""),
        str(getattr(target, "rarity", "") or ""),
        str(getattr(target, "name", "") or ""),
        str(getattr(target, "level", 0)),
        str(getattr(target, "defense", 0)),
        str(getattr(target, "description", "") or ""),
        str(getattr(target, "ability", "") or ""),
        str(getattr(target, "locked", 0)),
        str(getattr(target, "level_power", 0.0)),
    ]


def normalize_fragment_stat(stat_name):
    aliases = {
        "ATKP": "ATK %",
        "HP P": "HP %",
        "HPP": "HP %",
        "SPD": "Speed",
        "CRIT": "Crit Rate",
        "CRIT RATE": "Crit Rate",
        "CRIT DMG": "Crit Damage",
        "CRIT DAMAGE": "Crit Damage",
    }
    text = str(stat_name or "").strip()
    if not text or text.lower() == "none":
        return None
    return aliases.get(text.upper(), text)


def format_fragment_stat(stat_name, value, signed=False):


    stat_name = normalize_fragment_stat(stat_name) or "Unknown"
    value = compact_number(value)
    sign = "+" if signed and float(value) >= 0 else ""
    value = format_number(value)
    if stat_name in FRAGMENT_PERCENT_STATS:
        label = stat_name[:-2] if stat_name.endswith(" %") else stat_name
        return f"{sign}{value}% {label}"
    return f"{sign}{value} {stat_name}"


def format_fragment_set_effect(effect_name, value):


    labels = {
        "atk_percent": ("ATK", True),
        "def_percent": ("DEF", True),
        "hp_percent": ("HP", True),
        "speed": ("Speed", False),
        "crit_rate": ("Crit Rate", True),
        "crit_damage": ("Crit Damage", True),
        "damage_taken_percent": ("Damage Taken", True),
        "healing_received_percent": ("Healing Received", True),
    }
    label, percent = labels.get(
        effect_name,
        (effect_name.replace("_", " ").title(), False),
    )
    value = compact_number(value)
    sign = "+" if float(value) >= 0 else ""
    value = format_number(value)
    suffix = "%" if percent else ""
    return f"{sign}{value}{suffix} {label}"


def get_fragment_main_stat_value(fragment_obj, level=None):


    stat_name = normalize_fragment_stat(getattr(fragment_obj, "main_stat", None))
    if stat_name not in FRAGMENT_MAIN_STATS:
        return 0
    if level is None:
        level = getattr(fragment_obj, "level", 1)
    level = clamp_item_level(level, "Fragments")
    per_level = FRAGMENT_MAIN_STATS[stat_name][1]
    base_value = float(getattr(fragment_obj, "main_stat_value", 0))
    return compact_number(base_value + per_level * max(0, level - 1))


def get_fragment_main_stat_base(final_value, stat_name, level):


    stat_name = normalize_fragment_stat(stat_name)
    per_level = FRAGMENT_MAIN_STATS.get(stat_name, ((0, 0), 0))[1]
    return compact_number(float(final_value) - per_level * max(0, int(level) - 1))


def generate_fragment_main_stat(stat_name=None):


    if stat_name is None:
        stat_name = random.choice(tuple(FRAGMENT_MAIN_STATS))
    stat_name = normalize_fragment_stat(stat_name)
    if stat_name not in FRAGMENT_MAIN_STATS:
        raise ValueError(f"Unknown fragment main stat: {stat_name}")
    value_range = FRAGMENT_MAIN_STATS[stat_name][0]
    if isinstance(value_range[0], int) and isinstance(value_range[1], int):
        value = random.randint(*value_range)
    else:
        value = random.uniform(*value_range)
    return stat_name, compact_number(value)


def get_fragment_substats(fragment_obj):


    substats = []
    index = 1
    while hasattr(fragment_obj, f"substat{index}"):
        stat_name = normalize_fragment_stat(getattr(fragment_obj, f"substat{index}", None))
        if stat_name:
            substats.append((
                stat_name,
                compact_number(getattr(fragment_obj, f"substat{index}_value", 0)),
            ))
        index += 1
    return substats


def generate_fragment_substat(excluded_stats=()):
    excluded = {normalize_fragment_stat(stat) for stat in excluded_stats}
    available = [stat for stat in FRAGMENT_SUBSTAT_RANGES if stat not in excluded]
    if not available:
        return None
    stat_name = random.choice(available)
    minimum, maximum = FRAGMENT_SUBSTAT_RANGES[stat_name]
    return stat_name, random.randint(minimum, maximum)


def apply_fragment_substats(fragment_obj, target_level):
    existing = get_fragment_substats(fragment_obj)
    needed = min(3, clamp_item_level(target_level, "Fragments") // 5) - len(existing)
    additions = []
    while len(additions) < needed:
        excluded = [getattr(fragment_obj, "main_stat", None)]
        excluded.extend(stat for stat, _ in existing + additions)
        generated = generate_fragment_substat(excluded)
        if generated is None:
            break
        additions.append(generated)
    for stat_name, value in additions:
        index = len(existing) + 1
        setattr(fragment_obj, f"substat{index}", stat_name)
        setattr(fragment_obj, f"substat{index}_value", value)
        existing.append((stat_name, value))
    return additions


def fragment_item_parts(fragment_obj):
    parts = [
        str(getattr(fragment_obj, "slot", "Bracelet")),
        str(getattr(fragment_obj, "name", "Unnamed Fragment")),
        str(clamp_item_level(getattr(fragment_obj, "level", 1), "Fragments")),
        str(normalize_fragment_stat(getattr(fragment_obj, "main_stat", "ATK"))),
        str(getattr(fragment_obj, "main_stat_value", 0)),
        str(
            getattr(
                fragment_obj,
                "set_name",
                getattr(fragment_obj, "set", "Warrior"),
            )
        ),
        str(int(getattr(fragment_obj, "locked", 0))),
    ]
    for stat_name, value in get_fragment_substats(fragment_obj):
        parts.extend((str(stat_name), str(value)))
    return parts


def load_fragment_item_fields(target, parts):


    from types import SimpleNamespace
    destination, target = target, SimpleNamespace()
    if parts and parts[0] in FRAGMENT_SLOTS:
        target.slot = parts[0]
        target.name = parts[1] if len(parts) > 1 else f"Unnamed {target.slot}"
        target.level = clamp_item_level(parts[2] if len(parts) > 2 else 1, "Fragments")
        target.main_stat = normalize_fragment_stat(parts[3] if len(parts) > 3 else "ATK")
        target.main_stat_value = float(parts[4]) if len(parts) > 4 and parts[4] else 0
        target.set_name = parts[5] if len(parts) > 5 and parts[5] in FRAGMENT_SETS else "Warrior"
        target.set = target.set_name
        target.locked = int(parts[6]) if len(parts) > 6 and parts[6] else 0
        stat_parts = parts[7:]
    else:
        target.name = parts[0] if parts else "Legacy Fragment"
        target.slot = next(
            (slot for slot in FRAGMENT_SLOTS if slot.lower() in target.name.lower()),
            "Bracelet",
        )
        target.level = clamp_item_level(parts[1] if len(parts) > 1 else 1, "Fragments")
        target.main_stat = normalize_fragment_stat(parts[2] if len(parts) > 2 else "ATK")
        final_value = float(parts[3]) if len(parts) > 3 and parts[3] else 0
        target.main_stat_value = get_fragment_main_stat_base(
            final_value,
            target.main_stat,
            target.level,
        )
        target.set_name = "Warrior"
        target.set = target.set_name
        target.locked = 0
        stat_parts = parts[4:]

    if not math.isfinite(target.main_stat_value):
        raise ValueError("Fragment stats must be finite numbers.")
    target.type_raw = target.slot.lower()
    target.rarity = None
    target.description = f"{target.set_name} set {target.slot.lower()} fragment."
    target.ability = ""
    index = 1
    for offset in range(0, len(stat_parts) - 1, 2):
        stat_name = normalize_fragment_stat(stat_parts[offset])
        if not stat_name or stat_name == target.main_stat:
            continue
        if stat_name in {
            normalize_fragment_stat(getattr(target, f"substat{i}", None))
            for i in range(1, index)
        }:
            continue
        try:
            value = compact_number(stat_parts[offset + 1])
            if not math.isfinite(value):
                raise ValueError("Fragment stats must be finite numbers.")
        except (TypeError, ValueError):
            continue
        setattr(target, f"substat{index}", stat_name)
        setattr(target, f"substat{index}_value", value)
        index += 1
        if index > 3:
            break
    _clear_object(destination)
    vars(destination).update(vars(target))
    return destination


def create_fragment(slot=None, main_stat=None, set_name=None, level=1):


    slot = slot if slot in FRAGMENT_SLOTS else random.choice(FRAGMENT_SLOTS)
    set_name = set_name if set_name in FRAGMENT_SETS else random.choice(tuple(FRAGMENT_SETS))
    main_stat, main_value = generate_fragment_main_stat(main_stat)
    created = FragmentData()
    created.slot = slot
    created.type_raw = slot.lower()
    created.rarity = None
    created.name = f"{set_name} {slot}"
    created.level = clamp_item_level(level, "Fragments")
    created.main_stat = main_stat
    created.main_stat_value = main_value
    created.set_name = set_name
    created.set = created.set_name
    created.locked = 0
    created.description = f"{set_name} set {slot.lower()} fragment."
    created.ability = ""
    apply_fragment_substats(created, created.level)
    return created


def spawn_fragment(fragment_obj):
    fragments_dir = Path("Items/Fragments")
    fragments_dir.mkdir(parents=True, exist_ok=True)
    item_ids = []
    for path in fragments_dir.glob("item*.txt"):
        match = re.fullmatch(r"item(\d+)\.txt", path.name)
        if match:
            item_ids.append(int(match.group(1)))
    existing_ids = set(item_ids)
    item_id = 1
    while item_id in existing_ids:
        item_id += 1
    path = fragments_dir / f"item{item_id}.txt"
    write_file(path, ";;".join(fragment_item_parts(fragment_obj)))
    return item_id


def fragment_slot_path(slot):
    if slot not in FRAGMENT_SLOTS:
        return None
    return f"Items/active_fragment_{slot.lower()}"


def migrate_legacy_fragment_slot():


    for slot in FRAGMENT_SLOTS:
        path = fragment_slot_path(slot)
        if read(path, default=None) is None:
            update(path, "none")
    legacy_id = read("Items/active_fragment", default="none")
    if str(legacy_id).lower() in ("", "none", "0"):
        return
    if any(str(read(fragment_slot_path(slot), default="none")).lower() != "none"
           for slot in FRAGMENT_SLOTS):
        return
    try:
        legacy_fragment = load_item(int(legacy_id), "Fragments")
    except (OSError, ValueError):
        return
    update(fragment_slot_path(legacy_fragment.slot), legacy_id)
    update("Items/active_fragment", "none")


def load_item(item_id, category="Weapons"):


    # prepare item data
    items_dir = PROJECT_ROOT / "Items"

    # ─────────────────────────────────────────────
    # UNIVERSAL EQUIPPED LOADER (ID = 0)
    # ─────────────────────────────────────────────
    if str(item_id) == "0":
        migrate_legacy_fragment_slot()
        slot_map = {
            "active_weapon.txt": (
                "Weapons",
                item,
                {
                    "type_raw": None,
                    "type": "❌",
                    "rarity": None,
                    "name": None,
                    "level": 0,
                    "atk": 0,
                    "atkcrit": 0.0,
                    "substat": None,
                    "substat_value": 0,
                    "description": None,
                    "level_power": 0.0,
                    "ability": None,
                    "locked": 0,
                    "refine": 0,
                    "special": None,
                    "specialvalue": 0,
                },
            ),
            "active_body.txt": (
                "Bodywear",
                armor,
                {
                    "type_raw": None,
                    "rarity": None,
                    "name": None,
                    "level": 0,
                    "defense": 0,
                    "level_power": 0.0,
                    "description": None,
                    "ability": None,
                    "locked": 0,
                },
            ),
            "active_head.txt": (
                "Helmets",
                head,
                {
                    "type_raw": None,
                    "rarity": None,
                    "name": None,
                    "level": 0,
                    "defense": 0,
                    "level_power": 0.0,
                    "description": None,
                    "ability": None,
                    "locked": 0,
                },
            ),
            "active_fragment_bracelet.txt": (
                "Fragments",
                fragment_bracelet,
                {"name": None, "slot": "Bracelet", "level": 0, "locked": 0},
            ),
            "active_fragment_necklace.txt": (
                "Fragments",
                fragment_necklace,
                {"name": None, "slot": "Necklace", "level": 0, "locked": 0},
            ),
            "active_fragment_ring.txt": (
                "Fragments",
                fragment_ring,
                {"name": None, "slot": "Ring", "level": 0, "locked": 0},
            ),
        }

        for filename, (cat, obj, defaults) in slot_map.items():
            path = os.path.join(items_dir, filename)

            _reset_object(obj, defaults)

            if not os.path.exists(path):
                continue

            try:
                with open(path, "r", encoding="utf-8") as f:
                    content = f.readline().strip()
                if content.lower() == "none" or content == "":
                    continue
                active_id = int(content)
                if active_id <= 0:
                    raise ValueError("Invalid item ID")
                loaded = load_item(active_id, cat)
                if cat == "Fragments" and loaded.slot != defaults["slot"]:
                    raise ValueError("Wrong fragment slot")
            except (FileNotFoundError, ValueError, TypeError, IndexError, UnicodeError):
                _reset_object(obj, defaults)
                update(
                    os.path.splitext(os.path.join("Items", filename))[0],
                    "none",
                )
                continue
            if cat == "Fragments":
                _reset_object(obj, vars(loaded))

        return

    loaded = read_inventory_item(item_id, category)
    target_name = {"Weapons": "item", "Bodywear": "armor", "Helmets": "head", "Fragments": "fragment"}[category]
    target = globals()[target_name]
    _reset_object(target, vars(loaded))
    return target


def read_item_record(path):
    """Read the gear fields and optional persistent ID without changing the item."""
    with Path(path).open(encoding="utf-8") as source:
        line = source.readline().rstrip("\r\n")
        identity_line = source.readline().strip()
    identity = identity_line.removeprefix("gear-id=")
    return line, identity if identity_line.startswith("gear-id=") and re.fullmatch("[0-9a-f]{32}", identity) else None


def read_inventory_item(item_id, category):
    """Read a gear option without overwriting equipped runtime objects."""
    path = PROJECT_ROOT / "Items" / category / f"item{item_id}.txt"
    line, identity = read_item_record(path)
    loaded = _parse_inventory_item(line.strip().split(";;"), category)
    if identity:
        loaded.gear_id = identity
    return loaded


def _parse_inventory_item(parts, category):
    loaded = ItemData()
    if category == "Weapons":
        from Scripts.awakening import clean

        fields = (
            "type_raw", "rarity", "name", "level", "atk", "atkcrit", "substat",
            "substat_value", "description", "level_power", "ability", "locked", "refine",
        )
        for i, field in enumerate(fields):
            setattr(loaded, field, parts[i] if i < len(parts) else None)

        # Type conversions
        loaded.level = clamp_item_level(loaded.level, "Weapons")
        loaded.atk = int(loaded.atk)
        loaded.atkcrit = float(loaded.atkcrit)
        loaded.substat_value = int(loaded.substat_value)
        loaded.level_power = float(loaded.level_power)
        loaded.locked = int(loaded.locked)
        loaded.refine = max(
            0,
            min(WEAPON_REFINEMENT_MAX, int(loaded.refine or 0)),
        )
        # An optional field, which only awakened weapons have.
        loaded.awake = clean(parts[13]) if len(parts) > 13 else ""

        type_map = {
            None: "❌",
            "None": "❌",
            "bow": "🏹",
            "sword": "⚔️",
            "knife": "🔪",
            "dagger": "🗡️",
            "helmet": "⛑️",
            "bodywear": "👗",
            "book": "📖",
            "wand": "🪄",
            "axe": "🪓",
            "hammer": "⚒️",
            "pistol": "🔫",
            "flower": "🌹",
            "shoe": "👞",
            "ladder": "🪜",
        }

        loaded.type = type_map.get(loaded.type_raw, loaded.type_raw)
        if not math.isfinite(loaded.atkcrit):
            raise ValueError("Equipment stats must be finite numbers.")
        get_scaled_equipment_stat(loaded, "atk")
        return loaded

    # ───────────── HELMETS ─────────────
    elif category == "Helmets":
        return _load_armor_item_fields(loaded, parts, "Helmets")

    # ───────────── BODYWEAR ─────────────
    elif category == "Bodywear":
        return _load_armor_item_fields(loaded, parts, "Bodywear")

    # ───────────── FRAGMENTS ─────────────
    elif category == "Fragments":
        return load_fragment_item_fields(loaded, parts)

    else:
        raise ValueError(f"Unknown category: {category}")


def save_item(item_id, category="Weapons"):


    # prepare item data
    path = os.path.join(
        PROJECT_ROOT,
        "Items",
        category,
        f"item{item_id}.txt"
    )

    # ───────────── WEAPONS ─────────────
    if category == "Weapons":
        item.level = clamp_item_level(getattr(item, "level", 0), "Weapons")
        parts = [
            str(getattr(item, "type_raw", "") or ""),
            str(getattr(item, "rarity", "") or ""),
            str(getattr(item, "name", "") or ""),
            str(getattr(item, "level", 0)),
            str(getattr(item, "atk", 0)),
            str(getattr(item, "atkcrit", 0)),
            str(getattr(item, "substat", "") or ""),
            str(getattr(item, "substat_value", 0)),
            str(getattr(item, "description", "") or ""),
            str(getattr(item, "level_power", 0.0)),
            str(getattr(item, "ability", "") or ""),
            str(getattr(item, "locked", 0)),
            str(getattr(item, "refine", 0))
        ]
        if getattr(item, "awake", ""):
            parts.append(item.awake)

    # ───────────── HELMETS ─────────────
    elif category == "Helmets":
        parts = _armor_item_parts(head, "Helmets")

    # ───────────── BODYWEAR ─────────────
    elif category == "Bodywear":
        parts = _armor_item_parts(armor, "Bodywear")

    # ───────────── FRAGMENTS ─────────────
    elif category == "Fragments":
        fragment.level = clamp_item_level(getattr(fragment, "level", 1), "Fragments")
        parts = fragment_item_parts(fragment)

    else:
        raise ValueError(f"Unknown category: {category}")

    line = ";;".join(parts)
    try:
        _, identity = read_item_record(path)
    except (FileNotFoundError, UnicodeError):
        identity = None
    if identity is not None:
        line += f"\ngear-id={identity}"
    write_file(path, line)


def effective_weapon_base(target, level=None, *, base_atk=None):
    """Catch up older weapons without changing their saved attack or growth."""
    level = int(getattr(target, "level", 0) if level is None else level)
    base = float(getattr(target, "atk", 0) if base_atk is None else base_atk)
    floor = .8 * (8 + 12 * level)
    if level < 2 or base >= floor or not math.isfinite(base):
        return base

    # Barrow saves the exchanged base, not how much was traded for critical
    # damage. Its name and story identify it even after upgrades or refinement.
    from Scripts.wares import BARROW_WEAPONS
    story = BARROW_WEAPONS.get(getattr(target, "name", None))
    if story and story == getattr(target, "description", None):
        return base
    return floor


def get_scaled_equipment_stat(target, base_stat, level=None, *, base_atk=None):
    try:
        level = int(getattr(target, "level", 0) if level is None else level)
        if base_stat == "atk":
            base = effective_weapon_base(target, level, base_atk=base_atk)
        else:
            base = float(getattr(target, base_stat, 0))
        growth = float(getattr(target, "level_power", 0))
        if not math.isfinite(base) or not math.isfinite(growth):
            raise ValueError("Equipment stats must be finite numbers.")
        scaled = base * ((1 + growth) ** level)
        if not isinstance(scaled, (int, float)) or not math.isfinite(scaled):
            raise ValueError("Equipment growth exceeds the supported stat range.")
        return round(scaled)
    except (OverflowError, TypeError) as error:
        raise ValueError("Equipment growth exceeds the supported stat range.") from error


def get_base_equipment_stat(scaled_value, level, level_power):
    if not math.isfinite(float(scaled_value)) or not math.isfinite(float(level_power)):
        raise ValueError("Equipment stats must be finite numbers.")
    try:
        growth = (1 + float(level_power)) ** max(0, int(level))
    except OverflowError as error:
        raise ValueError("Equipment growth exceeds the supported stat range.") from error
    if not growth:
        return float(scaled_value)
    return round(float(scaled_value) / growth, 6)


def get_actual_atk(item_obj=None, level=None, *, base_atk=None):
    target = item_obj if item_obj is not None else item
    return get_scaled_equipment_stat(target, "atk", level, base_atk=base_atk)


def weapon_crit_damage(item_obj, *, stored=None):
    """Effective weapon bonus; saved rolls and their upgrade increments stay reversible."""
    bonus = float(getattr(item_obj, "atkcrit", 0) if stored is None else stored)
    return round(bonus * .7, 6) if gift_of(item_obj) == "shark" else bonus


def get_actual_defense(item_obj, level=None):
    return get_scaled_equipment_stat(item_obj, "defense", level)


def scale_fragment_bonus(key, value, hero_level):
    """Apply equipped bonuses without altering the fragment's stored rolls."""
    scaled = float(value) * FRAGMENT_BONUS_SCALES.get(key, 1.0)
    if key == "hp_flat":
        scaled *= 0.2 + 0.8 * min(19, max(0, int(hero_level) - 1)) / 19
    if key == "hp_percent":
        return round(scaled)
    return compact_number(scaled)


def scale_fragment_stat(stat_name, value, hero_level):
    stat_keys = {
        "ATK": "atk_flat",
        "ATK %": "atk_percent",
        "HP": "hp_flat",
        "HP %": "hp_percent",
        "DEF": "def_flat",
        "Speed": "speed",
        "Crit Rate": "crit_rate",
        "Crit Damage": "crit_damage",
    }
    normalized = normalize_fragment_stat(stat_name)
    return scale_fragment_bonus(stat_keys.get(normalized, ""), value, hero_level)


def fragment_stat_icon(stat_name):
    return {
        "ATK": "⚔",
        "ATK %": "⚔",
        "HP": "♥",
        "HP %": "♥",
        "DEF": "🛡",
        "Speed": "➟",
        "Crit Rate": "✦",
        "Crit Damage": "✴",
    }.get(normalize_fragment_stat(stat_name), "•")


FRAGMENT_STAT_COLORS = {
    "ATK": (246, 112, 96),
    "ATK %": (255, 166, 86),
    "HP": (108, 214, 126),
    "HP %": (186, 232, 104),
    "DEF": (112, 162, 248),
    "Speed": (104, 226, 230),
    "Crit Rate": (252, 222, 104),
    "Crit Damage": (242, 132, 216),
}


def fragment_stat_color(stat_name):
    """The color a substat keeps wherever it is shown."""
    return FRAGMENT_STAT_COLORS.get(normalize_fragment_stat(stat_name), (226, 230, 238))


def fragment_substat_labels(fragment_obj, hero_level):
    """Return (color, value, name) for every substat, as in (color, "+2%", "Crit Rate")."""
    labels = []
    for stat, value in get_fragment_substats(fragment_obj):
        text = format_fragment_stat(stat, scale_fragment_stat(stat, value, hero_level), signed=True)
        labels.append((fragment_stat_color(stat), *text.split(" ", 1)))
    return labels


def get_fragment_bonuses(fragments=None, *, hero_level, include_sets=True):
    bonuses = {
        "atk_flat": 0,
        "atk_percent": 0,
        "hp_flat": 0,
        "hp_percent": 0,
        "def_flat": 0,
        "def_percent": 0,
        "speed": 0,
        "crit_rate": 0,
        "crit_damage": 0,
        "damage_taken_percent": 0,
        "healing_received_percent": 0,
    }
    stat_keys = {
        "ATK": "atk_flat",
        "ATK %": "atk_percent",
        "HP": "hp_flat",
        "HP %": "hp_percent",
        "DEF": "def_flat",
        "Speed": "speed",
        "Crit Rate": "crit_rate",
        "Crit Damage": "crit_damage",
    }
    if fragments is None:
        fragments = FRAGMENT_EQUIPPED_OBJECTS.values()
    equipped = [piece for piece in fragments if getattr(piece, "name", None)]
    for equipped_fragment in equipped:
        main_key = stat_keys.get(normalize_fragment_stat(equipped_fragment.main_stat))
        if main_key:
            bonuses[main_key] += scale_fragment_bonus(
                main_key,
                get_fragment_main_stat_value(equipped_fragment),
                hero_level,
            )
        for stat_name, value in get_fragment_substats(equipped_fragment):
            key = stat_keys.get(stat_name)
            if key:
                bonuses[key] += scale_fragment_bonus(key, value, hero_level)

    set_counts = {}
    for equipped_fragment in equipped:
        set_name = getattr(
            equipped_fragment,
            "set_name",
            getattr(equipped_fragment, "set", None),
        )
        if set_name in FRAGMENT_SETS:
            set_counts[set_name] = set_counts.get(set_name, 0) + 1
    active_sets = []
    active_set_details = []
    for set_name, count in set_counts.items() if include_sets else ():
        for pieces in (2, 3):
            if count >= pieces:
                label = f"{set_name} {pieces}pc"
                effects = FRAGMENT_SETS[set_name][pieces]
                active_sets.append(label)
                descriptions = []
                for key, value in effects.items():
                    bonus = scale_fragment_bonus(key, value, hero_level)
                    bonuses[key] += bonus
                    descriptions.append(format_fragment_set_effect(key, bonus))
                active_set_details.append((label, ", ".join(descriptions)))
    bonuses["active_sets"] = active_sets
    bonuses["active_set_details"] = active_set_details
    return bonuses


def get_ability(iname):
    if setting.simplify_tutorials:
        if not iname:
            return "No item ability."
        if iname.lower() == "krita user manual":
            return "Hits add permanent dizziness. The effect stacks."
        if iname.lower() == "befriend a shark in 30 days":
            return "A shark attacks after you. It cannot be killed."
        return "No ability available for this item."
    if not iname:
        return f"{xlyellow}{bold}No ability{reset} is associated with this item."
    if iname.lower() == "Krita User Manual".lower():
        return f"Hitting an enemy makes it panic about color theory → it gets {xlyellow}{bold}dizzy {reset}permanently (stackable)."
    elif iname.lower() == "Befriend a Shark in 30 Days".lower():
        return f"A cute shark will attack after you do! He's considered a {xlyellow}{bold}phantom {reset} and so can't be killed."
    else:
        return f"{xlyellow}{bold}No ability{reset} is associated with this item yet. Hold tight for more info in a later update!"


def inv_active_path(category, item_obj=None):
    if category == "Fragments":
        return fragment_slot_path(getattr(item_obj, "slot", None))
    return {
        "Weapons": "Items/active_weapon",
        "Bodywear": "Items/active_body",
        "Helmets": "Items/active_head",
    }.get(category)


def inv_active_paths(category):
    if category == "Fragments":
        return [fragment_slot_path(slot) for slot in FRAGMENT_SLOTS]
    path = inv_active_path(category)
    return [path] if path else []


def inventory_item_is_protected(item_id, category):
    return getattr(setting, "protect_equipped_gear", True) and any(
        str(read(path, default="none")).strip() == str(item_id)
        for path in inv_active_paths(category)
    )


def inv_item_number_marker(category, item_id, item_obj):
    # show a checkmark for equipped fragments


    if category == "Fragments":
        equipped_path = inv_active_path(category, item_obj)
        equipped_id = read(equipped_path, default="none") if equipped_path else "none"
        if str(item_id) == str(equipped_id).strip():
            return "✓"
    return "›"


def supports_comparison(category):
    return category in INVENTORY_COMPARISON_CATEGORIES


def inv_compare_value(item_obj, category):
    if not supports_comparison(category):
        raise ValueError(f"{category} items do not support comparison.")
    if category == "Weapons":
        final_atk = get_actual_atk(item_obj)
        fragment_bonuses = get_fragment_bonuses(hero_level=player.level)
        crit_bonus = (weapon_crit_damage(item_obj) + fragment_bonuses["crit_damage"]) / 100
        crit_rate = 15 + (int(player.level) // 10)
        if getattr(item_obj, "substat", None) == "Crit Rate":
            crit_rate += item_obj.substat_value
        crit_rate += fragment_bonuses["crit_rate"]
        crit_rate = max(0, min(100, crit_rate)) / 100
        metric = setting.weapon_comparison_metric
        if metric == "Normal damage":
            return float(final_atk)
        if metric == "Critical damage":
            return float(final_atk) * (1 + crit_bonus)
        return float(final_atk) * (1 + crit_rate * crit_bonus)
    return float(get_actual_defense(item_obj))


def item_level_display(item_obj, category):
    level = clamp_item_level(getattr(item_obj, "level", 0), category)
    max_level = get_item_max_level(category)
    if max_level is None:
        return str(level)
    return f"{level}/{max_level}"


def round_upgrade_price(price):
    price = max(0, round(price))
    if price > 5000:
        return round(price, -2)
    if price > 100:
        return round(price, -1)
    return price


def _equipment_price(rarity, level):
    base_cost = ITEM_UPGRADE_BASE_COSTS.get(rarity, 25)
    return max(1, round_upgrade_price(base_cost * (1.14 ** (level - 1))))


def item_upgrade_cost_for_level(item_obj, target_level, category=None):
    """Undiscounted price, also used to price refinement."""
    level = max(1, int(target_level))
    if category == "Fragments" or hasattr(item_obj, "slot"):
        return max(1, round(8 * (1.22 ** (level - 1))))
    return _equipment_price(getattr(item_obj, "rarity", None), level)


def _upgrade_prices(item_obj, category, levels, hero_level=None):
    maximum = get_item_max_level(category)
    if maximum is None:
        return
    current = clamp_item_level(getattr(item_obj, "level", 0), category)
    target = min(maximum, current + max(0, int(levels)))
    discount_until = 0
    if category != "Fragments":
        cap = max_item_level_for_player(category, player.level if hero_level is None else hero_level)
        discount_until = cap - 3
    for level in range(current + 1, target + 1):
        price = item_upgrade_cost_for_level(item_obj, level, category)
        yield price // 2 if level <= discount_until else price


def item_upgrade_cost(item_obj, category, levels, *, hero_level=None):
    return sum(_upgrade_prices(item_obj, category, levels, hero_level))


def max_item_level_for_player(category, player_level):
    max_level = get_item_max_level(category)
    if max_level is None:
        return 0

    usable_level = 1
    for level in range(2, max_level + 1):
        if required_player_level_for_item(level, category) > int(player_level):
            break
        usable_level = level
    return usable_level


def max_affordable_upgrade_levels(item_obj, category, max_levels, gold):
    affordable_levels = 0
    for price in _upgrade_prices(item_obj, category, max_levels):
        if price > gold:
            break
        gold -= price
        affordable_levels += 1
    return affordable_levels


def apply_item_upgrade(item_obj, category, levels):
    # check the upgrade first, then spend the currency
    current_level = clamp_item_level(getattr(item_obj, "level", 0), category)
    max_level = get_item_max_level(category)
    if max_level is None:
        return False, 0

    requested_levels = max(0, int(levels))
    usable_level = min(
        max_level,
        max_item_level_for_player(category, player.level),
    )
    target_level = min(max_level, current_level + requested_levels)
    total_cost = item_upgrade_cost(item_obj, category, requested_levels)
    # fragments use dust, other equipment uses gold
    if category == "Fragments":
        currency_attr = "dust"
    else:
        currency_attr = "money"
    currency = getattr(player, currency_attr, 0)
    if (
        requested_levels <= 0
        or target_level > usable_level
        or target_level - current_level != requested_levels
        or currency < total_cost
    ):
        return False, total_cost

    if category == "Fragments":
        # roll new substats only after the upgrade checks passed
        apply_fragment_substats(item_obj, target_level)
    setattr(player, currency_attr, currency - total_cost)
    item_obj.level = target_level
    return True, total_cost


def weapon_refinement_cost(item_obj, target_stage):
    # gold needed for this refinement stage (starts at 1)
    target_stage = max(1, min(WEAPON_REFINEMENT_MAX, int(target_stage)))
    level_25_cost = item_upgrade_cost_for_level(
        item_obj,
        WEAPON_MAX_LEVEL,
        "Weapons",
    )
    return round_upgrade_price(level_25_cost * (1.5 + target_stage * 0.75))


def weapon_refinement_preview(item_obj):
    # calculate the next refinement without changing the weapon yet
    current_stage = max(0, int(getattr(item_obj, "refine", 0)))
    target_stage = min(WEAPON_REFINEMENT_MAX, current_stage + 1)
    at_max = current_stage >= WEAPON_REFINEMENT_MAX
    target_base_atk = int(getattr(item_obj, "atk", 0))
    if not at_max:
        target_base_atk = max(
            target_base_atk + 1,
            round(target_base_atk * (1 + WEAPON_REFINEMENT_ATK_RATE)),
        )
    # Keep the saved refinement reversible, but show the same ATK as equipping it.
    target_actual_atk = get_actual_atk(item_obj, base_atk=target_base_atk)

    target_crit_damage = float(getattr(item_obj, "atkcrit", 0))
    if not at_max:
        target_crit_damage += WEAPON_REFINEMENT_CRIT_DAMAGE
    # max refinement has no next upgrade cost
    if at_max:
        gold_cost = 0
        dust_cost = 0
    else:
        gold_cost = 0
        dust_cost = WEAPON_REFINEMENT_DUST_BASE_COST * target_stage

    return {
        "current_stage": current_stage,
        "target_stage": target_stage,
        "target_base_atk": target_base_atk,
        "target_actual_atk": target_actual_atk,
        "target_crit_damage": target_crit_damage,
        "gold_cost": gold_cost,
        "dust_cost": dust_cost,
    }


def apply_weapon_refinement(item_obj):
    # check gold and dust before upgrading
    no_cost = {"gold": 0, "dust": 0}
    current_stage = max(0, int(getattr(item_obj, "refine", 0)))
    if (
        int(getattr(item_obj, "level", 0)) < WEAPON_MAX_LEVEL
        or current_stage >= WEAPON_REFINEMENT_MAX
    ):
        return False, no_cost

    preview = weapon_refinement_preview(item_obj)
    costs = {
        "gold": preview["gold_cost"],
        "dust": preview["dust_cost"],
    }
    if (
        getattr(player, "money", 0) < costs["gold"]
        or getattr(player, "dust", 0) < costs["dust"]
    ):
        return False, costs

    player.money -= costs["gold"]
    player.dust -= costs["dust"]
    item_obj.atk = preview["target_base_atk"]
    item_obj.atkcrit = preview["target_crit_damage"]
    item_obj.refine = preview["target_stage"]
    return True, costs


def item_stat_preview(item_obj, category, level, *, hero_level=None):
    if category == "Weapons":
        return get_actual_atk(item_obj, level=level)
    if category == "Fragments":
        return scale_fragment_stat(
            item_obj.main_stat,
            get_fragment_main_stat_value(item_obj, level=level),
            player.level if hero_level is None else hero_level,
        )
    return get_actual_defense(item_obj, level=level)


@lru_cache(maxsize=512)
def _salvage_gold(category, rarity, level):
    multiplier, bonus, _ = ITEM_RARITY_VALUES.get(rarity, (1, 100, 10))
    # Level 1 has no gate. The large jump to the next gate can otherwise
    # make upgrading just to salvage profitable, especially on cheap armour.
    gold = 0
    for target in range(level + 1):
        first = max(1, required_player_level_for_item(target, category))
        gold_card = round((35 + 12 * first) * .5)
        value = min(round(multiplier * target ** 2 / 98 + bonus), gold_card * 3 // 4)
        gold = min(value, gold + _equipment_price(rarity, target) // 2 - 1) if target else value
    return gold


def item_salvage_rewards(item_obj, category):
    if category == "Fragments":
        level = clamp_item_level(getattr(item_obj, "level", 1), category)
        return 0, max(2, round(level * 1.5))

    rarity = getattr(item_obj, "rarity", None)
    dust_multiplier, _, dust_bonus = ITEM_RARITY_VALUES.get(rarity, (1, 100, 10))
    level = clamp_item_level(getattr(item_obj, "level", 0), category)
    gold = _salvage_gold(category, rarity, level)
    if category == "Weapons":
        level_power = max(0.0, float(getattr(item_obj, "level_power", 0)))
        dust = round((dust_multiplier * level * level_power) / 150 + dust_bonus)
    else:
        dust = round((dust_multiplier * level) / 150 + dust_bonus)
    if dust >= 1000:
        dust = round(dust, -1)
    return gold, dust


@save_operation
def remove_inventory_item(item_id, category, length):
    # delete the item and update the remaining item numbers
    # remember equipped items before moving files


    equipped_ids = {}
    for equipped_path in inv_active_paths(category):
        try:
            equipped_ids[equipped_path] = int(read(equipped_path, default="none"))
        except (TypeError, ValueError):
            equipped_ids[equipped_path] = None

    if getattr(setting, "protect_equipped_gear", True) and item_id in equipped_ids.values():
        return False

    target = os.path.join(PROJECT_ROOT, "Items", category, f"item{item_id}.txt")
    if not os.path.exists(target):
        return False
    backup_before_write(PROJECT_ROOT, target, "", setting.backup_count)
    os.remove(target)

    # move the remaining files down
    for i in range(item_id + 1, length + 1):
        src = os.path.join(PROJECT_ROOT, "Items", category, f"item{i}.txt")
        dst = os.path.join(PROJECT_ROOT, "Items", category, f"item{i - 1}.txt")
        if os.path.exists(src):
            shutil.move(src, dst)

    # update equipped item numbers
    for equipped_path, equipped_id in equipped_ids.items():
        if equipped_id == item_id:
            update(equipped_path, "none")
        elif equipped_id is not None and equipped_id > item_id:
            update(equipped_path, equipped_id - 1)

    refresh_player_core_stats()
    return True


@save_operation
def duplicate_inventory_item(item_id, category, length):
    # add a copy after this item, update equipped item numbers too


    source = os.path.join(PROJECT_ROOT, "Items", category, f"item{item_id}.txt")
    if not os.path.exists(source):
        return False

    backup_before_write(PROJECT_ROOT, source, "", setting.backup_count)

    # remember equipped items before moving files
    equipped_ids = {}
    for equipped_path in inv_active_paths(category):
        try:
            equipped_ids[equipped_path] = int(read(equipped_path, default="none"))
        except (TypeError, ValueError):
            equipped_ids[equipped_path] = None

    # move files up, start at the end so nothing gets overwritten
    for i in range(length, item_id, -1):
        src = os.path.join(PROJECT_ROOT, "Items", category, f"item{i}.txt")
        dst = os.path.join(PROJECT_ROOT, "Items", category, f"item{i + 1}.txt")
        if os.path.exists(src):
            shutil.move(src, dst)
    destination = os.path.join(PROJECT_ROOT, "Items", category, f"item{item_id + 1}.txt")
    try:
        record, identity = read_item_record(source)
    except UnicodeError:
        identity = None
    if identity is None:
        shutil.copy(source, destination)
    else:
        write_file(destination, record)

    # update equipped item numbers
    for equipped_path, equipped_id in equipped_ids.items():
        if equipped_id is not None and equipped_id > item_id:
            update(equipped_path, equipped_id + 1)
    refresh_player_core_stats()
    return True


# Player stat calculations
def effective_def(totaldef):
    if totaldef <= 40:
        return totaldef

    totaldef -= 40
    eff = 40

    # 41-50% (2 DEF each)
    gain = min(totaldef, 20)
    eff += gain // 2
    totaldef -= gain

    # 51-60% (4 DEF each)
    gain = min(totaldef, 40)
    eff += gain // 4
    totaldef -= gain

    # 61-65% (6 DEF each)
    gain = min(totaldef, 30)
    eff += gain // 6
    totaldef -= gain

    # 66-70% (10 DEF each)
    gain = min(totaldef, 50)
    eff += gain // 10
    totaldef -= gain

    # 71-75% (15 DEF each)
    gain = min(totaldef, 75)
    eff += gain // 15

    return min(eff, 75)


def calculate_character_stats(level, weapon, body, helmet, fragment_bonuses):
    """Calculate equipped or proposed stats without changing the live player."""
    level = int(level)
    base_hp = round(50 + (level - 1) * 20 + ((level - 1) * (level + 2)) / 4)
    base_atk = level * 10
    base_def = round(level * 0.3, 1)
    weapon_atk = get_actual_atk(weapon)
    armor_def = get_actual_defense(body) if getattr(body, "name", None) else 0
    helmet_def = get_actual_defense(helmet) if getattr(helmet, "name", None) else 0
    substat = getattr(weapon, "substat", None)
    substat_value = getattr(weapon, "substat_value", 0)
    bonuses = fragment_bonuses

    damage = round((base_atk + bonuses["atk_flat"]) * (1 + bonuses["atk_percent"] / 100)) + weapon_atk
    raw_def_before_fragments = base_def + (substat_value if substat == "Defence" else 0)
    raw_def_before_fragments += armor_def + helmet_def
    raw_def = (raw_def_before_fragments + bonuses["def_flat"]) * (1 + bonuses["def_percent"] / 100)
    hp_before_fragments = base_hp + (substat_value if substat == "Health" else 0)
    health = round((hp_before_fragments + bonuses["hp_flat"]) * (1 + bonuses["hp_percent"] / 100))
    return {
        "base_hp": base_hp, "base_atk": base_atk, "base_def": base_def,
        "weapon_atk": weapon_atk, "armor_def": armor_def, "helmet_def": helmet_def,
        "total_dmg": damage, "total_def": effective_def(raw_def), "total_hp": health,
        "raw_def": raw_def,
        "fragment_atk_bonus": damage - base_atk - weapon_atk,
        "fragment_def_bonus": round(effective_def(raw_def) - effective_def(raw_def_before_fragments), 1),
        "fragment_hp_bonus": health - hp_before_fragments,
        "crit_damage": weapon_crit_damage(weapon) + bonuses["crit_damage"],
        **character_secondary_stats(level, weapon, bonuses),
    }


def character_secondary_stats(level, weapon, bonuses):
    substat = getattr(weapon, "substat", None)
    substat_value = getattr(weapon, "substat_value", 0)
    weapon_crit = substat_value if substat == "Crit Rate" else 0
    weapon_speed = substat_value if substat == "Speed" else 0
    level_speed = (level // 10) * 5 + sum(level >= breakpoint for breakpoint in (20, 40, 60, 80, 100))
    return {
        "crit_rate": 15 + weapon_crit + level // 10 + bonuses["crit_rate"],
        "speed": 100 + weapon_speed + level_speed + bonuses["speed"],
        "fragment_crit_rate_bonus": bonuses["crit_rate"],
        "fragment_speed_bonus": bonuses["speed"],
        "fragment_crit_damage_bonus": bonuses["crit_damage"],
    }


def refresh_player_core_stats(reload_equipment=True):
    if reload_equipment:
        load_item(0)

    bonuses = get_fragment_bonuses(hero_level=player.level)
    stats = calculate_character_stats(player.level, item, armor, head, bonuses)
    item.actual_atk = stats["weapon_atk"]
    if getattr(armor, "name", None):
        armor.actual_defense = stats["armor_def"]
    if getattr(head, "name", None):
        head.actual_defense = stats["helmet_def"]
    runtime_fields = (
        "total_dmg", "total_def", "total_hp", "crit_damage", "crit_rate", "speed",
        "fragment_atk_bonus", "fragment_def_bonus", "fragment_hp_bonus",
        "fragment_crit_rate_bonus", "fragment_crit_damage_bonus", "fragment_speed_bonus",
    )
    for key in runtime_fields:
        setattr(player, key, stats[key])
    player.fragment_bonuses = bonuses
    player.bonus_atk = stats["fragment_atk_bonus"]
    player.bonus_def = round(stats["total_def"] - effective_def(stats["base_def"]), 1)
    player.bonus_hp = stats["total_hp"] - stats["base_hp"]
    player.damage_taken_multiplier = max(0, 1 + bonuses["damage_taken_percent"] / 100)
    player.healing_received_multiplier = max(0, 1 + bonuses["healing_received_percent"] / 100)
    return {**stats, "fragment_bonuses": bonuses}


def refresh_player_secondary_stats():
    bonuses = getattr(player, "fragment_bonuses", None)
    if bonuses is None:
        bonuses = get_fragment_bonuses(hero_level=player.level)
    for key, value in character_secondary_stats(int(player.level), item, bonuses).items():
        setattr(player, key, value)


# Audio command sender and helper lifecycle




def _create_windows_kill_job(process):
    # close the sound helper when the game closes on Windows
    if os.name != "nt":
        return None

    from ctypes import wintypes

    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel32.SetInformationJobObject.restype = wintypes.BOOL
        kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        job_handle = kernel32.CreateJobObjectW(None, None)
        if not job_handle:
            return None

        job_info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        job_info.BasicLimitInformation.LimitFlags = 0x00002000
        configured = kernel32.SetInformationJobObject(
            job_handle,
            9,  # JobObjectExtendedLimitInformation
            ctypes.byref(job_info),
            ctypes.sizeof(job_info),
        )
        assigned = configured and kernel32.AssignProcessToJobObject(
            job_handle,
            process._handle,
        )
        if not assigned:
            kernel32.CloseHandle(job_handle)
            return None
        return job_handle
    except (AttributeError, OSError):
        return None


def _stop_sound_process():
    # stop the sound helper when leaving the game
    if sound_process.poll() is None:
        try:
            sound("QUIT")
            sound_process.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            try:
                sound_process.kill()
                sound_process.wait(timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                pass
    if _windows_sound_job is not None:
        try:
            ctypes.windll.kernel32.CloseHandle(_windows_sound_job)
        except (AttributeError, OSError):
            pass


SOFT_SOUNDS = {
    "map_switch1": ("scene_tick", 1.06), "map_switch2": ("scene_tick", 1), "map_switch3": ("scene_tick", .93),
    "map_switch1_end": ("scene_tick", .88), "map_switch2_end": ("scene_tick", .84), "map_right": ("scene_tap", 1), "map_left": ("scene_leave", 1),
    "map_locked": ("scene_refuse", 1), "error": ("scene_refuse", 1), "error2": ("scene_refuse", 1), "payment_failed": ("scene_refuse", .95),
    "equip_1": ("scene_wear", 1), "equip_2": ("scene_wear", 1.04), "equip_3": ("scene_wear", .96), "unequip": ("scene_unwear", 1),
    "lock": ("scene_on", .9), "pop_2": ("scene_on", 1.06), "pop_3": ("scene_off", 1), "confirm": ("scene_ready", 1), "positive7": ("scene_ready", 1),
    "salvage1": ("forge_unmake", 1), "salvage2": ("forge_unmake", 1.04), "salvage3": ("forge_unmake", .97), "salvage_on_1": ("scene_edge", 1),
    "salvage_undo": ("forge_spare", 1), "smith": ("forge_tap", 1), "setting_battles": ("scene_page", .94), "setting_keybinds": ("scene_page", .98),
    "settings_graphics": ("scene_page", 1.02), "settings_music": ("scene_page", 1.06), "setting_accessibility": ("scene_page", 1.1),
    "setting_inventory": ("scene_page", 1.14), "switch": ("scene_tick", 1), "woosh": ("scene_page", 1),
    "door1": ("scene_door", 1), "craft1": ("scene_shelve", 1), "pop_1": ("scene_off", 1), "payment_success": ("scene_coins", 1), "sound_test": ("forge_chime", 1),
    "loot_legendary": ("duel_bonus", 1), "ambience_1": ("scene_night", 1), "ambience_underwater": ("scene_water", 1),
    **{f"ref{stage}": (f"forge_refine_{stage}", 1) for stage in range(1, 6)},
}


# Cues of a moving selection. Under the mouse they become one faint touch, and the
# first two also under the arrow keys and the wheel.
STEP_SOUNDS = {"scene_hop", "scene_tick"}
HOVER_SOUNDS = STEP_SOUNDS | {"scene_tap", "scene_star", "scene_page"}
HOVER_REST = .09
_hover_heard = 0.0


def sound(cmd, channel="sound", pan=0.0, wait=False, waiting=None):
    """Queue one sound. wait blocks until it plays, and waiting() runs once if that takes long."""
    navigation_sounds = {"switch", "woosh", "setting_battles", "settings_graphics",
                         "settings_music", "setting_keybinds", "setting_accessibility", "setting_inventory"}
    if (channel == "sound" and not getattr(globals().get("setting"), "menu_feedback_sounds", True)
            and (str(cmd).partition(" ")[0] in navigation_sounds or str(cmd).startswith("map_"))):
        return
    if channel not in ("sound", "ambient", "sfx", "dialogue", "music"): # set your type!
        raise ValueError(f"Unknown audio channel: {channel}")
    if not MUSIC and (channel == "music" or str(cmd).startswith(("PRECACHE_MUSIC ", "STOP MUSIC"))):
        # CROSSFADE still goes out: it also lets the old ambience go quiet.
        return None
    pan = max(-1.0, min(1.0, float(pan)))
    command = str(cmd)
    name, _, rest = command.partition(" ")
    if name in SOFT_SOUNDS and rest.replace(".", "", 1).isdigit() | (not rest):
        # Older screens name older sounds. All of them play the softer set.
        name, pitch = SOFT_SOUNDS[name]
        pitch *= float(rest or 1)
        command = name if abs(pitch - 1) < .001 else f"{name} {pitch:.3f}"
    if name in HOVER_SOUNDS and console_input.hovering() or name in STEP_SOUNDS and console_input.browsing():
        global _hover_heard
        now = time.monotonic()
        if now - _hover_heard < HOVER_REST:
            return
        _hover_heard = now
        command = "scene_hover" + command[len(name):]
    ready_path = None
    if wait:
        token = os.urandom(16).hex()
        ready_path = PROJECT_ROOT / "General" / "Temp" / f"audio-ready-{token}.json"
        if command.startswith("WARMUP "):
            command = f"WARMUP_READY {command.split(maxsplit=1)[1]} {token}"
        else:
            command = f"PLAY_READY {command} {token}"
    if ready_path is None and (channel != "sound" or pan):
        # The helper only confirms requests without a channel prefix.
        command = f"@{channel},{pan:.2f}|{command}"
    path = PROJECT_ROOT / "General" / "Temp" / "sound_cmd_queue.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(command + "\n")
    if globals().get("sound_process") is not None:
        wake_audio_queue()
    if ready_path is not None:
        # Loading may take a while on a slow disk, but a helper that stopped
        # answering must not hold back the screen for good.
        asked = time.monotonic()
        deadline = asked + (20 if str(cmd).startswith("WARMUP ") else 3)
        try:
            while time.monotonic() < deadline:
                if ready_path.exists():
                    status = json.loads(ready_path.read_text())
                    return time.monotonic() if status.get("ready") else None
                process = globals().get("sound_process")
                if process is not None and process.poll() is not None:
                    return None
                if waiting is not None and time.monotonic() - asked > .7:
                    waiting()
                    waiting = None
                time.sleep(0.005)
        finally:
            ready_path.unlink(missing_ok=True)
    return None


def start_sound_process():
    """Start audio before save/profile loading; safe to call again later."""
    global _windows_sound_job, sound_process

    import atexit

    process = globals().get("sound_process")
    if process is not None and process.poll() is None:
        return
    sound_queue_path = PROJECT_ROOT / "General" / "Temp" / "sound_cmd_queue.txt"
    sound_queue_path.parent.mkdir(parents=True, exist_ok=True)
    sound_queue_path.write_text("", encoding="utf-8")
    sound_process = subprocess.Popen(
        [sys.executable, str(PROJECT_ROOT / "Scripts" / "sound_player.py")],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _windows_sound_job = _create_windows_kill_job(sound_process)
    atexit.register(_stop_sound_process)




# Initialization
def initialize():
    """Keep startup ordering and one instance of every mutable data container."""
    global FRAGMENT_EQUIPPED_OBJECTS, TITLE, _initialized
    global armor, bind, d, enemy, fragment, game, head, item, player
    global fragment_bracelet, fragment_necklace, fragment_ring
    global profiles, setting, settings_editor

    if _initialized:
        return
    from Scripts.sort import recover_inventory_sorts

    from Scripts.character_equipment import recover_equipment_change

    os.chdir(PROJECT_ROOT)
    recover_equipment_change(PROJECT_ROOT)
    recover_inventory_sorts(PROJECT_ROOT / "Items")
    profiles = ProfileStore(PROJECT_ROOT)
    TITLE = f"Battles of Bench - {VERSION_LABEL}"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    # prepare Windows terminal colors
    if os.name == "nt":
        try:
            kernel32 = ctypes.windll.kernel32
            output_handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_uint()
            if kernel32.GetConsoleMode(output_handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(output_handle, mode.value | 0x0004)
        except (AttributeError, OSError):
            pass

    # set the terminal title
    if getattr(sys.stdout, "isatty", lambda: False)():
        sys.stdout.write(f"\x1b]0;{TITLE}\x07")
        sys.stdout.flush()

    # create the shared game objects
    d = GeneralVariables()
    player = PlayerData()
    enemy = EnemyData()
    setting = SettingsData()
    item = ItemData()
    fragment = FragmentData()
    fragment_bracelet = FragmentData()
    fragment_necklace = FragmentData()
    fragment_ring = FragmentData()
    FRAGMENT_EQUIPPED_OBJECTS = {
        "Bracelet": fragment_bracelet,
        "Necklace": fragment_necklace,
        "Ring": fragment_ring,
    }
    armor = ArmorData()
    head = HeadwearData()
    game = SystemData()
    bind = KeyBinds(setting)
    settings_editor = SettingEditor(
        # preview edits without saving; restore saved audio when the edit ends
        preview=lambda item, value: sound(
            "REFRESH_AUDIO" if value is None else f"PREVIEW_AUDIO {item['attr']} {value}"
        )
    )
    d.frombattle = False
    d.character_view = 1
    bind.load()
    player.load()
    game.goto = "main"
    apply_display_preferences()
    # The original drawing definition captured x7 after loading preferences.
    defaults = list(draw_box_border.__defaults__)
    defaults[-2] = x7
    draw_box_border.__defaults__ = tuple(defaults)
    load_binds()
    _initialized = True


# Compatibility reads for the screen functions originally exported by main.
# Screen implementations use explicit imports; this only preserves old callers.
def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    from importlib import import_module
    for module_name in (
        "Scripts.Screens.battle_screen", "Scripts.Screens.character_screen",
        "Scripts.Screens.console_screen", "Scripts.Screens.house",
        "Scripts.Screens.inventory_screen", "Scripts.Screens.launch_menu",
        "Scripts.Screens.main_menu", "Scripts.Screens.progression",
        "Scripts.Screens.setup", "Scripts.Screens.travel", "Scripts.Settings.screen",
        "Scripts.Tools.debug", "Scripts.Tools.modify",
    ):
        module = import_module(module_name)
        value = vars(module).get(name)
        if callable(value) and getattr(value, "__module__", None) == module_name:
            return value
    raise AttributeError(name)
