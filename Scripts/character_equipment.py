"""Equipment snapshots, stat previews, and saved gear loadouts."""

from collections import OrderedDict
from contextlib import suppress
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
from uuid import uuid4

from Scripts import functions as api
from Scripts.profiles import ProfileStore
from Scripts.sort import ITEM_FILE_PATTERN, RARITY_TIERS


SLOT_CATEGORIES = {
    "Weapon": "Weapons",
    "Helmet": "Helmets",
    "Armor": "Bodywear",
    **dict.fromkeys(api.FRAGMENT_SLOTS, "Fragments"),
}
RARITY_RANKS = {rarity: rank for rank, rarity in enumerate(RARITY_TIERS)}
RARITY_RANKS.update({"0b": RARITY_RANKS["02"], "07": RARITY_RANKS["03"], "0c": RARITY_RANKS["03"]})
STAT_FIELDS = (
    ("ATK", "total_dmg", ""),
    ("DEF", "total_def", "%"),
    ("HP", "total_hp", ""),
    ("Crit rate", "crit_rate", "%"),
    ("Crit damage", "crit_damage", "%"),
    ("Speed", "speed", ""),
)
TRANSACTION_PATH = "Items/.equipment-change.json"
_catalog_items = OrderedDict()
CATALOG_CACHE_LIMIT = 4096


def active_path(slot):
    if slot in api.FRAGMENT_SLOTS:
        return api.fragment_slot_path(slot)
    return api.inv_active_path(SLOT_CATEGORIES[slot])


def gear_catalog():
    """Index readable gear under the slot it actually fits."""
    catalog = {slot: {} for slot in SLOT_CATEGORIES}
    category_slots = {category: slot for slot, category in SLOT_CATEGORIES.items()}
    for category, slot in category_slots.items():
        folder = api.PROJECT_ROOT / "Items" / category
        for path in folder.glob("item*.txt"):
            match = ITEM_FILE_PATTERN.fullmatch(path.name)
            if not match:
                continue
            item_id = int(match[1])
            if item_id < 1 or path.name != f"item{item_id}.txt":
                continue
            try:
                stat = path.stat()
                version = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
                cached = _catalog_items.pop(path, None)
                if cached is not None and cached[0] == version:
                    stored = cached[1]
                else:
                    stored = api.read_inventory_item(item_id, category)
                _catalog_items[path] = version, stored
                if len(_catalog_items) > CATALOG_CACHE_LIMIT:
                    _catalog_items.popitem(last=False)
                item = deepcopy(stored)
            except (OSError, ValueError, TypeError, OverflowError):
                continue
            if getattr(item, "name", None):
                destination = item.slot if category == "Fragments" else slot
                catalog[destination][item_id] = item
    return catalog


def equipped_ids():
    ids = {}
    for slot in SLOT_CATEGORIES:
        value = api.read_text(active_path(slot), default="")
        ids[slot] = int(value) if value.isascii() and value.isdecimal() else None
    return ids


def gear_snapshot(catalog, ids):
    return {slot: catalog[slot].get(ids.get(slot)) for slot in SLOT_CATEGORIES}


def required_level(slot, item):
    return api.required_player_level_for_item(item.level, SLOT_CATEGORIES[slot]) if item is not None else 0


def filter_gear(catalog, slot, equipped, level, *, query="", eligible=False, locked=False, matching=False,
                set_name=None, sort_stat=None, descending=None):
    return filter_items(catalog[slot], slot, equipped, level, query=query, eligible=eligible,
                        locked=locked, matching=matching, set_name=set_name,
                        sort_stat=sort_stat, descending=descending)


