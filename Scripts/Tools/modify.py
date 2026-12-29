"""Internal data modification interface and external text-editor launch helper."""
from Scripts.functions import (
    FRAGMENT_MAIN_STATS, FRAGMENT_MAX_LEVEL, FRAGMENT_SETS, FRAGMENT_SLOTS, PROJECT_ROOT,
)
from pathlib import Path
import ast
import os
import shlex
import shutil
import subprocess
import sys


def open_text_file(path):
    # open the file in a text editor, wait if the editor allows it
    resolved_path = Path(path)
    if not resolved_path.is_absolute():
        resolved_path = PROJECT_ROOT / resolved_path
    resolved_path = resolved_path.resolve()

    if os.name == "nt":
        command = ["notepad.exe", str(resolved_path)]
    else:
        configured_editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
        if configured_editor:
            command = shlex.split(configured_editor) + [str(resolved_path)]
        elif sys.platform == "darwin":
            command = ["open", "-W", str(resolved_path)]
        else:
            opener = shutil.which("xdg-open")
            if opener:
                command = [opener, str(resolved_path)]
            else:
                fallback_editor = shutil.which("nano") or shutil.which("vi")
                if not fallback_editor:
                    return False
                command = [fallback_editor, str(resolved_path)]

    try:
        return subprocess.run(command, check=False).returncode == 0
    except OSError:
        return False


