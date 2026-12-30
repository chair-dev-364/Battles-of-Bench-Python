"""One .bench file that carries every save and the settings between computers and the browser.

It starts with a line that names the format, then a SHA-256 of the rest, then a
zip with manifest.json, one archive per save shelf and settings.txt. A file that
was cut short, changed or made by something else is refused before any save is touched.
"""
import hashlib
import io
import json
from pathlib import Path
import shlex
import time
import zipfile

MAGIC = b"BENCHSAVE 1\n"
SUFFIX = ".bench"
LARGEST_FILE, LARGEST_CONTENT = 8 * 2 ** 20, 64 * 2 ** 20
# The browser version puts its own file window here: export(name, data) and choose().
browser = None


def file_name():
    return time.strftime("battles-of-bench-%Y-%m-%d-%H%M%S") + SUFFIX


def _checked_zip(data):
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        raise ValueError("This save file is damaged.") from error
    if sum(info.file_size for info in archive.infolist()) > LARGEST_CONTENT:
        raise ValueError("This save file is too large.")
    return archive


def export_bytes(store):
    """Pack every save and the settings of this game."""
    store.initialize()
    shelves = {}
    for slot in range(1, 6):
        path = store.directory / f"slot-{slot}.zip"
        if path.exists():
            try:
                store.read_archive(path)
            except (ValueError, KeyError) as error:
                raise ValueError(f"The save on shelf {slot} cannot be read, so nothing was exported.") from error
            shelves[slot] = path.read_bytes()
    if store.active not in shelves:
        raise ValueError("There is no save to export yet.")
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps({"active": store.active, "slots": sorted(shelves)}))
        for slot, content in shelves.items():
            archive.writestr(f"slot-{slot}.zip", content)
        settings = store.root / "Settings/settings.txt"
        if settings.exists():
            archive.writestr("settings.txt", settings.read_bytes())
    content = packed.getvalue()
    data = MAGIC + hashlib.sha256(content).hexdigest().encode() + b"\n" + content
    if len(data) > LARGEST_FILE:
        raise ValueError("These saves are too large for one file.")
    return data


def read_bytes(store, data):
    """Check a file completely. Returns (active shelf, {shelf: files}, settings or None)."""
    if len(data) > LARGEST_FILE:
        raise ValueError("This save file is too large.")
    if not data.startswith(MAGIC):
        raise ValueError("This file comes from a newer version of the game." if data.startswith(b"BENCHSAVE ") else "This is not a Battles of Bench save file.")
    checksum, content = data[len(MAGIC):len(MAGIC) + 64], data[len(MAGIC) + 65:]
    if hashlib.sha256(content).hexdigest().encode() != checksum:
        raise ValueError("This save file is damaged or was changed.")
    try:
        with _checked_zip(content) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            active, slots = store._slot(manifest["active"]), [store._slot(slot) for slot in manifest["slots"]]
            shelves = {}
            for slot in slots:
                inner = archive.read(f"slot-{slot}.zip")
                _checked_zip(inner).close()
                shelves[slot] = store.read_archive(io.BytesIO(inner))
                for content in shelves[slot].values():
                    content.decode("utf-8")
            settings = archive.read("settings.txt") if "settings.txt" in archive.namelist() else None
            if active not in shelves or settings is not None and not isinstance(json.loads(settings), dict):
                raise ValueError("incomplete")
    except (ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise ValueError("This save file is damaged.") from error
    return active, shelves, settings


def _apply(store, active, shelves, settings):
    for slot in range(1, 6):
        if slot in shelves:
            store._save_slot(slot, shelves[slot])
        else:
            (store.directory / f"slot-{slot}.zip").unlink(missing_ok=True)
    store._restore(shelves[active])
    store._write(store.manifest, json.dumps({"active": active}).encode())
    store.active = active
    if settings is not None:
        store._write(store.root / "Settings/settings.txt", settings)
    # A game with saves has nothing left to ask on its first start.
    store._write(store.root / "General/setup.txt", b"okay")


def import_bytes(store, data):
    """Replace every save and the settings. Returns (number of saves, file with the old ones or None)."""
    incoming = read_bytes(store, data)
    kept = before = None
    occupied = (store.root / "General/playername.txt").exists() or any(store.directory.glob("slot-*.zip"))
    if occupied:
        # Without a copy of what is here now, nothing is replaced.
        before = export_bytes(store)
        kept = store.directory / "Deleted" / f"before-import-{time.time_ns()}{SUFFIX}"
        store._write(kept, before)
    try:
        _apply(store, *incoming)
    except Exception:
        if before is not None:
            _apply(store, *read_bytes(store, before))
        raise
    return len(incoming[1]), kept


def folder():
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.home()


def newest():
    files = []
    for path in folder().glob(f"*{SUFFIX}"):
        try:
            files.append((path.stat().st_mtime, path))
        except OSError:
            pass
    return max(files)[1] if files else None


def typed_path(text):
    """A path as typed, pasted or dropped onto the terminal."""
    text = text.strip()
    if not Path(text).expanduser().is_file():
        try:
            # Dropped files arrive with quotes or escaped spaces.
            parts = shlex.split(text)
        except ValueError:
            parts = []
        if len(parts) == 1:
            text = parts[0]
    return Path(text).expanduser()


def export_save():
    """Returns the message for the settings screen."""
    from Scripts.functions import profiles

    data, name = export_bytes(profiles), file_name()
    if browser is not None:
        browser.export(name, data)
        return f"Exported as {name}."
    path = folder() / name
    profiles._write(path, data)
    return f"Exported to {path.parent.name}/{name}"


def import_save(path):
    from Scripts import functions as api
    from Scripts.Screens.launch_menu import _activate

    if path.stat().st_size > LARGEST_FILE:
        raise ValueError("This save file is too large.")
    count, kept = import_bytes(api.profiles, path.read_bytes())
    api.setting.load()
    api.load_binds()
    api.apply_display_preferences()
    _activate(api.profiles.active)
    api.sound("REFRESH_AUDIO")
    return f"Imported {count} save{'' if count == 1 else 's'}. The old ones are in Profiles/Deleted."