def filter_items(items, slot, equipped, level, *, query="", eligible=False, locked=False,
                 matching=False, set_name=None, sort_stat=None, descending=None):
    """Rank real inventory IDs. A mixed fragment list uses each piece's own slot."""
    query = query.strip().casefold()
    matches = {item.set_name for key, item in equipped.items() if key in api.FRAGMENT_SLOTS and item is not None}
    options = []
    for item_id, item in items.items():
        if query not in item.name.casefold():
            continue
        if eligible and required_level(slot or item.slot, item) > level:
            continue
        if locked and not item.locked:
            continue
        if set_name is not None and getattr(item, "set_name", None) != set_name:
            continue
        if matching and set_name is None and getattr(item, "set_name", None) not in matches:
            continue
        options.append(item_id)
    if descending is None:
        descending = sort_stat is not None
    if sort_stat:
        def ranking(item_id):
            item = items[item_id]
            if sort_stat == "rarity":
                value = RARITY_RANKS.get(item.rarity, 0)
            elif sort_stat == "level":
                value = item.level
            else:
                value = build_stats(level, {**equipped, (slot or item.slot): item})[sort_stat]
            return (-value if descending else value), item_id

        return sorted(options, key=ranking)
    return sorted(sorted(options), key=lambda item_id: items[item_id].name.casefold(),
                  reverse=descending)


def fragment_set_counts(equipped):
    counts = dict.fromkeys(api.FRAGMENT_SETS, 0)
    for slot in api.FRAGMENT_SLOTS:
        item = equipped.get(slot)
        name = getattr(item, "set_name", getattr(item, "set", None))
        if getattr(item, "name", None) and name in counts:
            counts[name] += 1
    return sorted(counts.items(), key=lambda row: -row[1])


def build_stats(level, gear, *, include_sets=True):
    empty = SimpleNamespace()
    fragments = (gear.get(slot) for slot in api.FRAGMENT_SLOTS)
    bonuses = api.get_fragment_bonuses(fragments, hero_level=level, include_sets=include_sets)
    stats = api.calculate_character_stats(
        level, gear.get("Weapon") or empty, gear.get("Armor") or empty, gear.get("Helmet") or empty, bonuses,
    )
    return {**stats, "active_sets": tuple(bonuses["active_sets"]),
            "set_effects": dict(bonuses["active_set_details"])}


def stat_breakdown(level, gear, field):
    """Calculate each source as its contribution to the displayed total."""
    working = {}
    previous = build_stats(level, working)[field]
    rows = [("Character level", previous)]
    for slot in ("Weapon", "Armor", "Helmet"):
        working[slot] = gear.get(slot)
        total = build_stats(level, working)[field]
        rows.append((slot, total - previous))
        previous = total
    working.update({slot: gear.get(slot) for slot in api.FRAGMENT_SLOTS})
    with_fragments = build_stats(level, working, include_sets=False)[field]
    rows.append(("Fragment stats", with_fragments - previous))
    final = build_stats(level, working)
    rows.append(("Set bonuses", final[field] - with_fragments))
    return rows, final


def validate_loadouts(value):
    valid = [None] * api.LOADOUT_SLOT_COUNT
    if not isinstance(value, (list, tuple)):
        return tuple(valid)
    for index, record in enumerate(value[:len(valid)]):
        if not isinstance(record, dict):
            continue
        name, gear = record.get("name"), record.get("gear")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 24 or not name.isprintable():
            continue
        if not isinstance(gear, dict) or gear.keys() != SLOT_CATEGORIES.keys():
            continue
        if not all(_valid_reference(reference) for reference in gear.values()):
            continue
        valid[index] = {"name": name.strip(), "gear": gear.copy()}
    return tuple(valid)


def _valid_reference(reference):
    if reference is None:
        return True
    if not isinstance(reference, dict):
        return False
    identity, name = reference.get("id"), reference.get("name")
    return (isinstance(identity, str) and re.fullmatch("[0-9a-f]{32}", identity) is not None
            and isinstance(name, str) and name.isprintable())


def _save_loadout_slot(player, index, record):
    previous = player.loadouts
    loadouts = list(previous)
    loadouts[index] = record
    player.loadouts = validate_loadouts(loadouts)
    if record is not None and player.loadouts[index] is None:
        player.loadouts = previous
        raise ValueError("Use a loadout name with 1–24 printable characters.")
    try:
        player.save()
    except BaseException:
        player.loadouts = previous
        raise