def internal_modify():
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.functions import (
        FRAGMENT_EQUIPPED_OBJECTS, _reset_object, armor, bind, bold, cls, create_fragment,
        cursor, d, format_fragment_stat, fragment, fragment_bracelet, fragment_necklace,
        fragment_ring, game, item_stat_preview, read_terminal_input, head, item, load_binds,
        load_item, player, read, reset, save_item, setting, spawn_fragment, unbold, update,
        x2, x3, x4, x7, x8, xa, xb, xc, xf, xlorange, xlred,
    )


    # prepare the editor
    def pause(message):
        print(message, end="", flush=True)
        read_terminal_input(0, 0, expect="key")

    def parse_override_value(raw):
        text = raw.strip()
        lowered = text.lower()

        if lowered == "none":
            return None
        if lowered == "true":
            return True
        if lowered == "false":
            return False

        try:
            return ast.literal_eval(text)
        except Exception:
            pass

        try:
            return int(text)
        except Exception:
            pass

        try:
            return float(text)
        except Exception:
            return text

    def read_key_choice(valid_choices):
        valid = {c.lower() for c in valid_choices}
        # handle editor input
        while True:
            k = read_terminal_input(0, 0, expect="key")
            if not isinstance(k, str):
                continue
            k = k.lower()
            if k in valid:
                return k

    def obj_full_preview(obj, limit=24):
        attrs = sorted(vars(obj).items())
        if not attrs:
            return f"  {xa}(no attributes yet){xf}"

        lines = []
        for name, value in attrs[:limit]:
            lines.append(f"  {xa}{name}{xf}: {value!r}")

        if len(attrs) > limit:
            lines.append(f"  {x8}... and {len(attrs) - limit} more{xf}")

        return "\n".join(lines)

    def confirm_destructive(action_text):
        cls()
        print(f"""
{x4}{bold}=== CONFIRM DESTRUCTIVE ACTION ==={reset}
{xf}{action_text}

{x2}[Y]{xf} Yes, proceed
{xc}[N]{xf} No, cancel
{reset}
""")
        return read_key_choice({"y", "n"}) == "y"

    player.load()
    setting.load()
    bind.load()
    load_binds()
    load_item(0)

    targets = {
        "p": ("player", player),
        "w": ("weapon", item),
        "h": ("head", head),
        "a": ("armor", armor),
        "g": ("general", d),
        "y": ("system", game),
        "s": ("settings", setting),
    }

    slot_paths = {
        "w": ("Weapon", "Items/active_weapon"),
        "h": ("Head", "Items/active_head"),
        "a": ("Armor", "Items/active_body"),
        "1": ("Bracelet", "Items/active_fragment_bracelet"),
        "2": ("Necklace", "Items/active_fragment_necklace"),
        "3": ("Ring", "Items/active_fragment_ring"),
    }

    reset_candidates = {
        "Player data": player,
        "Keybinds": bind,
        "Settings": setting,
        "System": game,
        "General": d,
        "Weapon": item,
        "Head": head,
        "Armor": armor,
        "Fragment": fragment,
    }

    reset_targets = [
        (name, obj)
        for name, obj in reset_candidates.items()
        if callable(getattr(obj, "reset", None))
    ]

    cursor(True)
    try:
        while True:
            cls()
            print(f"""
{xb}{bold}=== OVERRIDE INTERNAL DATA ==={reset}
{xf}Choose an area to modify. Press the [keys]:
{xf}--------------------------------------------
{xa}[P]{xf} 👤 Player fields
{xa}[N]{xf} 🏷️ Player name
{xf}--------------------------------------------
{xa}[W]{xf} ⚔️ Equipped weapon
{xa}[H]{xf} 🪖 Equipped head
{xa}[A]{xf} 🛡️ Equipped armor
{xa}[F]{xf} 🧩 Equipped fragment
{xf}--------------------------------------------
{xa}[G]{xf} 📦 Other variables
{xa}[Y]{xf} 🧠 System data
{xa}[S]{xf} ⚙️ Settings
{xf}--------------------------------------------
{x3}[E]{xf} 🎯 Equipped items
{xf}--------------------------------------------
{x3}[K]{xf} ⌨️ Keybinds
{xf}--------------------------------------------
{x2}[R]{xf} Spawn random fragments
{x2}[C]{xf} Spawn custom fragment
{xf}--------------------------------------------
{x4}[+]{xf} 💥 Clear or reset...
{xf}--------------------------------------------
{xc}[B]{xf} Back to main menu
{reset}
""")

            choice = read_key_choice({"p", "n", "w", "h", "a", "f", "g", "y", "s", "e", "k", "r", "c", "+", "b"})

            if choice == "b":
                game.goto = mainmenu
                return

            if choice == "r":
                cls()
                print(f"{xb}{bold}=== SPAWN RANDOM FRAGMENTS ==={reset}")
                amount = read_terminal_input(
                    4,
                    1,
                    prompt=f"{x3}Amount (1-999){xf}: ",
                    expect="int",
                    min_val=1,
                    max_val=999,
                )
                first_id = None
                for _ in range(amount):
                    spawned_id = spawn_fragment(create_fragment())
                    if first_id is None:
                        first_id = spawned_id
                print(
                    f"\n{xa}Spawned {bold}{amount}{unbold} fragments "
                    f"(items {first_id}-{spawned_id}).{reset}"
                )
                print(f"{x7}Press any key to continue.{reset}")
                read_terminal_input(0, 0, expect="key")
                continue

            if choice == "c":
                cls()
                print(f"""
{xb}{bold}=== SPAWN CUSTOM FRAGMENT ==={reset}
{xf}Slot: {xa}[1]{xf} Bracelet  {xa}[2]{xf} Necklace  {xa}[3]{xf} Ring
{reset}
""")
                slot = FRAGMENT_SLOTS[int(read_key_choice({"1", "2", "3"})) - 1]

                cls()
                print(f"{xb}{bold}=== SELECT MAIN STAT ==={reset}")
                main_stats = tuple(FRAGMENT_MAIN_STATS)
                for index, stat_name in enumerate(main_stats, start=1):
                    print(f"{xa}[{index}]{xf} {stat_name}")
                main_stat = main_stats[
                    int(read_key_choice({str(i) for i in range(1, 9)})) - 1
                ]

                cls()
                print(f"{xb}{bold}=== SELECT SET ==={reset}")
                set_names = tuple(FRAGMENT_SETS)
                for index, set_name in enumerate(set_names, start=1):
                    print(f"{xa}[{index}]{xf} {set_name}")
                set_name = set_names[
                    int(read_key_choice({str(i) for i in range(1, 5)})) - 1
                ]
                level = read_terminal_input(
                    10,
                    1,
                    prompt=f"{x3}Starting level (1-{FRAGMENT_MAX_LEVEL}){xf}: ",
                    expect="int",
                    min_val=1,
                    max_val=FRAGMENT_MAX_LEVEL,
                )
                created = create_fragment(slot, main_stat, set_name, level)
                spawned_id = spawn_fragment(created)
                print(
                    f"\n{xa}Spawned item {bold}{spawned_id}{unbold}: "
                    f"{created.name}, Lv {created.level}, "
                    f"{format_fragment_stat(created.main_stat, item_stat_preview(created, 'Fragments', created.level))}.{reset}"
                )
                print(f"{x7}Press any key to continue.{reset}")
                read_terminal_input(0, 0, expect="key")
                continue

            if choice == "+":
                while True:
                    cls()
                    reset_lines = []
                    for idx, (label, _) in enumerate(reset_targets, start=1):
                        reset_lines.append(f"    {xa}[{idx}]{xf} Reset {label}")

                    reset_block = "\n".join(reset_lines) if reset_lines else f"    {x8}(no reset-capable targets found){xf}"
                    delete_screen_path = os.path.join(os.getcwd(), "General", "screensetup.txt")
                    delete_setup_path = os.path.join(os.getcwd(), "General", "setup.txt")

                    print(f"""
{x4}{bold}=== ADVANCED FUNCTIONS ==={reset}
{xf}Destructive actions (confirmation required):

{reset_block}

    {x4}[C]{xf} Clear screen setup ({delete_screen_path})
    {x4}[U]{xf} Reset setup ({delete_setup_path})

{xc}[B]{xf} Back
{reset}
""")

                    valid_adv = {"b", "c", "u"}
                    valid_adv.update({str(i) for i in range(1, len(reset_targets) + 1)})
                    adv_choice = read_key_choice(valid_adv)

                    if adv_choice == "b":
                        break

                    if adv_choice == "c":
                        if not confirm_destructive("Delete General/screensetup.txt?"):
                            pause(f"{x8}Cancelled.{xf} Press any key to continue...")
                            continue
                        if os.path.exists(delete_screen_path):
                            os.remove(delete_screen_path)
                            pause(f"{xa}Deleted.{xf} Press any key to continue...")
                        else:
                            pause(f"{x8}File not found, nothing to delete.{xf} Press any key to continue...")
                        continue

                    if adv_choice == "u":
                        if not confirm_destructive("Delete General/setup.txt?"):
                            pause(f"{x8}Cancelled.{xf} Press any key to continue...")
                            continue
                        if os.path.exists(delete_setup_path):
                            os.remove(delete_setup_path)
                            pause(f"{xa}Deleted.{xf} Press any key to continue...")
                        else:
                            pause(f"{x8}File not found, nothing to delete.{xf} Press any key to continue...")
                        continue

                    target_idx = int(adv_choice) - 1
                    target_label, target_obj = reset_targets[target_idx]
                    if not confirm_destructive(f"Reset {target_label}?"):
                        pause(f"{x8}Cancelled.{xf} Press any key to continue...")
                        continue

                    try:
                        target_obj.reset()
                        if target_obj is bind:
                            load_binds()
                        if target_obj is setting:
                            setting.load()
                        if target_obj is player:
                            player.load()
                        pause(f"{xa}Reset complete:{xf} {target_label}. Press any key to continue...")
                    except Exception as exc:
                        pause(f"{xlred}Reset failed:{xf} {exc}. Press any key to continue...")
                continue

            if choice == "n":
                cls()
                current_name = read("General/playername", default="")
                print(f"""
{xb}{bold}=== PLAYER NAME ==={reset}
{xf}Current name: {xa}{current_name!r}{xf}

{xf}Enter a new player name.
{xc}Type [B] to cancel.{xf}
{reset}
""")
                new_name = (
                    read_terminal_input(10, 1, prompt=f"{x3}New name{xf}: ", allow_none=True)
                    or ""
                ).strip()
                if new_name.lower() == "b":
                    continue
                if len(new_name) < 2 or len(new_name) > 15:
                    pause(f"{xlred}Name must be between 2 and 15 characters.{xf} Press any key to continue...")
                    continue

                update("General/playername", new_name)
                player.name = new_name
                pause(f"{xa}Saved{xf} player name as {new_name!r}. Press any key to continue...")
                continue

            if choice == "e":
                while True:
                    cls()
                    print(f"""
{xb}{bold}=== EQUIPPED SLOT IDS ==={reset}
{xf}Current IDs:
    {xa}Weapon{xf}: {read('Items/active_weapon', default='none')}
    {xa}Head{xf}:   {read('Items/active_head', default='none')}
    {xa}Armor{xf}:  {read('Items/active_body', default='none')}
    {xa}Bracelet{xf}: {read('Items/active_fragment_bracelet', default='none')}
    {xa}Necklace{xf}: {read('Items/active_fragment_necklace', default='none')}
    {xa}Ring{xf}:     {read('Items/active_fragment_ring', default='none')}

{xf}Choose slot:
    {xa}[W]{xf} Weapon
    {xa}[H]{xf} Head
    {xa}[A]{xf} Armor
    {xa}[1]{xf} Bracelet
    {xa}[2]{xf} Necklace
    {xa}[3]{xf} Ring

{xc}[B]{xf} Back
{reset}
""")

                    slot_choice = read_key_choice({"w", "h", "a", "1", "2", "3", "b"})
                    if slot_choice == "b":
                        break

                    slot_name, slot_path = slot_paths[slot_choice]
                    raw_id = (
                        read_terminal_input(
                            25,
                            1,
                            prompt=f"{x3}New item ID for {slot_name}{xf} ({xc}B{xf}=back, Enter=none): ",
                            allow_none=True,
                        )
                        or ""
                    ).strip()
                    if raw_id.lower() == "b":
                        continue

                    if raw_id == "" or raw_id.lower() == "none":
                        update(slot_path, "none")
                        try:
                            load_item(0)
                            msg = f"{x2}Updated{xf} {slot_name} slot to {xa}'none'{xf}."
                        except Exception as exc:
                            msg = f"{xlorange}Updated file to 'none', but loading failed:{xf} {exc}"
                        pause(msg + " Press any key to continue...")
                        continue

                    try:
                        new_id = int(raw_id)
                        if new_id < 0:
                            raise ValueError()
                    except ValueError:
                        pause(f"{xlred}Please enter a valid non-negative number.{xf} Press any key to continue...")
                        continue

                    update(slot_path, new_id)
                    try:
                        load_item(0)
                        msg = f"{x2}Updated{xf} {slot_name} slot to item ID {new_id}."
                    except Exception as exc:
                        msg = f"{xlorange}Updated file, but loading failed:{xf} {exc}"
                    pause(msg + " Press any key to continue...")
                continue

            if choice == "k":
                while True:
                    cls()
                    fields = sorted(bind._persistent_fields.keys())
                    current = "\n".join([f"  {xa}{name}{xf}: {getattr(bind, name, '')}" for name in fields])

                    print(f"""
{xb}{bold}=== KEYBINDS ==={reset}
{xf}Current binds:
{current}

{xf}Type a keybind name to edit.
{xc}Type [B] to go back.{xf}
{reset}
""")

                    field = (
                        read_terminal_input(17, 1, prompt=f"{x3}Keybind{xf}: ", allow_none=True)
                        or ""
                    ).strip().lower()
                    if field == "b":
                        break
                    if field not in bind._persistent_fields:
                        pause(f"{xlred}Unknown keybind.{xf} Press any key to continue...")
                        continue

                    raw_value = (
                        read_terminal_input(
                            18,
                            1,
                            prompt=f"{x3}New value for {field}{xf} (current={getattr(bind, field)!r}) [{xc}B{xf}=back]: ",
                            allow_none=True,
                        )
                        or ""
                    ).strip()
                    if raw_value.lower() == "b":
                        continue
                    if raw_value == "":
                        pause(f"{xlred}Keybind cannot be empty.{xf} Press any key to continue...")
                        continue

                    setattr(bind, field, raw_value.lower())
                    bind.save()
                    load_binds()
                    pause(f"{x2}Saved{xf} keybind {field} = {raw_value.lower()!r}. Press any key to continue...")
                continue

            if choice == "f":
                cls()
                print(f"""
{xb}{bold}=== SELECT EQUIPPED FRAGMENT ==={reset}
{xa}[1]{xf} Bracelet
{xa}[2]{xf} Necklace
{xa}[3]{xf} Ring
{xc}[B]{xf} Back
{reset}
""")
                fragment_choice = read_key_choice({"1", "2", "3", "b"})
                if fragment_choice == "b":
                    continue
                slot = FRAGMENT_SLOTS[int(fragment_choice) - 1]
                target_name = f"{slot.lower()} fragment"
                target_obj = FRAGMENT_EQUIPPED_OBJECTS[slot]
            else:
                if choice not in targets:
                    pause(f"{xlred}Invalid option.{xf} Press any key to continue...")
                    continue
                target_name, target_obj = targets[choice]

            while True:
                cls()
                preview = obj_full_preview(target_obj)

                print(f"""
{xb}{bold}Editing: {target_name}{reset}

{xf}Current attributes preview:
{preview}

Type an attribute name to override.
{xc}Type [B] to go back.{xf}
{reset}
""")

                prompt_row = 10 + len(preview.splitlines())
                field = (
                    read_terminal_input(prompt_row, 1, prompt=f"{x3}Attribute{xf}: ", allow_none=True)
                    or ""
                ).strip()

                if field.lower() == "b":
                    break

                current_value = getattr(target_obj, field, "<missing>")
                raw_value = (
                    read_terminal_input(
                        prompt_row + 1,
                        1,
                        prompt=f"{x3}New value for {field}{xf} (current={current_value!r}) [{xc}B{xf}=back]: ",
                        allow_none=True,
                    )
                    or ""
                ).strip()

                if raw_value.lower() == "b":
                    continue

                new_value = parse_override_value(raw_value)
                setattr(target_obj, field, new_value)

                # save changed player values and settings
                if target_obj is player and field in getattr(player, "_persistent_fields", {}):
                    player.save()
                    save_note = " (saved to Player/data.txt)"
                elif target_obj is setting and field in getattr(setting, "_persistent_fields", {}):
                    setting.save()
                    save_note = " (saved to Settings/settings.txt)"
                elif target_obj in (
                    item,
                    head,
                    armor,
                    fragment_bracelet,
                    fragment_necklace,
                    fragment_ring,
                ):
                    category_map = {
                        item: ("Items/active_weapon", "Weapons"),
                        head: ("Items/active_head", "Helmets"),
                        armor: ("Items/active_body", "Bodywear"),
                        fragment_bracelet: (
                            "Items/active_fragment_bracelet",
                            "Fragments",
                        ),
                        fragment_necklace: (
                            "Items/active_fragment_necklace",
                            "Fragments",
                        ),
                        fragment_ring: (
                            "Items/active_fragment_ring",
                            "Fragments",
                        ),
                    }
                    active_path, category_name = category_map[target_obj]
                    active_id = read(active_path, default=0)
                    try:
                        active_id = int(active_id)
                    except Exception:
                        active_id = 0

                    if active_id > 0:
                        if category_name == "Fragments":
                            _reset_object(fragment, vars(target_obj))
                        save_item(active_id, category_name)
                        if category_name == "Fragments":
                            load_item(0)
                        save_note = f" (saved to Items/{category_name}/item{active_id}.txt)"
                    else:
                        save_note = " (runtime only: no active item id to save)"
                else:
                    save_note = ""

                print(f"{xa}Set{xf} {target_name}.{field} = {new_value!r}{save_note}")
                pause("Press any key to continue...")
    finally:
        cursor(False)