@api.save_operation
def save_loadout(player, index, name):
    ids = equipped_ids()
    equipped = gear_snapshot(gear_catalog(), ids)
    gear = {}
    for slot, item in equipped.items():
        if item is None:
            gear[slot] = None
            continue
        path = api.PROJECT_ROOT / "Items" / SLOT_CATEGORIES[slot] / f"item{ids[slot]}.txt"
        record, identity = api.read_item_record(path)
        if identity is None:
            identity = uuid4().hex
            api.write_file(path, f"{record}\ngear-id={identity}")
        gear[slot] = {"id": identity, "name": " ".join(item.name.split()) or slot}
    _save_loadout_slot(player, index, {"name": name, "gear": gear})


def rename_loadout(player, index, name):
    _save_loadout_slot(player, index, {**player.loadouts[index], "name": name})


def delete_loadout(player, index):
    if player.loadouts[index] is not None:
        _save_loadout_slot(player, index, None)


def resolve_loadout(record, catalog, level):
    """Resolve identities after sorting and list slots that block applying the set."""
    ids, problems = {}, {}
    for slot, reference in record["gear"].items():
        if reference is None:
            ids[slot] = None
            continue
        matches = [item_id for item_id, item in catalog[slot].items()
                   if getattr(item, "gear_id", None) == reference["id"]]
        if len(matches) != 1:
            problems[slot] = "Missing" if not matches else "Duplicate ID"
            continue
        item_id = matches[0]
        required = required_level(slot, catalog[slot][item_id])
        if required > level:
            problems[slot] = f"Requires Lv. {required}"
        ids[slot] = item_id
    return ids, problems


def recover_equipment_change(root):
    """Restore the original slots if a previous grouped equip was interrupted."""
    root = Path(root)
    journal = root / TRANSACTION_PATH
    if not journal.exists():
        return
    previous = json.loads(journal.read_text(encoding="utf-8"))
    paths = {active_path(slot) + ".txt" for slot in SLOT_CATEGORIES}
    if not isinstance(previous, dict) or not previous.keys() <= paths:
        raise ValueError("Invalid equipment recovery file.")
    for path, value in previous.items():
        filename = root / path
        if value is None:
            filename.unlink(missing_ok=True)
        else:
            ProfileStore._write(filename, value.encode("utf-8"))
    journal.unlink()


def _begin_equipment_change(journal, previous):
    # Publishing a complete journal also claims the equipment transaction.
    with tempfile.NamedTemporaryFile(dir=journal.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(json.dumps(previous).encode("utf-8"))
        except BaseException:
            stream.close()
            temporary.unlink()
            raise
    try:
        os.link(temporary, journal)
    finally:
        temporary.unlink()


@api.save_operation
def apply_equipment(changes, level):
    """Validate the proposed build before writing its equipped references."""
    catalog = gear_catalog()
    for slot, item_id in changes.items():
        if item_id is None:
            continue
        item = catalog[slot].get(item_id)
        if item is None:
            raise ValueError(f"The selected {slot.lower()} is no longer available.")
        required = required_level(slot, item)
        if required > level:
            raise ValueError(f"{slot} requires level {required}.")

    paths = {active_path(slot) + ".txt": str(item_id) if item_id is not None else "none"
             for slot, item_id in changes.items()}
    root = api.PROJECT_ROOT
    previous = dict.fromkeys(paths)
    for path in paths:
        with suppress(FileNotFoundError):
            previous[path] = (root / path).read_text(encoding="utf-8")
    if all(previous[path] == value for path, value in paths.items()):
        return
    journal = root / TRANSACTION_PATH
    _begin_equipment_change(journal, previous)
    try:
        for path, value in paths.items():
            api.write_file(root / path, value)
        api.refresh_player_core_stats()
        journal.unlink()
    except BaseException:
        recover_equipment_change(root)
        api.refresh_player_core_stats()
        raise
